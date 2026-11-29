import json
import os

from uuid import uuid4

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    current_app,
    send_file
)
from flask import flash
from app.models import RequirementClarification

from werkzeug.utils import secure_filename

from app import db

from app.models import (
    Project,
    ProjectContext,
    ProjectAnalysis,
    Interview,
    InterviewAudioPart,
    Requirement,
    SRSDocument
)

from app.agents.transcription_agent import (
    TranscriptionAgent
)

from app.agents.requirements_agent import (
    RequirementsAgent
)

from app.agents.enrichment_agent import (
    EnrichmentAgent
)

from app.orchestrator.orchestrator import (
    Orchestrator
)

from app.agents.srs_agent import (
    SRSAgent
)

from app.services.document_service import (
    DocumentService
)


main = Blueprint(
    "main",
    __name__
)


@main.route('/interviews/<int:interview_id>/improve', methods=['POST'])
@main.route('/clarifications/<int:clarification_id>/improve', methods=['POST'])
def improve_transcript(interview_id=None, clarification_id=None):
    from app.models import TranscriptionCorrection
    from app.services.transcription_correction import improve_transcription
    item = RequirementClarification.query.get_or_404(clarification_id) if clarification_id else None
    interview = Interview.query.get_or_404(item.interview_id if item else interview_id)
    if item and RequirementClarification.query.filter(
            RequirementClarification.requirement_id == item.requirement_id,
            RequirementClarification.id > item.id).first():
        flash('Mejora la aclaración más reciente de este RF para conservar sus cambios posteriores.', 'info')
        return redirect(url_for('main.interview_detail', interview_id=interview.id))
    source = item.transcription if item else (interview.corrected_transcription or
             interview.original_transcription or interview.transcription)
    try:
        proposed = improve_transcription(source)
        if proposed.strip() == source.strip():
            flash('No se detectaron correcciones claras. Se conserva el texto actual.', 'info')
            return redirect(url_for('main.interview_detail', interview_id=interview.id))
        correction = TranscriptionCorrection(interview_id=interview.id,
            clarification_id=item.id if item else None, original=source, proposed=proposed)
        db.session.add(correction)
        db.session.commit()
        return redirect(url_for('main.transcript_proposal', correction_id=correction.id))
    except Exception as error:
        db.session.rollback()
        flash('No se pudo mejorar la transcripción: ' + str(error), 'warning')
        return redirect(url_for('main.interview_detail', interview_id=interview.id))


@main.route('/transcription-corrections/<int:correction_id>', methods=['GET', 'POST'])
def transcript_proposal(correction_id):
    from app.models import TranscriptionCorrection
    from app.services.clarification_service import consolidate, apply_clarification
    correction = TranscriptionCorrection.query.get_or_404(correction_id)
    interview = Interview.query.get_or_404(correction.interview_id)
    item = RequirementClarification.query.get_or_404(correction.clarification_id) if correction.clarification_id else None
    if request.method == 'GET':
        return render_template('transcription_correction.html', correction=correction, interview=interview, item=item)
    if correction.applied:
        flash('Esta propuesta ya fue aplicada.', 'info')
        return redirect(url_for('main.interview_detail', interview_id=interview.id))
    current = item.transcription if item else (interview.corrected_transcription or
              interview.original_transcription or interview.transcription)
    if current != correction.original:
        flash('El texto cambió después de generar esta propuesta. Genera una nueva corrección.', 'warning')
        return redirect(url_for('main.interview_detail', interview_id=interview.id))
    if item:
        if RequirementClarification.query.filter(
                RequirementClarification.requirement_id == item.requirement_id,
                RequirementClarification.id > item.id).first():
            flash('Este RF tiene aclaraciones posteriores. Mejora la más reciente para conservar sus cambios.', 'warning')
            return redirect(url_for('main.interview_detail', interview_id=interview.id))
        # Keep the original clarification and its evidence. The correction is an
        # explicitly labelled subsequent contribution, never a replacement audio.
        corrected = RequirementClarification(requirement_id=item.requirement_id,
            interview_id=interview.id, code=item.code, audio_path=item.audio_path,
            transcription=correction.proposed, fields='[]', status='pending', correction_of_id=item.id)
        if item.status != 'applied':
            item.status = 'superseded'
        db.session.add(corrected)
        db.session.flush()
        consolidate(interview)
    else:
        if interview.original_transcription is None:
            interview.original_transcription = interview.transcription
        interview.corrected_transcription = correction.proposed
        if interview.clarifications:
            consolidate(interview)
        else:
            interview.transcription = correction.proposed
    correction.applied = True
    db.session.commit()
    if item:
        try:
            apply_clarification(corrected)
            flash('Texto corregido incorporado y RF actualizado. El audio y el texto anterior se conservan.', 'success')
        except Exception as error:
            db.session.rollback()
            corrected.error = str(error)
            db.session.commit()
            flash('Corrección guardada. Puedes reintentar la actualización del RF: ' + str(error), 'warning')
        return redirect(url_for('main.view_requirements', interview_id=interview.id))
    flash('Transcripción corregida guardada. Los RF y documentos existentes no cambian automáticamente. '
          + ('Actualiza cada RF mediante sus aclaraciones.' if interview.clarifications else
             'Pulsa Analizar requisitos funcionales para utilizar el texto corregido.'), 'success')
    return redirect(url_for('main.interview_detail', interview_id=interview.id))


@main.route('/requirements/<int:requirement_id>/clarifications', methods=['POST'])
def upload_clarification(requirement_id):
    from app.services.requirement_specification import FIELDS
    from app.services.clarification_service import consolidate, apply_clarification
    from app.services.whisper_service import WhisperService
    requirement = Requirement.query.get_or_404(requirement_id)
    interview = Interview.query.get_or_404(requirement.interview_id)
    target = url_for('main.view_requirements', interview_id=interview.id)
    selected = list(FIELDS)
    audio = request.files.get('audio')
    if not interview.transcription:
        flash('La entrevista debe estar transcrita antes de añadir aclaraciones.', 'warning')
        return redirect(target)
    if not audio or not audio.filename or not allowed_audio(audio.filename):
        flash('Selecciona un archivo de audio con formato admitido.', 'warning')
        return redirect(target)
    filename = uuid4().hex + '.' + audio.filename.rsplit('.', 1)[1].lower()
    path = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
    try:
        audio.save(path)
        transcription = WhisperService(model_name='base').transcribe(path).strip()
        if not transcription:
            raise ValueError('No se pudo obtener texto del audio.')
        item = RequirementClarification(requirement_id=requirement.id, interview_id=interview.id,
            code=requirement.code, audio_path=filename, transcription=transcription,
            fields=json.dumps(selected))
        db.session.add(item)
        db.session.flush()
        consolidate(interview)
        db.session.commit()
    except Exception as error:
        db.session.rollback()
        if os.path.isfile(path):
            os.remove(path)
        flash(f'No se guardó la aclaración: {error}', 'danger')
        return redirect(target)
    try:
        apply_clarification(item)
        flash('Aclaración incorporada al RF y a la transcripción. La ficha muestra los campos completados y los puntos que aún necesitan información. Genera otro SRS para actualizar el documento.', 'success')
    except Exception as error:
        db.session.rollback()
        item.error = str(error)
        db.session.commit()
        flash('Audio y transcripción guardados. No se actualizó el RF: ' + str(error), 'warning')
    return redirect(target)


@main.route('/clarifications/<int:clarification_id>/retry', methods=['POST'])
def retry_clarification(clarification_id):
    from app.services.clarification_service import apply_clarification
    item = RequirementClarification.query.get_or_404(clarification_id)
    try:
        apply_clarification(item)
        flash('Aclaración aplicada. La ficha muestra los campos actualizados, la claridad y la verificabilidad.', 'success')
    except Exception as error:
        db.session.rollback()
        item.error = str(error)
        db.session.commit()
        flash('No se pudo aplicar la aclaración: ' + str(error), 'warning')
    return redirect(url_for('main.view_requirements', interview_id=item.interview_id))


# =====================================================
# VALIDAR AUDIO
# =====================================================

def allowed_audio(filename):

    if "." not in filename:
        return False

    extension = filename.rsplit(
        ".",
        1
    )[1].lower()

    return extension in current_app.config[
        "ALLOWED_AUDIO_EXTENSIONS"
    ]


# =====================================================
# LEER CONTEXTO RAG
# =====================================================

def load_enriched_context(
    enriched_context
):

    if not enriched_context:
        return None

    try:

        context = json.loads(
            enriched_context
        )

        if isinstance(
            context,
            dict
        ):
            return context

    except (
        json.JSONDecodeError,
        TypeError
    ):
        pass

    return None


# =====================================================
# INICIO
# =====================================================

@main.route("/")
def index():

    projects = Project.query.order_by(
        Project.created_at.desc()
    ).all()

    return render_template(
        "index.html",
        projects=projects
    )


# =====================================================
# CREAR PROYECTO
# =====================================================

@main.route(
    "/projects",
    methods=["POST"]
)
def create_project():

    name = request.form.get(
        "name",
        ""
    ).strip()

    description = request.form.get(
        "description",
        ""
    ).strip()

    if not name:

        return redirect(
            url_for(
                "main.index"
            )
        )

    project = Project(
        name=name,
        description=description
    )

    db.session.add(
        project
    )

    db.session.commit()

    return redirect(
        url_for(
            "main.project_detail",
            project_id=project.id
        )
    )


# =====================================================
# VER PROYECTO
# =====================================================

@main.route(
    "/projects/<int:project_id>"
)
def project_detail(project_id):
    from app.services.project_analysis import analysis_pending

    project = Project.query.get_or_404(
        project_id
    )

    interviews = (
        Interview.query
        .filter_by(
            project_id=project.id
        )
        .order_by(
            Interview.created_at.desc()
        )
        .all()
    )

    # =================================================
    # ÚLTIMO SRS GENERADO
    # =================================================

    latest_srs = (
        SRSDocument.query
        .filter_by(
            project_id=project.id
        )
        .order_by(
            SRSDocument.created_at.desc()
        )
        .first()
    )

    return render_template(
        "project.html",
        project=project,
        interviews=interviews,
        analysis_pending=analysis_pending(project.id),
        project_context=get_project_context(project.id),
        latest_srs=latest_srs
    )


# =====================================================
# SUBIR ENTREVISTA
# =====================================================

@main.route(
    "/projects/<int:project_id>/interviews",
    methods=["POST"]
)
def upload_interview(project_id):

    project = Project.query.get_or_404(
        project_id
    )

    audios = request.files.getlist('audio')
    if not audios or any(not audio.filename or not allowed_audio(audio.filename) for audio in audios):
        flash('Selecciona uno o varios audios con formato admitido de la misma entrevista.', 'warning')
        return redirect(url_for('main.project_detail', project_id=project.id))

    saved_paths = []
    try:
        interview = Interview(project_id=project.id)
        db.session.add(interview)
        for position, audio in enumerate(audios, 1):
            extension = audio.filename.rsplit('.', 1)[1].lower()
            filename = f'{uuid4().hex}.{extension}'
            path = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
            saved_paths.append(path)
            audio.save(path)
            interview.audio_parts.append(InterviewAudioPart(
                position=position, audio_path=filename,
                original_name=secure_filename(audio.filename) or f'audio.{extension}'))
            if position == 1:
                interview.audio_path = filename  # Compatibility with existing integrations.
        db.session.commit()
    except Exception:
        db.session.rollback()
        for path in saved_paths:
            if os.path.isfile(path):
                os.remove(path)
        current_app.logger.exception('No se pudo guardar la entrevista con sus fragmentos.')
        flash('No se pudo guardar la entrevista. Vuelve a cargar sus audios.', 'warning')
        return redirect(url_for('main.project_detail', project_id=project.id))

    flash(f'Entrevista creada con {len(audios)} archivo(s). Revisa su orden antes de transcribir.', 'success')

    return redirect(
        url_for(
            "main.interview_detail",
            interview_id=interview.id
        )
    )


# =====================================================
# VER ENTREVISTA
# =====================================================


def audio_order_locked(interview):
    return bool(interview.transcription or interview.original_transcription or interview.corrected_transcription
                or interview.clarifications or Requirement.query.filter_by(interview_id=interview.id).first())


@main.route('/interviews/<int:interview_id>/audio-order', methods=['POST'])
def order_interview_audio(interview_id):
    interview = Interview.query.get_or_404(interview_id)
    target = url_for('main.interview_detail', interview_id=interview.id)
    if audio_order_locked(interview):
        flash('El orden solo puede cambiarse antes de transcribir o analizar la entrevista.', 'warning')
        return redirect(target)
    parts = list(interview.audio_parts)
    try:
        positions = [int(request.form.get(f'position_{part.id}', '')) for part in parts]
        if not parts or sorted(positions) != list(range(1, len(parts) + 1)):
            raise ValueError('invalid order')
    except ValueError:
        flash('Indica un orden consecutivo, sin números repetidos, para todos los fragmentos.', 'warning')
        return redirect(target)
    for part, position in zip(parts, positions):
        part.position = position
    interview.audio_path = parts[positions.index(1)].audio_path
    db.session.commit()
    flash('Orden de los fragmentos guardado.', 'success')
    return redirect(target)

@main.route(
    "/interviews/<int:interview_id>"
)
def interview_detail(interview_id):

    interview = Interview.query.get_or_404(
        interview_id
    )

    project = Project.query.get_or_404(
        interview.project_id
    )

    clarifications = interview.clarifications
    replaced_ids = {item.correction_of_id for item in clarifications if item.correction_of_id}
    visible_clarifications = [item for item in clarifications if item.id not in replaced_ids]
    initial_text = (interview.corrected_transcription or interview.original_transcription
                    or interview.transcription or '')
    sections = [initial_text]
    for number, item in enumerate(visible_clarifications, 1):
        sections.append(f'Aclaración {number} — {item.code}\n{item.transcription}')
    current_transcription = '\n\n'.join(sections)
    has_previous_text = bool((interview.corrected_transcription and
                             interview.corrected_transcription != interview.original_transcription) or replaced_ids)

    return render_template(
        "interview.html",
        interview=interview,
        project=project,
        current_transcription=current_transcription,
        initial_text=initial_text,
        has_previous_text=has_previous_text,
        audio_order_locked=audio_order_locked(interview),
        visible_clarifications=visible_clarifications
    )


@main.route('/interviews/<int:interview_id>/transcription-history/delete', methods=['POST'])
def delete_transcription_history(interview_id):
    from app.models import TranscriptionCorrection
    from app.services.clarification_service import consolidate
    interview = Interview.query.get_or_404(interview_id)
    items = RequirementClarification.query.filter_by(interview_id=interview.id).all()
    replaced_ids = {item.correction_of_id for item in items if item.correction_of_id}
    try:
        # Retain only citations already used by RF fiches, not full old transcripts.
        for requirement in Requirement.query.filter_by(interview_id=interview.id).all():
            quotes = [requirement.source_excerpt or '', requirement.retained_evidence or '']
            for row in requirement.specification_rows:
                quotes.extend(row['values'])
            requirement.retained_evidence = '\n'.join(dict.fromkeys(q for q in quotes if q))
        TranscriptionCorrection.query.filter_by(interview_id=interview.id).delete(synchronize_session=False)
        if interview.corrected_transcription:
            interview.original_transcription = interview.corrected_transcription
            interview.transcription = interview.corrected_transcription
        for item in items:
            if item.id in replaced_ids:
                # Keep the audio record, but remove its obsolete text.
                item.transcription = ''
                item.status = 'superseded'
                item.error = None
                item.fields = '[]'
            item.correction_of_id = None
            item.previous_specification = None
        db.session.flush()
        if interview.clarifications:
            consolidate(interview)
        db.session.commit()
        flash('Historial de textos eliminado. Se conservaron el texto vigente, los audios y las citas de los requisitos.', 'success')
    except Exception:
        db.session.rollback()
        flash('No se pudo borrar el historial. No se realizaron cambios.', 'warning')
    return redirect(url_for('main.interview_detail', interview_id=interview.id))


# =====================================================
# AGENTE 1 - TRANSCRIPCIÓN
# =====================================================

@main.route(
    "/interviews/<int:interview_id>/transcribe",
    methods=["POST"]
)
def transcribe_interview(interview_id):

    interview = Interview.query.get_or_404(
        interview_id
    )

    agent = TranscriptionAgent()

    try:

        agent.process(
            interview.id
        )

    except Exception as error:

        print(
            f"Error Agente 1: {error}"
        )
        flash(str(error), 'warning')

    return redirect(
        url_for(
            "main.interview_detail",
            interview_id=interview.id
        )
    )


# =====================================================
# AGENTE 2 - ANALIZAR REQUISITOS
# =====================================================

@main.route(
    "/interviews/<int:interview_id>/requirements",
    methods=["POST"]
)
def analyze_requirements(interview_id):

    interview = Interview.query.get_or_404(
        interview_id
    )

    from app.services.project_analysis import analyze_project
    try:
        analyze_project(interview.project_id)

    except Exception as error:

        print(
            f"Error Agente 2: {error}"
        )
        db.session.rollback()
        flash(str(error), 'warning')

    return redirect(
        url_for(
            "main.project_requirements",
            project_id=interview.project_id
        )
    )


# =====================================================
# VER REQUISITOS
# =====================================================

@main.route(
    "/interviews/<int:interview_id>/requirements"
)
def view_requirements(interview_id):

    interview = Interview.query.get_or_404(
        interview_id
    )
    if db.session.get(ProjectAnalysis, interview.project_id):
        return redirect(url_for('main.project_requirements', project_id=interview.project_id))

    project = Project.query.get_or_404(
        interview.project_id
    )

    requirements = (
        Requirement.query
        .filter_by(
            interview_id=interview.id
        )
        .order_by(
            Requirement.id.asc()
        )
        .all()
    )

    # =================================================
    # CONTEXTOS RAG
    # =================================================

    project_context = get_project_context(project.id)

    return render_template(
        "requirements.html",
        interview=interview,
        project=project,
        requirements=requirements,
        project_context=project_context,
        has_enrichment=bool(project_context)
    )


# =====================================================
# AGENTE 3 - ENRIQUECIMIENTO RAG
# =====================================================

@main.route(
    "/interviews/<int:interview_id>/enrich",
    methods=["POST"]
)
def enrich_requirements(interview_id):
    interview = Interview.query.get_or_404(interview_id)
    enrich_project(interview.project_id)
    return redirect(url_for("main.project_context_page", project_id=interview.project_id))


def get_project_context(project_id):
    record = db.session.get(ProjectContext, project_id)
    return load_enriched_context(record.content) if record else None


@main.route('/projects/<int:project_id>/context')
def project_context_page(project_id):
    project = Project.query.get_or_404(project_id)
    interviews = Interview.query.filter_by(project_id=project.id).order_by(Interview.id).all()
    return render_template('context_page.html', project=project, interviews=interviews,
                           project_context=get_project_context(project.id))


@main.route("/projects/<int:project_id>/enrich", methods=["POST"])
def enrich_project(project_id):
    Project.query.get_or_404(project_id)
    try:
        EnrichmentAgent().process_project(project_id)
    except Exception as error:
        from flask import flash
        flash(f"No se pudo generar el contexto del proyecto: {error}", "warning")
    return redirect(url_for("main.project_context_page", project_id=project_id))


# =====================================================
# AGENTE 4 - GENERAR SRS
# =====================================================

@main.route(
    "/projects/<int:project_id>/srs/generate",
    methods=["POST"]
)
def generate_srs(project_id):

    project = Project.query.get_or_404(
        project_id
    )

    # Verificar que existan RF
    # antes de generar el documento.
    requirements = (
        Requirement.query
        .filter_by(
            project_id=project.id
        )
        .all()
    )

    if not requirements:

        print(
            "Agente 4 → el proyecto "
            "no tiene requisitos funcionales."
        )

        return redirect(
            url_for(
                "main.project_detail",
                project_id=project.id
            )
        )

    agent = SRSAgent()

    try:

        result = agent.process(
            project.id
        )

        document_id = result.get(
            "document_id"
        )

        if document_id:

            return redirect(
                url_for(
                    "main.view_srs",
                    document_id=document_id
                )
            )

    except Exception as error:

        print(
            f"Error Agente 4: {error}"
        )

    return redirect(
        url_for(
            "main.project_detail",
            project_id=project.id
        )
    )


# =====================================================
# VER DOCUMENTO SRS
# =====================================================

@main.route(
    "/srs/<int:document_id>"
)
def view_srs(document_id):

    document = (
        SRSDocument.query
        .get_or_404(
            document_id
        )
    )

    project = (
        Project.query
        .get_or_404(
            document.project_id
        )
    )

    return render_template(
        "srs.html",
        document=document,
        project=project
    )


# =====================================================
# DESCARGAR DOCUMENTO WORD
# =====================================================

@main.route(
    "/srs/<int:document_id>/download"
)
def download_srs(document_id):

    document = (
        SRSDocument.query
        .get_or_404(
            document_id
        )
    )

    project = (
        Project.query
        .get_or_404(
            document.project_id
        )
    )

    service = DocumentService()

    buffer = service.create_docx(
        document.content
    )

    safe_project_name = secure_filename(
        project.name
    )

    if not safe_project_name:
        safe_project_name = (
            f"proyecto_{project.id}"
        )

    filename = (
        f"SRS_{safe_project_name}.docx"
    )

    return send_file(
        buffer,
        as_attachment=True,
        download_name=filename,
        mimetype=(
            "application/"
            "vnd.openxmlformats-officedocument."
            "wordprocessingml.document"
        )
    )
# =====================================================
# ELIMINAR PROYECTO
# =====================================================

@main.route(
    "/projects/<int:project_id>/delete",
    methods=["POST"]
)
def delete_project(project_id):

    project = Project.query.get_or_404(
        project_id
    )

    try:

        # =============================================
        # ELIMINAR AUDIOS DE LAS ENTREVISTAS
        # =============================================

        interviews = (
            Interview.query
            .filter_by(
                project_id=project.id
            )
            .all()
        )

        for interview in interviews:
            from app.models import TranscriptionCorrection
            TranscriptionCorrection.query.filter_by(interview_id=interview.id).delete(synchronize_session=False)
            for part in interview.audio_parts:
                part_path = os.path.join(current_app.config['UPLOAD_FOLDER'], part.audio_path)
                if os.path.isfile(part_path):
                    os.remove(part_path)
            InterviewAudioPart.query.filter_by(interview_id=interview.id).delete(synchronize_session=False)
            for item in RequirementClarification.query.filter_by(interview_id=interview.id).all():
                extra_path = os.path.join(current_app.config['UPLOAD_FOLDER'], item.audio_path)
                if os.path.isfile(extra_path):
                    os.remove(extra_path)
                db.session.delete(item)
        db.session.flush()

        for interview in interviews:

            if interview.audio_path:

                audio_path = os.path.join(
                    current_app.config[
                        "UPLOAD_FOLDER"
                    ],
                    interview.audio_path
                )

                if os.path.exists(
                    audio_path
                ):

                    try:

                        os.remove(
                            audio_path
                        )

                    except Exception as error:

                        print(
                            "No se pudo eliminar "
                            f"el audio: {error}"
                        )

        # =============================================
        # ELIMINAR REQUISITOS
        # =============================================

        Requirement.query.filter_by(
            project_id=project.id
        ).delete(
            synchronize_session=False
        )

        # =============================================
        # ELIMINAR DOCUMENTOS SRS
        # =============================================

        SRSDocument.query.filter_by(
            project_id=project.id
        ).delete(
            synchronize_session=False
        )

        # =============================================
        # ELIMINAR ENTREVISTAS
        # =============================================

        Interview.query.filter_by(
            project_id=project.id
        ).delete(
            synchronize_session=False
        )

        # =============================================
        # ELIMINAR PROYECTO
        # =============================================

        ProjectContext.query.filter_by(project_id=project.id).delete(synchronize_session=False)
        ProjectAnalysis.query.filter_by(project_id=project.id).delete(synchronize_session=False)

        db.session.delete(
            project
        )

        db.session.commit()

        print(
            f"Proyecto {project_id} eliminado."
        )

    except Exception as error:

        db.session.rollback()

        print(
            f"Error eliminando proyecto: {error}"
        )

        return redirect(
            url_for(
                "main.project_detail",
                project_id=project.id
            )
        )

    return redirect(
        url_for(
            "main.index"
        )
    )
# =====================================================
# ORQUESTADOR - PROCESAR ENTREVISTA COMPLETA
# =====================================================

@main.route('/projects/<int:project_id>/requirements', methods=['GET', 'POST'])
def project_requirements(project_id):
    from app.services.project_analysis import analyze_project, analysis_pending
    project = Project.query.get_or_404(project_id)
    if request.method == 'POST':
        try:
            analyze_project(project.id)
            flash('Análisis conjunto actualizado. Se conservaron los requisitos con aclaraciones.', 'success')
        except Exception as error:
            db.session.rollback()
            flash(f'No se pudo completar el análisis: {error}', 'warning')
        return redirect(url_for('main.project_requirements', project_id=project.id))
    requirements = Requirement.query.filter_by(project_id=project.id).order_by(Requirement.id).all()
    return render_template('requirements.html', project=project, interview=None, project_wide=True,
        requirements=requirements, analysis_pending=analysis_pending(project.id),
        project_context=get_project_context(project.id))


@main.route('/projects/<int:project_id>/process-all', methods=['POST'])
def process_project_all(project_id):
    Project.query.get_or_404(project_id)
    try:
        result = Orchestrator().process_project(project_id)
        return redirect(url_for('main.view_srs', document_id=result['document_id']))
    except Exception as error:
        db.session.rollback()
        flash(f'No se pudo completar el procesamiento: {error}', 'warning')
        return redirect(url_for('main.project_detail', project_id=project_id))


@main.route(
    "/interviews/<int:interview_id>/process-all",
    methods=["POST"]
)
def process_interview_all(
    interview_id
):

    interview = (
        Interview.query
        .get_or_404(
            interview_id
        )
    )

    try:

        print()
        print("=" * 60)

        print(
            "FLASK → ejecutando "
            "orquestador..."
        )

        print("=" * 60)

        orchestrator = (
            Orchestrator()
        )

        result = (
            orchestrator
            .process_project(
                interview.project_id
            )
        )

        document_id = (
            result.get(
                "document_id"
            )
        )

        if not document_id:

            raise ValueError(
                "El orquestador no devolvió "
                "el ID del documento SRS."
            )

        print(
            "FLASK → abriendo "
            f"documento {document_id}"
        )

        # =============================================
        # IR DIRECTAMENTE AL SRS
        # =============================================

        return redirect(
            url_for(
                "main.view_srs",
                document_id=document_id
            )
        )

    except Exception as error:
        db.session.rollback()
        flash(f"No se pudo completar el procesamiento: {error}", "warning")


        print()
        print("=" * 60)

        print(
            "ERROR EN PROCESAMIENTO COMPLETO"
        )

        print(
            type(error).__name__
        )

        print(
            str(error)
        )

        print("=" * 60)

        return redirect(
            url_for(
                "main.project_detail",
                project_id=interview.project_id
            )
        )

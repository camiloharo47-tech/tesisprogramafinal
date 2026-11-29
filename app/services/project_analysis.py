"""Cumulative extraction from general interviews; RF clarifications stay local."""
from collections import Counter
from datetime import datetime
import hashlib
import json
import re

from app import db
from app.models import Project, ProjectAnalysis, Interview, Requirement, RequirementClarification
from app.services.functional_context import fold


def general_text(interview):
    if interview.corrected_transcription:
        return interview.corrected_transcription.strip()
    if interview.original_transcription is not None:
        return interview.original_transcription.strip()
    if interview.clarifications:
        raise ValueError(f'La entrevista {interview.id} necesita recuperar su texto inicial antes del análisis conjunto.')
    return (interview.transcription or '').strip()


def sources(project_id):
    return [(item.id, general_text(item)) for item in
            Interview.query.filter_by(project_id=project_id).order_by(Interview.id).all()]


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def analysis_pending(project_id):
    previous = db.session.get(ProjectAnalysis, project_id)
    try:
        return previous is None or previous.source_fingerprint != fingerprint(sources(project_id))
    except ValueError:
        return True


def normalized(text):
    return re.sub(r'\W+', ' ', fold(text or '')).strip()


def rows_snapshot(rows):
    return [{column.name: getattr(row, column.name) for column in Requirement.__table__.columns}
            for row in rows]


def analyze_project(project_id, extractor=None, transcriber=None):
    from app.agents.requirements_agent import RequirementsAgent
    from app.agents.transcription_agent import TranscriptionAgent
    from app.services.requirement_quality import sync_quality

    if not db.session.get(Project, project_id):
        raise ValueError('El proyecto no existe.')
    interviews = Interview.query.filter_by(project_id=project_id).order_by(Interview.id).all()
    if not interviews:
        raise ValueError('Carga al menos una entrevista en el proyecto.')
    for interview in interviews:
        if not general_text(interview):
            transcriber = transcriber or TranscriptionAgent()
            transcriber.process(interview.id)
    input_sources = sources(project_id)
    if any(not text for _, text in input_sources):
        raise ValueError('Falta transcribir una entrevista. No se reemplazaron los requisitos.')
    combined = '\n\n'.join(text for _, text in input_sources)
    old = Requirement.query.filter_by(project_id=project_id).order_by(Requirement.id).all()
    before = rows_snapshot(old)
    extractor = extractor or RequirementsAgent()
    extractor.strict_extraction = True
    candidates = extractor.extract_transcription(combined)
    if not candidates and old:
        raise ValueError('El análisis no obtuvo requisitos. Se conservan los resultados anteriores para revisarlos.')

    # A long model call must not overwrite edits/clarifications made meanwhile.
    db.session.expire_all()
    old = Requirement.query.filter_by(project_id=project_id).order_by(Requirement.id).all()
    if sources(project_id) != input_sources or rows_snapshot(old) != before:
        raise ValueError('El proyecto cambió durante el análisis. Vuelve a ejecutar el análisis conjunto.')
    protected = {row.requirement_id for row in RequirementClarification.query.join(
        Requirement, Requirement.id == RequirementClarification.requirement_id
    ).filter(Requirement.project_id == project_id).all()}
    protected.update(row.id for row in old if row.has_applied_clarification)
    source_counts = Counter(normalized(c['source_excerpt']) for c in candidates)
    used = set()
    next_code = max([int(r.code[3:]) for r in old if re.fullmatch(r'RF-\d+', r.code)] or [0])
    analysis = db.session.get(ProjectAnalysis, project_id)
    if analysis is None:
        analysis = ProjectAnalysis(project_id=project_id, source_text=combined,
            source_fingerprint=fingerprint(input_sources),
            interview_ids=json.dumps([i for i, _ in input_sources]))
        db.session.add(analysis)

    try:
        for candidate in candidates:
            description = normalized(candidate['description'])
            excerpt = normalized(candidate['source_excerpt'])
            matches = [row for row in old if row.id not in used and normalized(row.description) == description]
            if not matches and source_counts[excerpt] == 1:
                matches = [row for row in old if row.id not in used and normalized(row.source_excerpt) == excerpt]
            row = matches[0] if len(matches) == 1 else None
            if row is not None:
                used.add(row.id)
                if row.id in protected:
                    continue  # Never reassign, reapply or overwrite a clarification.
            else:
                next_code += 1
                origin = next((i for i, text in input_sources if
                    normalized(candidate['source_excerpt']) in normalized(text)), input_sources[0][0])
                row = Requirement(project_id=project_id, interview_id=origin, code=f'RF-{next_code:03d}')
                db.session.add(row)
            for key in ('description', 'actor', 'priority', 'priority_reason', 'source_excerpt',
                        'ambiguity_detected', 'ambiguity_reason', 'verifiable', 'verification_reason'):
                setattr(row, key, candidate.get(key))
            row.specification = json.dumps(candidate['specification'], ensure_ascii=False)
            # Preserve cited evidence from other interviews without placing their
            # text (or any clarification) into the original interview record.
            scope = candidate['specification'].get('scope', [])
            row.retained_evidence = '\n'.join([candidate['source_excerpt']] +
                [quote for quote in scope if isinstance(quote, str) and
                 re.sub(r'\s+', ' ', quote).strip() in re.sub(r'\s+', ' ', combined)])
            sync_quality(row, llm=extractor.ollama)
        for row in old:
            if row.id not in used and row.id not in protected:
                db.session.delete(row)
        analysis.source_text = combined
        analysis.source_fingerprint = fingerprint(input_sources)
        analysis.interview_ids = json.dumps([i for i, _ in input_sources])
        analysis.updated_at = datetime.utcnow()
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return Requirement.query.filter_by(project_id=project_id).order_by(Requirement.id).all()

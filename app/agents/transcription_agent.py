import os

from flask import current_app

from app import db
from app.models import Interview
from app.services.whisper_service import WhisperService


class TranscriptionAgent:

    def __init__(self):

        self.whisper = WhisperService(
            model_name="base"
        )

    def process(self, interview_id):

        interview = db.session.get(
            Interview,
            interview_id
        )

        if not interview:
            raise ValueError(
                "La entrevista no existe."
            )

        if interview.clarifications:
            raise ValueError('La entrevista tiene aclaraciones. Se conserva la versión original; añade nuevos audios desde el RF.')

        parts = list(interview.audio_parts)
        filenames = [part.audio_path for part in parts] if parts else [interview.audio_path]
        if not all(filenames):
            raise ValueError(
                "La entrevista no tiene audio."
            )

        paths = [os.path.join(current_app.config['UPLOAD_FOLDER'], name) for name in filenames]
        for number, path in enumerate(paths, 1):
            if not os.path.isfile(path):
                raise FileNotFoundError(f'No se encontró el archivo de audio del fragmento {number}.')

        print(
            f"Agente 1 → transcribiendo entrevista "
            f"{interview_id}..."
        )

        # Publish one complete transcript atomically. A failed part must not
        # expose a partial interview to extraction or replace an accepted text.
        transcripts = []
        for number, path in enumerate(paths, 1):
            try:
                text = self.whisper.transcribe(path)
                if not text or not text.strip():
                    raise ValueError('Whisper no produjo una transcripción.')
                transcripts.append(text.strip())
            except Exception as error:
                raise ValueError(f'No se pudo transcribir el fragmento {number} de {len(paths)}: {error}') from error
        # Do not insert sentence boundaries: a recording may have been cut
        # between a verb and its object or between a question and its answer.
        transcription = ' '.join(transcripts)

        if parts:
            db.session.expire(interview, ['audio_parts'])
            if [part.audio_path for part in interview.audio_parts] != filenames:
                raise ValueError('El orden de los fragmentos cambió durante el procesamiento. Vuelve a transcribir la entrevista.')

        interview.transcription = transcription
        interview.original_transcription = transcription
        interview.corrected_transcription = None

        db.session.commit()

        print(
            "Agente 1 → transcripción completada."
        )

        return transcription

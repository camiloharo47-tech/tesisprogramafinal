import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

from app import create_app, db
from app.models import Project, Interview, InterviewAudioPart, Requirement
from app.agents.transcription_agent import TranscriptionAgent
from app.agents.requirements_agent import RequirementsAgent
from app.orchestrator.orchestrator import Orchestrator


class InterviewAudioPartsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.app = create_app({'TESTING': True,
            'SQLALCHEMY_DATABASE_URI': 'sqlite:///' + str(root / 'test.db'),
            'UPLOAD_FOLDER': str(root / 'uploads'), 'GENERATED_FOLDER': str(root / 'generated')})
        self.ctx = self.app.app_context()
        self.ctx.push()
        project = Project(name='Proyecto de prueba')
        db.session.add(project)
        db.session.commit()
        self.project_id = project.id
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.engine.dispose()
        self.ctx.pop()
        self.temp.cleanup()

    def upload(self, names=('parte1.mp3', 'parte2.mp3')):
        response = self.client.post(f'/projects/{self.project_id}/interviews',
            data={'audio': [(io.BytesIO(str(n).encode()), name) for n, name in enumerate(names)]},
            content_type='multipart/form-data')
        return response

    def test_multiple_upload_creates_one_interview_and_keeps_order(self):
        response = self.upload(('parte3.mp3', 'parte1.mp3', 'parte2.mp3', 'parte4.mp3'))
        self.assertEqual(response.status_code, 302)
        interview = Interview.query.one()
        self.assertEqual(interview.audio_count, 4)
        self.assertEqual([p.original_name for p in interview.audio_parts],
                         ['parte3.mp3', 'parte1.mp3', 'parte2.mp3', 'parte4.mp3'])
        self.assertEqual([p.position for p in interview.audio_parts], [1, 2, 3, 4])
        self.assertEqual(interview.audio_path, interview.audio_parts[0].audio_path)
        self.assertEqual(len({p.audio_path for p in interview.audio_parts}), 4)
        self.assertTrue(all(Path(self.app.config['UPLOAD_FOLDER'], p.audio_path).is_file()
                            for p in interview.audio_parts))
        html = self.client.get(response.location).get_data(as_text=True)
        self.assertIn('Guardar orden de los fragmentos', html)
        self.assertIn('una sola entrevista', html)
        self.assertIn('multiple', self.client.get(f'/projects/{self.project_id}').get_data(as_text=True))

    def test_invalid_file_rejects_entire_upload(self):
        self.upload(('parte1.mp3', 'parte2.exe'))
        self.assertEqual(Interview.query.count(), 0)
        self.assertEqual(InterviewAudioPart.query.count(), 0)
        self.assertEqual(list(Path(self.app.config['UPLOAD_FOLDER']).iterdir()), [])

    def test_storage_failure_rolls_back_rows_and_files(self):
        from werkzeug.datastructures import FileStorage
        original = FileStorage.save
        def fail_second(file, destination, *args, **kwargs):
            original(file, destination, *args, **kwargs)
            if file.filename == 'parte2.mp3':
                raise OSError('Disco de prueba lleno')
        with patch.object(FileStorage, 'save', fail_second):
            self.upload()
        self.assertEqual(Interview.query.count(), 0)
        self.assertEqual(InterviewAudioPart.query.count(), 0)
        self.assertEqual(list(Path(self.app.config['UPLOAD_FOLDER']).iterdir()), [])

    def test_order_is_validated_and_locked_after_transcription(self):
        self.upload()
        interview = Interview.query.one()
        first, second = interview.audio_parts
        url = f'/interviews/{interview.id}/audio-order'
        self.client.post(url, data={f'position_{first.id}': 1, f'position_{second.id}': 1})
        self.assertEqual((first.position, second.position), (1, 2))
        self.client.post(url, data={f'position_{first.id}': 2, f'position_{second.id}': 1})
        self.assertEqual((first.position, second.position), (2, 1))
        self.assertEqual(interview.audio_path, second.audio_path)
        interview.transcription = 'Texto completo.'
        db.session.commit()
        self.client.post(url, data={f'position_{first.id}': 1, f'position_{second.id}': 2})
        self.assertEqual((first.position, second.position), (2, 1))
        self.assertNotIn('Guardar orden de los fragmentos',
                         self.client.get(f'/interviews/{interview.id}').get_data(as_text=True))

    def test_transcription_joins_all_parts_in_saved_order(self):
        self.upload()
        interview = Interview.query.one()
        first, second = interview.audio_parts
        self.client.post(f'/interviews/{interview.id}/audio-order',
                         data={f'position_{first.id}': 2, f'position_{second.id}': 1})
        db.session.expire_all()
        with patch('app.agents.transcription_agent.WhisperService') as whisper:
            whisper.return_value.transcribe.side_effect = ['Primera mitad.', 'Segunda mitad.']
            text = TranscriptionAgent().process(interview.id)
            paths = [Path(call.args[0]).name for call in whisper.return_value.transcribe.call_args_list]
        self.assertEqual(paths, [second.audio_path, first.audio_path])
        self.assertEqual(text, 'Primera mitad. Segunda mitad.')
        self.assertEqual(interview.transcription, text)
        self.assertEqual(interview.original_transcription, text)

    def test_failed_part_does_not_publish_partial_or_erase_previous_text(self):
        self.upload()
        interview = Interview.query.one()
        for previous in (None, 'Versión completa anterior.'):
            interview.transcription = interview.original_transcription = previous
            interview.corrected_transcription = previous
            db.session.commit()
            with patch('app.agents.transcription_agent.WhisperService') as whisper:
                whisper.return_value.transcribe.side_effect = ['Primera parte.', '   ']
                with self.assertRaisesRegex(ValueError, 'fragmento 2 de 2'):
                    TranscriptionAgent().process(interview.id)
            self.assertEqual(interview.transcription, previous)
            self.assertEqual(interview.original_transcription, previous)
            self.assertEqual(interview.corrected_transcription, previous)

    def test_missing_audio_is_detected_before_transcribing(self):
        self.upload()
        interview = Interview.query.one()
        Path(self.app.config['UPLOAD_FOLDER'], interview.audio_parts[1].audio_path).unlink()
        with patch('app.agents.transcription_agent.WhisperService') as whisper:
            with self.assertRaisesRegex(FileNotFoundError, 'fragmento 2'):
                TranscriptionAgent().process(interview.id)
            whisper.return_value.transcribe.assert_not_called()

    def test_order_change_during_transcription_cannot_publish_wrong_order(self):
        self.upload()
        interview = Interview.query.one()
        first, second = interview.audio_parts
        def transcribe(path):
            if Path(path).name == second.audio_path:
                first.position, second.position = 2, 1
                db.session.commit()
            return 'Texto de un fragmento.'
        with patch('app.agents.transcription_agent.WhisperService') as whisper:
            whisper.return_value.transcribe.side_effect = transcribe
            with self.assertRaisesRegex(ValueError, 'orden de los fragmentos cambió'):
                TranscriptionAgent().process(interview.id)
        self.assertIsNone(interview.transcription)

    def test_legacy_single_audio_remains_supported(self):
        Path(self.app.config['UPLOAD_FOLDER'], 'legacy.mp3').write_bytes(b'audio')
        interview = Interview(project_id=self.project_id, audio_path='legacy.mp3')
        db.session.add(interview)
        db.session.commit()
        with patch('app.agents.transcription_agent.WhisperService') as whisper:
            whisper.return_value.transcribe.return_value = 'Entrevista antigua.'
            self.assertEqual(TranscriptionAgent().process(interview.id), 'Entrevista antigua.')
        self.assertEqual(interview.audio_count, 1)

    def test_extraction_uses_details_from_the_next_fragment(self):
        self.upload()
        interview = Interview.query.one()
        other = Interview(project_id=self.project_id, transcription='El sistema deberá reservar hoteles.')
        db.session.add(other)
        db.session.commit()
        with patch('app.agents.transcription_agent.WhisperService') as whisper:
            whisper.return_value.transcribe.side_effect = [
                'El sistema deberá registrar ventas.',
                'Los datos de entrada son producto y cantidad. Si no hay stock, no se guarda la venta.']
            TranscriptionAgent().process(interview.id)
        agent = RequirementsAgent()
        agent.ollama.generate_json = Mock(return_value={'starts': []})
        results = agent.process(interview.id)
        self.assertEqual(len(results), 1)
        fields = results[0]['specification']['fields']
        self.assertIn('Los datos de entrada son producto y cantidad.', fields['inputs'])
        self.assertTrue(any('stock' in quote for quote in results[0]['specification']['scope']))
        self.assertEqual(Requirement.query.one().interview_id, interview.id)
        self.assertNotIn('hoteles', json.dumps(results))

    def test_orchestrator_waits_for_all_parts_then_extracts_once(self):
        self.upload()
        interview = Interview.query.one()
        with patch('app.agents.transcription_agent.WhisperService') as whisper, \
             patch('app.orchestrator.orchestrator.RequirementsAgent') as extractor, \
             patch('app.orchestrator.orchestrator.EnrichmentAgent') as enrichment, \
             patch('app.orchestrator.orchestrator.SRSAgent') as srs:
            whisper.return_value.transcribe.side_effect = ['Parte uno.', 'Parte dos.']
            def extract(interview_id):
                self.assertEqual(db.session.get(Interview, interview_id).transcription,
                                 'Parte uno. Parte dos.')
                return [{'description': 'Función de prueba'}]
            extractor.return_value.process.side_effect = extract
            enrichment.return_value.process_project.return_value = None
            srs.return_value.process.return_value = {'document_id': 1}
            Orchestrator().process_interview(interview.id)
            extractor.return_value.process.assert_called_once_with(interview.id)
            self.assertEqual(whisper.return_value.transcribe.call_count, 2)

    def test_fragment_boundary_does_not_split_an_unfinished_sentence(self):
        self.upload()
        interview = Interview.query.one()
        with patch('app.agents.transcription_agent.WhisperService') as whisper:
            whisper.return_value.transcribe.side_effect = ['El sistema deberá', 'registrar ventas.']
            self.assertEqual(TranscriptionAgent().process(interview.id),
                             'El sistema deberá registrar ventas.')

    def test_failure_stops_extraction_and_later_stages(self):
        self.upload()
        interview = Interview.query.one()
        with patch('app.agents.transcription_agent.WhisperService') as whisper, \
             patch('app.orchestrator.orchestrator.RequirementsAgent') as extractor, \
             patch('app.orchestrator.orchestrator.EnrichmentAgent') as enrichment, \
             patch('app.orchestrator.orchestrator.SRSAgent') as srs:
            whisper.return_value.transcribe.side_effect = ['Parte uno.', RuntimeError('Fallo ASR')]
            with self.assertRaisesRegex(ValueError, 'fragmento 2'):
                Orchestrator().process_interview(interview.id)
            extractor.return_value.process.assert_not_called()
            enrichment.return_value.process_project.assert_not_called()
            srs.return_value.process.assert_not_called()

    def test_delete_project_removes_all_part_files_and_rows(self):
        self.upload()
        self.client.post(f'/projects/{self.project_id}/delete')
        self.assertEqual(InterviewAudioPart.query.count(), 0)
        self.assertEqual(Interview.query.count(), 0)
        self.assertEqual(list(Path(self.app.config['UPLOAD_FOLDER']).iterdir()), [])


if __name__ == '__main__':
    unittest.main()

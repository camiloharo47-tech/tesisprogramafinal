import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from app import create_app, db
from app.models import Project, ProjectAnalysis, Interview, Requirement, RequirementClarification
from app.services.project_analysis import analyze_project, analysis_pending, rows_snapshot


class ProjectAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.app = create_app({'TESTING': True,
            'SQLALCHEMY_DATABASE_URI': 'sqlite:///' + str(root / 'test.db'),
            'UPLOAD_FOLDER': str(root / 'uploads'), 'GENERATED_FOLDER': str(root / 'generated')})
        self.ctx = self.app.app_context()
        self.ctx.push()
        self.project = Project(name='Salón')
        db.session.add(self.project)
        db.session.commit()
        self.client = self.app.test_client()
        self.quality = patch('app.services.requirement_quality.sync_quality').start()
        self.addCleanup(patch.stopall)

    def tearDown(self):
        db.session.remove()
        db.engine.dispose()
        self.ctx.pop()
        self.temp.cleanup()

    def interview(self, text, project_id=None):
        row = Interview(project_id=project_id or self.project.id, audio_path='test.mp3',
                        original_transcription=text, transcription=text)
        db.session.add(row)
        db.session.commit()
        return row

    def candidate(self, text='El sistema deberá reservar citas.', scope=None):
        return dict(description=text, source_excerpt=text, actor='Cliente', priority='Alta',
                    ambiguity_detected=False, verifiable=True,
                    specification={'schema_version': 3, 'fields': {}, 'scope': scope or [text]})

    def extractor(self, candidates):
        agent = Mock()
        agent.extract_transcription.return_value = candidates
        return agent

    def analyze(self, candidates):
        return analyze_project(self.project.id, extractor=self.extractor(candidates))

    def test_later_uploads_join_all_sources_and_reuse_transcriptions(self):
        first = self.interview('Primera entrevista.')
        self.interview('Segunda entrevista.')
        agent = self.extractor([self.candidate('Primera entrevista.')])
        analyze_project(self.project.id, extractor=agent)
        first_id = Requirement.query.one().id
        self.assertFalse(analysis_pending(self.project.id))
        third = self.interview(None)
        self.interview('Cuarta entrevista.')
        self.assertTrue(analysis_pending(self.project.id))
        transcriber = Mock()
        def transcribe(interview_id):
            row = db.session.get(Interview, interview_id)
            row.original_transcription = row.transcription = 'Tercera entrevista.'
            db.session.commit()
        transcriber.process.side_effect = transcribe
        analyze_project(self.project.id, extractor=agent, transcriber=transcriber)
        transcriber.process.assert_called_once_with(third.id)
        self.assertEqual(agent.extract_transcription.call_args.args[0],
            'Primera entrevista.\n\nSegunda entrevista.\n\nTercera entrevista.\n\nCuarta entrevista.')
        self.assertEqual(Requirement.query.one().id, first_id)
        self.assertEqual(first.transcription, 'Primera entrevista.')
        self.assertFalse(analysis_pending(self.project.id))

    def test_clarifications_remain_unchanged_and_outside_general_input(self):
        interview = self.interview('El sistema deberá reservar citas.')
        row = self.analyze([self.candidate()])[0]
        clarification = RequirementClarification(requirement_id=row.id, interview_id=interview.id,
            code='AC-001', audio_path='ac.mp3', transcription='Detalle exclusivo del requisito.',
            fields='[]', status='applied', previous_specification=row.specification)
        db.session.add(clarification)
        interview.corrected_transcription = 'El sistema deberá reservar citas corregidas.'
        interview.transcription = interview.corrected_transcription + '\nDetalle exclusivo del requisito.'
        db.session.commit()
        before = rows_snapshot([row])
        clarification_before = {c.name: getattr(clarification, c.name)
                                for c in RequirementClarification.__table__.columns}
        self.interview('El sistema deberá registrar pagos.')
        agent = self.extractor([self.candidate(), self.candidate('El sistema deberá registrar pagos.')])
        analyze_project(self.project.id, extractor=agent)
        self.assertNotIn('Detalle exclusivo', agent.extract_transcription.call_args.args[0])
        self.assertIn('citas corregidas', agent.extract_transcription.call_args.args[0])
        self.assertEqual(rows_snapshot([row]), before)
        self.assertEqual({c.name: getattr(clarification, c.name)
                          for c in RequirementClarification.__table__.columns}, clarification_before)
        self.assertEqual(Requirement.query.count(), 2)
        # A clarification alone does not invalidate the general-interview analysis.
        interview.transcription += '\nOtra aclaración.'
        db.session.commit()
        self.assertFalse(analysis_pending(self.project.id))

    def test_unmatched_requirement_with_pending_clarification_is_preserved(self):
        interview = self.interview('Primera entrevista.')
        row = self.analyze([self.candidate('Primera entrevista.')])[0]
        db.session.add(RequirementClarification(requirement_id=row.id, interview_id=interview.id,
            code='AC-001', audio_path='ac.mp3', transcription='', fields='[]', status='pending'))
        db.session.commit()
        before = rows_snapshot([row])
        self.analyze([self.candidate('Otra función.')])
        self.assertEqual(rows_snapshot([row]), before)
        self.assertEqual(RequirementClarification.query.one().requirement_id, row.id)

    def test_other_projects_are_excluded(self):
        self.interview('Proyecto actual.')
        other = Project(name='Otro')
        db.session.add(other)
        db.session.commit()
        self.interview('No incluir.', other.id)
        agent = self.extractor([])
        analyze_project(self.project.id, extractor=agent)
        agent.extract_transcription.assert_called_once_with('Proyecto actual.')

    def test_real_extractor_reads_functions_from_both_interviews(self):
        from app.agents.requirements_agent import RequirementsAgent
        first = 'El sistema deberá registrar libros con título y autor.'
        second = 'El sistema deberá consultar préstamos por fecha.'
        self.interview(first)
        self.interview(second)
        agent = RequirementsAgent()
        agent.ollama = Mock()
        agent.ollama.generate_json.return_value = {}
        rows = analyze_project(self.project.id, extractor=agent)
        self.assertEqual({row.description for row in rows}, {first, second})
        self.assertEqual(len({row.interview_id for row in rows}), 2)

    def test_failed_or_empty_extraction_keeps_previous_requirements(self):
        self.interview('Primera entrevista.')
        self.analyze([self.candidate('Primera entrevista.')])
        before = rows_snapshot(Requirement.query.all())
        for fail in (True, False):
            agent = self.extractor([])
            if fail:
                agent.extract_transcription.side_effect = RuntimeError('Modelo no disponible')
            with self.assertRaises((ValueError, RuntimeError)):
                analyze_project(self.project.id, extractor=agent)
            self.assertEqual(rows_snapshot(Requirement.query.all()), before)

    def test_failed_transcription_does_not_extract(self):
        self.interview(None)
        agent = self.extractor([])
        transcriber = Mock()
        transcriber.process.side_effect = RuntimeError('Audio ilegible')
        with self.assertRaises(RuntimeError):
            analyze_project(self.project.id, extractor=agent, transcriber=transcriber)
        agent.extract_transcription.assert_not_called()
        self.assertEqual(ProjectAnalysis.query.count(), 0)

    def test_new_upload_during_extraction_requires_retry(self):
        self.interview('Primera entrevista.')
        self.analyze([self.candidate('Primera entrevista.')])
        before = rows_snapshot(Requirement.query.all())
        agent = self.extractor([])
        def concurrent_upload(text):
            self.interview('Carga simultánea.')
            return [self.candidate('Otra función.')]
        agent.extract_transcription.side_effect = concurrent_upload
        with self.assertRaisesRegex(ValueError, 'cambió'):
            analyze_project(self.project.id, extractor=agent)
        self.assertEqual(rows_snapshot(Requirement.query.all()), before)

    def test_persistence_failure_rolls_back_requirements_and_analysis(self):
        self.interview('Primera entrevista.')
        self.analyze([self.candidate('Primera entrevista.')])
        before = rows_snapshot(Requirement.query.all())
        self.quality.side_effect = RuntimeError('Fallo de validación')
        with self.assertRaises(RuntimeError):
            self.analyze([self.candidate('Otra función.')])
        self.assertEqual(rows_snapshot(Requirement.query.all()), before)

    def test_cross_interview_evidence_reaches_fiche_mcp_and_srs(self):
        from app.mcp.servers import database_server
        from app.agents.srs_agent import SRSAgent
        anchor = 'El sistema deberá reservar citas.'
        rule = 'La fecha de la cita es obligatoria.'
        self.interview(anchor)
        self.interview(rule)
        candidate = self.candidate(anchor, [anchor, rule])
        candidate['specification']['fields'] = {'inputs': [rule]}
        row = self.analyze([candidate])[0]
        self.assertIn(rule, next(r['values'] for r in row.specification_rows if r['key'] == 'inputs'))
        with patch.object(database_server, 'DATABASE_PATH', db.engine.url.database):
            project = database_server.get_project_srs_data(self.project.id)['project']
        self.assertIn(rule, project['requirements'][0]['retained_evidence'])
        content = SRSAgent()._build_document(project, project['requirements'], {})
        self.assertIn(rule, content)

    def test_project_pages_and_legacy_links(self):
        interview = self.interview('Primera entrevista.')
        self.analyze([self.candidate('Primera entrevista.')])
        url = f'/projects/{self.project.id}/requirements'
        for page in (url, f'/projects/{self.project.id}', f'/interviews/{interview.id}'):
            response = self.client.get(page)
            self.assertEqual(response.status_code, 200)
        response = self.client.get(f'/interviews/{interview.id}/requirements')
        self.assertTrue(response.location.endswith(url))
        with patch('app.services.project_analysis.analyze_project') as analyze:
            response = self.client.post(url)
            analyze.assert_called_once_with(self.project.id)
            self.assertEqual(response.status_code, 302)

    def test_full_processing_uses_project_analysis_before_context_and_srs(self):
        from app.orchestrator.orchestrator import Orchestrator
        self.interview('Primera entrevista.')
        orchestrator = Orchestrator.__new__(Orchestrator)
        orchestrator.requirements_agent = self.extractor([self.candidate('Primera entrevista.')])
        orchestrator.enrichment_agent = Mock()
        orchestrator.srs_agent = Mock()
        def enrich(project_id):
            self.assertEqual(Requirement.query.count(), 1)
            return {}
        orchestrator.enrichment_agent.process_project.side_effect = enrich
        orchestrator.srs_agent.process.return_value = {'document_id': 10}
        result = orchestrator.process_project(self.project.id)
        self.assertEqual(result['document_id'], 10)
        self.assertEqual(result['requirements_count'], 1)
        orchestrator.enrichment_agent.process_project.assert_called_once_with(self.project.id)
        orchestrator.srs_agent.process.assert_called_once_with(self.project.id)

    def test_delete_project_removes_analysis_record(self):
        self.interview('Primera entrevista.')
        self.analyze([self.candidate('Primera entrevista.')])
        response = self.client.post(f'/projects/{self.project.id}/delete')
        self.assertEqual(response.status_code, 302)
        self.assertEqual(ProjectAnalysis.query.count(), 0)


if __name__ == '__main__':
    unittest.main()

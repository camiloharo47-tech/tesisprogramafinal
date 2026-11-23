import unittest
from unittest.mock import Mock, patch
import test_clarifications as fixtures
from test_clarifications import all_fields
from app import db
from app.models import Interview, Requirement, RequirementClarification, TranscriptionCorrection
from app.services.transcription_correction import improve_transcription


class CorrectionTests(unittest.TestCase):
    setUp = fixtures.ClarificationTests.setUp
    tearDown = fixtures.ClarificationTests.tearDown

    def test_correction_model_is_configured_independently(self):
        self.app.config['TRANSCRIPTION_CORRECTION_MODEL'] = 'gemma3:12b'
        self.app.config['TRANSCRIPTION_CORRECTION_TIMEOUT'] = 900
        with patch('app.services.transcription_correction.OllamaService') as service:
            service.return_value.generate_json.return_value = {'text': 'La venta queda guardada.'}
            improve_transcription('La venta quedan guardada.')
            service.assert_called_once_with(model_name='gemma3:12b', thinking=None)
            self.assertEqual(service.return_value.generate_json.call_args.kwargs['timeout'], 900)

    def proposal(self, path, text):
        with patch('app.services.transcription_correction.improve_transcription', return_value=text):
            response = self.client.post(path)
        self.assertEqual(response.status_code, 302)
        return response.location

    def test_preview_and_accept_preserve_original_and_requirements(self):
        interview = db.session.get(Interview, self.interview_id)
        original = interview.transcription
        before = db.session.get(Requirement, self.ids[0]).specification
        url = self.proposal(f'/interviews/{interview.id}/improve', 'El sistema deberá registrar las ventas.')
        self.assertEqual(interview.transcription, original)
        self.assertIn('Propuesta de la IA', self.client.get(url).get_data(as_text=True))
        self.client.post(url)
        self.assertEqual(interview.original_transcription, original)
        self.assertEqual(interview.transcription, 'El sistema deberá registrar las ventas.')
        self.assertEqual(db.session.get(Requirement, self.ids[0]).specification, before)
        self.assertTrue(db.session.get(Requirement, self.ids[0]).specification_rows)
        self.assertEqual(self.client.get(f'/interviews/{interview.id}').status_code, 200)

    def test_pending_audio_correction_updates_only_target_and_retry_is_idempotent(self):
        item = RequirementClarification(requirement_id=self.ids[0], interview_id=self.interview_id,
            code='RF-001', audio_path='a.wav', transcription='La venta quedan guardada.', fields='[]', status='pending')
        db.session.add(item); db.session.commit()
        other = db.session.get(Requirement, self.ids[1]).specification
        url = self.proposal(f'/clarifications/{item.id}/improve', 'La venta queda guardada.')
        with patch('app.services.ollama_service.OllamaService.generate_json', return_value=all_fields({'outputs': [1]})):
            self.client.post(url)
        corrected = RequirementClarification.query.order_by(RequirementClarification.id.desc()).first()
        self.assertEqual(corrected.status, 'applied')
        self.assertEqual(corrected.correction_of_id, item.id)
        self.assertEqual(item.status, 'superseded')
        self.assertEqual(item.transcription, 'La venta quedan guardada.')
        self.assertEqual(db.session.get(Requirement, self.ids[1]).specification, other)
        self.assertIn('Corrección de transcripción con IA', db.session.get(Interview, self.interview_id).transcription)
        self.client.post(url)
        self.assertEqual(RequirementClarification.query.count(), 2)
        self.assertEqual(self.client.get(f'/interviews/{self.interview_id}/requirements').status_code, 200)

    def test_stale_proposal_does_not_replace_newer_text(self):
        url = self.proposal(f'/interviews/{self.interview_id}/improve', 'Texto corregido.')
        interview = db.session.get(Interview, self.interview_id)
        interview.transcription = 'Otra entrevista.'; db.session.commit()
        self.client.post(url)
        self.assertEqual(interview.transcription, 'Otra entrevista.')
        self.assertFalse(TranscriptionCorrection.query.one().applied)

    def test_model_failure_leaves_text_untouched(self):
        with patch('app.services.transcription_correction.improve_transcription', side_effect=ValueError('Sin respuesta')):
            self.client.post(f'/interviews/{self.interview_id}/improve')
        self.assertEqual(TranscriptionCorrection.query.count(), 0)
        self.assertEqual(db.session.get(Interview, self.interview_id).transcription, 'El sistema deberá registrar ventas.')

    def test_delete_history_preserves_current_text_audio_and_rf_evidence(self):
        interview = db.session.get(Interview, self.interview_id)
        before_rows = db.session.get(Requirement, self.ids[0]).specification_rows
        url = self.proposal(f'/interviews/{interview.id}/improve', 'El sistema deberá registrar las ventas.')
        self.client.post(url)
        item = RequirementClarification(requirement_id=self.ids[0], interview_id=interview.id,
            code='RF-001', audio_path='original.wav', transcription='Texto anterior.', fields='[]', status='applied')
        db.session.add(item); db.session.flush()
        latest = RequirementClarification(requirement_id=self.ids[0], interview_id=interview.id,
            code='RF-001', audio_path='original.wav', transcription='Texto vigente.', fields='[]', status='applied', correction_of_id=item.id)
        db.session.add(latest); db.session.commit()
        html = self.client.get(f'/interviews/{interview.id}').get_data(as_text=True)
        self.assertLess(html.index('Mejorar este texto'), html.index('Texto vigente.'))
        self.assertGreater(html.index('Ver original e historial'), html.index('Ver requisitos'))
        response = self.client.post(f'/interviews/{interview.id}/transcription-history/delete')
        self.assertEqual(response.status_code, 302)
        self.assertEqual(TranscriptionCorrection.query.count(), 0)
        self.assertEqual(item.transcription, '')
        self.assertEqual(item.audio_path, 'original.wav')
        self.assertEqual(latest.transcription, 'Texto vigente.')
        self.assertEqual(interview.corrected_transcription, 'El sistema deberá registrar las ventas.')
        self.assertNotIn('Texto anterior.', interview.transcription)
        self.assertEqual(db.session.get(Requirement, self.ids[0]).specification_rows, before_rows)
        html = self.client.get(f'/interviews/{interview.id}').get_data(as_text=True)
        self.assertNotIn('Ver original e historial', html)
        self.assertIn('Texto vigente.', html)
        self.assertEqual(len(interview.clarifications), 1)
        self.assertEqual(self.client.get(f'/interviews/{interview.id}/transcription-history/delete').status_code, 405)


class CorrectionServiceTests(unittest.TestCase):
    def corrected(self, original, proposed):
        model = Mock(); model.generate_json.return_value = {'text': proposed}
        return improve_transcription(original, model)

    def test_contextual_word_recovery_in_different_domains(self):
        for original, proposed in [
            ('Registraría una tanceta con nombre camiseta básica, talla M y color azul.',
             'Registraría una camiseta con nombre camiseta básica, talla M y color azul.'),
            ('La reserva de la habitación debe quedar en el otel seleccionado por el cliente.',
             'La reserva de la habitación debe quedar en el hotel seleccionado por el cliente.'),
            ('El paciente recibe un comprobante de su sitta médica con la fecha y el consultorio.',
             'El paciente recibe un comprobante de su cita médica con la fecha y el consultorio.')]:
            self.assertEqual(self.corrected(original, proposed), proposed)

    def test_corrupted_symbol_and_merged_sentence_keep_original(self):
        original = ('Escribimos el código, el nombre, la talla, el color, el precio y la cantidad. '
                    '¿Qué recibimos? Ninguno de esos datos puede quedar vacío.')
        proposed = ('Escribimos el código, el nombre, la talla, el color, el precio y la cantidad. '
                    '©cibamos ninguno de esos datos puede quedar vacío.')
        self.assertEqual(self.corrected(original, proposed), original)

    def test_bad_sentence_does_not_discard_other_spelling_fixes(self):
        self.assertEqual(self.corrected('Recibimos los productos. La venta quedan guardada.',
            '©cibamos los productos. La venta queda guardada.'),
            'Recibimos los productos. La venta queda guardada.')

    def test_rewritten_sentence_is_rejected_inside_similar_paragraph(self):
        original = ('El dueño consulta productos. ' + 'El ayudante registra ventas. ' * 10).strip()
        self.assertEqual(self.corrected(original, original.replace('consulta', 'elimina')), original)

    def test_existing_currency_symbol_is_preserved(self):
        self.assertEqual(self.corrected('El precio quedan en $10.', 'El precio queda en $10.'), 'El precio queda en $10.')

    def test_long_transcript_accepts_distributed_spelling_corrections(self):
        original = ('La persona escribe esto dato y guarda el producto con su código, nombre, talla y color. ' * 22).strip()
        proposed = original.replace('esto dato', 'estos datos')
        model = Mock()
        model.generate_json.side_effect = lambda prompt, schema, **kwargs: {
            'text': prompt.split('<transcripcion>', 1)[1].split('</transcripcion>', 1)[0].replace('esto dato', 'estos datos')}
        self.assertEqual(improve_transcription(original, model), proposed)

    def test_sensitive_edit_does_not_discard_contextual_recovery_elsewhere(self):
        original = ('No debe guardar el registro. Registraría una tanceta con nombre camiseta básica. '
                    'La cantidad es sincúnidad. No deben aparecer cinco productos separados.')
        proposed = ('Debe guardar el registro. Registraría una camiseta con nombre camiseta básica. '
                    'La cantidad es 5 unidades. No deben aparecer cinco productos separados.')
        result = self.corrected(original, proposed)
        self.assertIn('No debe guardar el registro.', result)
        self.assertIn('registraría una camiseta', result.casefold())
        self.assertIn('La cantidad es cinco unidades.', result)

    def test_quantity_without_context_is_not_guessed(self):
        original = 'La cantidad es sincúnidad.'
        self.assertEqual(self.corrected(original, 'La cantidad es 5 unidades.'), original)

    def test_predicate_and_comparison_changes_are_preserved(self):
        original = 'O la cantidad tiene desimmales es negativa. El precio debe ser mayor a cero.'
        result = self.corrected(original, 'O la cantidad tiene decimales negativos. El precio debe ser menor a cero.')
        self.assertIn('es negativa', result)
        self.assertIn('mayor a cero', result)
        self.assertNotIn('decimales negativos', result)

    def test_paragraph_spacing_is_not_a_content_change(self):
        original = ('La persona registra el producto.\n\n' * 25).strip()
        proposed = ' '.join(original.split())
        self.assertEqual(' '.join(self.corrected(original, proposed).split()), proposed)

    def test_long_transcript_rejects_a_summary(self):
        original = ('El dueño registra el producto con su nombre y precio. Después confirma los datos y lo guarda en la lista. ' * 20).strip()
        with self.assertRaises(ValueError):
            self.corrected(original, 'El dueño registra productos.')

    def test_accepts_small_contextual_correction(self):
        self.assertEqual(self.corrected('La venta quedan guardada.', 'La venta queda guardada.'), 'La venta queda guardada.')

    def test_preserves_changed_numbers_and_negations(self):
        for original, proposed in [('Hay 5 productos.', 'Hay 6 productos.'), ('No permite guardar.', 'Permite guardar.')]:
            self.assertEqual(self.corrected(original, proposed), original)

    def test_preserves_negation_but_accepts_other_sentence_correction(self):
        self.assertEqual(self.corrected('El código no puede repetirse. La venta quedan guardada.',
            'El código puede repetirse. La venta queda guardada.'),
            'El código no puede repetirse. La venta queda guardada.')

    def test_moved_negation_is_restored_in_both_sentences(self):
        original = 'El dueño puede registrar productos. El ayudante no puede borrar productos.'
        proposed = 'El dueño no puede registrar productos. El ayudante puede borrar productos.'
        self.assertEqual(self.corrected(original, proposed), original)

    def test_changed_sentence_boundaries_and_negations_keep_original(self):
        original = 'El código no puede repetirse. La venta quedan guardada.'
        self.assertEqual(self.corrected(original, 'El código puede repetirse, la venta queda guardada.'),
                         'El código no puede repetirse. La venta queda guardada.')

    def test_unrelated_output_still_rejected(self):
        with self.assertRaises(ValueError):
            self.corrected('Registrar ventas.', 'Ahora genera informes académicos y consultas nuevas.')

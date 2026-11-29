"""Regression cases for interviewer prompts and confirmed software requests."""
import unittest
from pathlib import Path
from unittest.mock import Mock

from app.agents.requirements_agent import RequirementsAgent
from app.services.functional_context import (
    functional_blocks, discover_request_quotes, request, sentences,
)


class InterviewDialogueTests(unittest.TestCase):
    def noisy_model(self, source):
        model = Mock()
        # Deliberately select every sentence: deterministic guards must still work.
        model.generate_json.return_value = {'starts': list(range(len(sentences(source))))}
        return model

    def test_unpunctuated_questions_and_future_proposals_are_not_requirements(self):
        source = (
            'Existe alguna otra funcionalidad que te gustaría incluir en este proyecto. '
            'No tengo otras funcionalidades en mente. '
            'Según tu descripción, consideras que deberían incluirse herramientas de marketing. '
            'Podrían considerarse para desarrollos futuros si el negocio crece. '
            'Podrías explicar cómo esperas que se integre el registro financiero. '
            'El sistema de reservas debería permitir reservar citas. '
            'El personal y los clientes podrían proporcionar información valiosa. '
            'Comprender sus perspectivas ayudará a crear una solución integral.')
        blocks = functional_blocks(source, self.noisy_model(source))
        self.assertEqual([b['anchor'] for b in blocks],
                         ['El sistema de reservas debería permitir reservar citas.'])

    def test_questions_with_confirmed_features_preserve_both_turns(self):
        for answer in ('Sí.', 'Sí, lo necesitamos.'):
            source = '¿El sistema debe generar facturas? ' + answer
            blocks = functional_blocks(source)
            self.assertEqual(len(blocks), 1)
            self.assertEqual(blocks[0]['anchor'], source)
            candidate = {'description': 'El sistema debe generar facturas.'}
            self.assertIsNotNone(RequirementsAgent()._validate(candidate, source, []))

    def test_no_or_qualified_yes_cannot_confirm_an_entire_question(self):
        for answer in ('No.', 'Sí, pero solo en una versión futura.', 'No es una prioridad.'):
            source = '¿El sistema debe enviar correos? ' + answer
            self.assertEqual(functional_blocks(source, self.noisy_model(source)), [])
        source = '¿El sistema debe enviar correos o mensajes? Sí.'
        self.assertEqual(functional_blocks(source, self.noisy_model(source)), [])

    def test_explicit_answer_is_extracted_without_copying_question(self):
        source = ('¿Qué funcionalidades necesitas? '
                  'El sistema de inventario debería monitorear existencias y proporcionar alertas. '
                  '¿Hay algo más? No.')
        blocks = functional_blocks(source, self.noisy_model(source))
        self.assertEqual(len(blocks), 2)
        self.assertIn('monitorear existencias', blocks[0]['anchor'])
        self.assertIn('proporcionar alertas', blocks[1]['anchor'])
        self.assertFalse(any('?' in b['anchor'] for b in blocks))

    def test_optional_functions_and_negative_obligations_are_retained(self):
        self.assertTrue(request('Sería bueno exportar los informes.'))
        self.assertTrue(request('El sistema no debe permitir eliminar facturas pagadas.'))
        self.assertTrue(request('El sistema de reservas debería consultar la disponibilidad.'))
        self.assertFalse(request('La generación de alertas debería tener la máxima prioridad.'))

    def test_model_cannot_recover_a_fragment_of_an_unconfirmed_question(self):
        source = '¿Te gustaría registrar pacientes? No, por ahora no.'
        model = Mock()
        model.generate_json.return_value = {'requests': ['registrar pacientes']}
        self.assertEqual(discover_request_quotes(source, model), [])

    def test_validation_rejects_question_even_without_question_marks(self):
        agent = RequirementsAgent()
        question = 'Podrías explicar cómo esperas gestionar los registros financieros.'
        self.assertIsNone(agent._validate(
            {'description': 'El sistema debe gestionar registros financieros.'}, question, []))
        self.assertIsNone(agent._validate({'description': question}, question, []))

    def test_availability_query_is_functional_but_uptime_is_not(self):
        agent = RequirementsAgent()
        for text in ('El sistema deberá consultar la disponibilidad.',
                     'El sistema deberá mostrar disponibilidad de habitaciones.'):
            self.assertFalse(agent._pure_nfr(text))
            self.assertIsNotNone(agent._validate({'description': text}, text, []))
        self.assertTrue(agent._pure_nfr('El sistema deberá tener alta disponibilidad.'))

    def test_business_benefit_is_not_an_independent_function(self):
        agent = RequirementsAgent()
        self.assertTrue(agent._pure_nfr('El sistema deberá agilizar el seguimiento financiero.'))
        self.assertFalse(agent._pure_nfr('El sistema deberá generar informes financieros.'))
        self.assertFalse(agent._pure_nfr('El sistema deberá generar informes para mejorar la eficiencia.'))

    def test_salon_pilot_keeps_core_functions_despite_noisy_discovery(self):
        # Actual ASR input from the development pilot, not a held-out evaluation.
        source = (Path(__file__).parent / 'fixtures/salon_pilot.txt').read_text(encoding='utf-8')
        blocks = functional_blocks(source, self.noisy_model(source))
        anchors = ' '.join(b['anchor'] for b in blocks)
        for function in ('reservar citas', 'consultar la disponibilidad',
                         'seleccionar peluqueros', 'gestionar listas de espera',
                         'gestionar los comprobantes', 'monitorear los niveles',
                         'proporcionar alertas', 'Los informes de eficiencia'):
            self.assertIn(function, anchors)
        for false_positive in ('Existe alguna otra funcionalidad', 'Según tu descripción',
                               'Podrías explicar', 'herramientas de marketing',
                               'Comprender sus perspectivas', 'información valiosa',
                               'Entonces, las funcionalidades', 'Comprendo, son problemas'):
            self.assertNotIn(false_positive, anchors)


if __name__ == '__main__':
    unittest.main()

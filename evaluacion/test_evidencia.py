import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from pydantic import BaseModel
from evidencia import Hallazgo, validar
from juez_local import JuezLocal


class Score(BaseModel):
    score: float
    reason: str


def hallazgo(**cambios):
    valores = dict(tipo='cumplimiento', cita_entrevista='',
                   cita_documento='Informes para el contador',
                   cita_documento_contrapuesta='', explicacion='Identifica destinatario.')
    return Hallazgo(**(valores | cambios))


class EvidenciaTests(unittest.TestCase):
    def test_cita_real_con_saltos_de_linea(self):
        validar([hallazgo()], 'Claridad', '', 'Informes para\nel contador')

    def test_rechaza_cita_inventada(self):
        with self.assertRaisesRegex(ValueError, 'Cita no localizada'):
            validar([hallazgo(cita_documento='Enviar por correo')], 'Claridad', '',
                    'Informes para el contador')

    def test_omision_no_es_incoherencia(self):
        with self.assertRaisesRegex(ValueError, 'Categoría'):
            validar([hallazgo(tipo='omision', cita_entrevista='Reservar')],
                    'Coherencia', 'Reservar', 'Informes para el contador')

    def test_omision_necesita_peticion_citada(self):
        with self.assertRaisesRegex(ValueError, 'sin cita de la entrevista'):
            validar([hallazgo(tipo='omision')], 'Completitud', '', 'Informes para el contador')

    def test_contradiccion_necesita_dos_citas(self):
        with self.assertRaisesRegex(ValueError, 'dos afirmaciones'):
            validar([hallazgo(tipo='contradiccion')], 'Coherencia', '', 'Informes para el contador')

    def test_evidencia_incorrecta_conserva_primera_nota_sin_reintento(self):
        bad = hallazgo(cita_documento='Enviar por correo').model_dump()
        good = hallazgo().model_dump()
        def response(h):
            return SimpleNamespace(message=SimpleNamespace(content=json.dumps(
                dict(score=5, reason='Revisión parcial.', hallazgos=[h]))),
                done_reason='stop', eval_count=100)
        client = Mock()
        client.chat.side_effect = [response(bad), response(good)]
        with patch.object(JuezLocal, 'load_model', return_value=client):
            judge = JuezLocal('prueba', 'http://localhost:11434', {})
            judge.contexto_evidencia = ('Claridad', '', 'Informes para el contador')
            result = judge.generate('Evaluar', schema=Score)
        self.assertEqual(result.score, 5)
        self.assertEqual(len(judge.hallazgos), 1)
        self.assertTrue(judge.advertencias)
        self.assertEqual(client.chat.call_count, 1)

    def test_cita_inventada_se_advierte_sin_descartar_puntaje(self):
        client = Mock()
        client.chat.return_value = SimpleNamespace(message=SimpleNamespace(content=json.dumps(
            dict(score=8, reason='Sin evidencia.', hallazgos=[hallazgo(
                cita_documento='Inventado').model_dump()]))), done_reason='stop', eval_count=100)
        with patch.object(JuezLocal, 'load_model', return_value=client):
            judge = JuezLocal('prueba', 'http://localhost:11434', {})
            judge.contexto_evidencia = ('Claridad', '', 'Informes para el contador')
            result = judge.generate('Evaluar', schema=Score)
        self.assertEqual(result.score, 8)
        self.assertTrue(judge.advertencias)
        self.assertEqual(client.chat.call_count, 1)

    def test_nota_cero_real_se_conserva_sin_hallazgos(self):
        client = Mock()
        client.chat.return_value = SimpleNamespace(message=SimpleNamespace(
            content='{"score": 0, "reason": "Sin cumplimiento."}'), done_reason='stop', eval_count=15)
        with patch.object(JuezLocal, 'load_model', return_value=client):
            judge = JuezLocal('prueba', 'http://localhost:11434', {})
            judge.contexto_evidencia = ('Claridad', '', '')
            result = judge.generate('Evaluar', schema=Score)
        self.assertEqual(result.score, 0)
        self.assertTrue(judge.advertencias)

    def test_recuperacion_toma_primera_nota_no_la_mayor(self):
        from recuperar_puntuaciones import recuperar
        original = {'resultados': [dict(origen='sistema', metrica='Claridad', repeticion=1,
            estado='error', error='cita inválida', respuestas_juez=[
                {'contenido': '{"score": 3, "reason": "Parcial."}'},
                {'contenido': '{"score": 9, "reason": "Bien."}'}])]}
        report = recuperar(original, '', {'sistema': ''})
        self.assertEqual(report['resultados'][0]['puntaje'], .3)
        self.assertEqual(original['resultados'][0]['estado'], 'error')


if __name__ == '__main__':
    unittest.main()

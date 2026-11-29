import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from pydantic import BaseModel, ValidationError
from juez_local import JuezLocal
from valoracion_directa import esquema, preparar_prompt


class Score(BaseModel):
    score: float
    reason: str


class DirectaTests(unittest.TestCase):
    def test_prefijo_comun_preserva_textos_completos(self):
        e, d = {'E0001': 'Petición completa'}, {'D0001': 'Anexo con confirmaciones'}
        a, b = [preparar_prompt(m, e, d) for m in ('Claridad', 'Coherencia')]
        self.assertEqual(a.split('\nMÉTRICA:')[0], b.split('\nMÉTRICA:')[0])
        self.assertIn('Anexo con confirmaciones', a)
        self.assertIn('Petición completa', a)

    def test_esquema_restringe_ids_a_textos_reales(self):
        schema = esquema('Claridad', {'E0001': 'Fuente'}, {'D0001': 'RF'})
        with self.assertRaises(ValidationError):
            schema.model_validate(dict(score=5, hallazgos=[dict(tipo='cumplimiento',
                ids_entrevista=[], ids_documento=['D9999'], explicacion='Texto')]))

    def ejecutar(self, respuestas):
        client = Mock()
        client.chat.side_effect = [SimpleNamespace(message=SimpleNamespace(content=json.dumps(data)),
            done_reason='stop', eval_count=40) for data in respuestas]
        with patch.object(JuezLocal, 'load_model', return_value=client):
            juez = JuezLocal('gemma3:12b', 'http://localhost:11434', {})
            juez.valoracion_directa = True
            juez.contexto_evidencia = ('Claridad', 'Reservar citas', 'RF: Reservar citas')
            nota = juez.generate('DeepEval', schema=Score)
        return nota, juez, client

    def test_una_llamada_y_citas_resueltas(self):
        nota, juez, client = self.ejecutar([dict(score=7, hallazgos=[dict(tipo='cumplimiento',
            ids_entrevista=['E0001'], ids_documento=['D0001'], explicacion='Acción comprensible.')])])
        self.assertEqual(nota.score, 7)
        self.assertEqual(client.chat.call_count, 1)
        self.assertNotIn('think', client.chat.call_args.kwargs)
        self.assertEqual(juez.hallazgos[0]['fragmentos_documento']['D0001'], 'RF: Reservar citas')

    def test_evidencia_incorrecta_no_pierde_nota_ni_reintenta(self):
        nota, juez, client = self.ejecutar([dict(score=4, hallazgos=[dict(tipo='omision',
            ids_entrevista=[], ids_documento=['D9999'], explicacion='No localizado')])])
        self.assertEqual(nota.score, 4)
        self.assertTrue(juez.advertencias)
        self.assertEqual(client.chat.call_count, 1)

    def test_reintento_solo_por_nota_no_interpretable(self):
        nota, juez, client = self.ejecutar([dict(score=99), dict(score=0, hallazgos=[])])
        self.assertEqual(nota.score, 0)
        self.assertEqual(client.chat.call_count, 2)


if __name__ == '__main__':
    unittest.main()

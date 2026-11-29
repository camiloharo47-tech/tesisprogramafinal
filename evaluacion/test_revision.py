import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from pydantic import BaseModel, ValidationError
from juez_local import JuezLocal
from revision import indexar, esquema_revision, pasajes_relacionados


class Score(BaseModel):
    score: float
    reason: str


def respuesta(data):
    return SimpleNamespace(message=SimpleNamespace(content=json.dumps(data)), done_reason='stop', eval_count=20)


class RevisionTests(unittest.TestCase):
    def test_busqueda_recupera_adicional_y_variacion_de_palabra(self):
        indice = indexar('RF-1: Registrar productos.\nAdicional: Enviar confirmaciones y reprogramar citas.', 'D')
        self.assertIn('D0002', pasajes_relacionados(indice, 'Falta confirmación y reprogramar citas.'))

    def test_indexar_conserva_anexos(self):
        self.assertEqual(list(indexar('RF-1\n\nAnexo: reprogramar', 'D').values()), ['RF-1', 'Anexo: reprogramar'])

    def test_coherencia_no_admite_categoria_omision(self):
        with self.assertRaises(ValidationError):
            esquema_revision('Coherencia').model_validate(dict(score=5, hallazgos=[dict(
                tipo='omision', ids_entrevista=['E0001'], ids_documento=[], explicacion='Falta dato')]))

    def ejecutar(self, revisada):
        client = Mock()
        client.chat.side_effect = [respuesta(dict(score=8, reason='Primera nota.')), respuesta(revisada)]
        with patch.object(JuezLocal, 'load_model', return_value=client):
            judge = JuezLocal('prueba', 'http://localhost:11434', {})
            judge.revision_activada = True
            judge.contexto_evidencia = ('Coherencia', 'Rechazar sin fecha.', 'Aceptar sin fecha.')
            result = judge.generate('Evaluar', schema=Score)
        return result, judge

    def test_revision_puede_bajar_nota_y_conserva_original(self):
        result, judge = self.ejecutar(dict(score=2, hallazgos=[dict(tipo='contradiccion',
            ids_entrevista=['E0001'], ids_documento=['D0001'], explicacion='Acepta lo que debe rechazar.')]))
        self.assertEqual(result.score, 2)
        self.assertEqual(judge.revision['puntaje_inicial'], .8)
        self.assertEqual(judge.revision['hallazgos'][0]['fragmentos_documento']['D0001'], 'Aceptar sin fecha.')

    def test_revision_invalida_no_borra_nota(self):
        result, judge = self.ejecutar(dict(score=2, hallazgos=[dict(tipo='contradiccion',
            ids_entrevista=['E9999'], ids_documento=['D0001'], explicacion='Inventado')]))
        self.assertEqual(result.score, 8)
        self.assertEqual(judge.revision['estado'], 'fallo_conserva_inicial')


if __name__ == '__main__':
    unittest.main()

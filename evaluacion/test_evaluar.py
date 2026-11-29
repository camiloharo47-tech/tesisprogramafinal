import unittest
from evaluar import resumen, seccion_rf, local_url, presupuesto_contexto


class EvaluadorTests(unittest.TestCase):
    def test_presupuesto_no_confunde_bytes_con_tokens(self):
        result = presupuesto_contexto('a' * 12000, {'manual': 'b' * 9000, 'sistema': 'c' * 23000})
        self.assertEqual(result['total_estimado'], 27500)
        self.assertLess(result['total_estimado'], 32768)
        self.assertGreater(presupuesto_contexto('a' * 60000, {'sistema': 'b' * 23000})['total_estimado'], 32768)

    def test_alcance_srs(self):
        texto = 'Introducción\n## 3.2 Requisitos funcionales\nRF-001: Reservar citas.\n## 3.3 Rendimiento\nOrientación'
        self.assertEqual(seccion_rf(texto)[0], 'RF-001: Reservar citas.')

    def test_manual_sin_encabezado_se_conserva(self):
        self.assertEqual(seccion_rf('RF-001: Reservar citas.')[0], 'RF-001: Reservar citas.')

    def test_error_no_es_cero_ni_par_completo(self):
        data = [dict(metrica='Claridad', origen='manual', repeticion=1, estado='ok', puntaje=0.8),
                dict(metrica='Claridad', origen='sistema', repeticion=1, estado='error', puntaje=None)]
        result = resumen(data)['Claridad']
        self.assertIsNone(result['sistema']['media'])
        self.assertIsNone(result['diferencia_media_pareada'])
        self.assertEqual(result['n_pares_validos'], 0)

    def test_diferencia_pareada(self):
        data = [dict(metrica='Claridad', origen='manual', repeticion=1, estado='ok', puntaje=0.8),
                dict(metrica='Claridad', origen='sistema', repeticion=1, estado='ok', puntaje=0.6)]
        self.assertAlmostEqual(resumen(data)['Claridad']['diferencia_media_pareada'], -0.2)

    def test_solo_local(self):
        self.assertEqual(local_url('http://localhost:11434/'), 'http://localhost:11434')
        with self.assertRaises(ValueError):
            local_url('https://example.org')


if __name__ == '__main__':
    unittest.main()

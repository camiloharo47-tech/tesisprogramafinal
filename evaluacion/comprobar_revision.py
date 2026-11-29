"""Comprobación acotada del revisor; no sustituye la evaluación de entrevistas."""
import os
os.environ['DEEPEVAL_TELEMETRY_OPT_OUT'] = 'YES'
os.environ['OTEL_SDK_DISABLED'] = 'true'
import json
from pathlib import Path
from types import SimpleNamespace
from juez_local import JuezLocal
from revision import revisar, VERSION


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--modelo', default='qwen3:8b')
    parser.add_argument('--solo-real', action='store_true')
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    carpeta = root / 'resultados' / 'SALON-03_20261128T061535894016Z'
    report = json.loads((carpeta / 'resultados.json').read_text(encoding='utf-8'))
    anterior = next(r for r in report['resultados'] if r['origen'] == 'manual' and r['metrica'] == 'Completitud')
    source = 'Participante: Registrar citas con fecha. Si falta la fecha, rechazar el registro.'
    casos = [
        ('coherente_con_pendiente', 'Coherencia', source,
         'RF-01: Registrar citas con fecha y rechazar solicitudes sin fecha. Prioridad: pendiente.',
         'Es incoherente porque la prioridad está pendiente.'),
        ('contradiccion_real', 'Coherencia', source,
         'RF-01: Registrar todas las citas, incluso cuando no tengan fecha.',
         'El documento es completamente coherente.'),
        ('salon03_omision_a_comprobar', 'Completitud',
         (carpeta / 'entrevista_evaluado.txt').read_text(encoding='utf-8'),
         (carpeta / 'manual_evaluado.txt').read_text(encoding='utf-8'), anterior['justificacion']),
    ]
    juez = JuezLocal(args.modelo, 'http://localhost:11434',
                      {'temperature': 0, 'num_ctx': 32768, 'num_predict': 4096, 'seed': 42})
    if args.solo_real:
        casos = casos[-1:]
    salida = {'revision': VERSION, 'modelo': args.modelo, 'tipo': 'Comprobación, no nueva evaluación de los casos', 'casos': []}
    destino = root / ('comprobacion_revision_' + args.modelo.replace(':', '_') + '.json')
    for nombre, metrica, entrada, documento, motivo in casos:
        print('Comprobando:', nombre, flush=True)
        juez.intentos = []
        score, reason, hallazgos = revisar(juez, metrica, entrada, documento, SimpleNamespace(reason=motivo))
        salida['casos'].append(dict(caso=nombre, metrica=metrica, entrada=entrada,
            documento=documento, razon_inicial=motivo, puntaje=score / 10,
            razon_revisada=reason, hallazgos=hallazgos, respuestas=juez.intentos))
        destino.write_text(json.dumps(salida, ensure_ascii=False, indent=2), encoding='utf-8')
        print(score / 10, reason, flush=True)


if __name__ == '__main__':
    main()

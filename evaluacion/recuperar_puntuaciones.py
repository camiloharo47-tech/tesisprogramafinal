"""Recupera notas numéricas registradas sin repetir inferencias ni alterar el original."""
import argparse
from copy import deepcopy
import json
import math
from pathlib import Path

from evidencia import auditar
from evaluar import escribir, resumen


def recuperar(original, entrevista, documentos):
    report = deepcopy(original)
    report['tratamiento_posterior'] = (
        'Recuperación exploratoria de la primera nota numérica válida de cada respuesta '
        'registrada. No es una nueva ejecución ni corresponde a RF-1.3. '
        'Las advertencias de evidencia no excluyen la puntuación.')
    for row in report['resultados']:
        row['estado_original'] = row['estado']
        row['error_original'] = row.get('error', '')
        if row['estado'] == 'ok':
            continue
        for index, attempt in enumerate(row.get('respuestas_juez', []), 1):
            try:
                data = json.loads(attempt['contenido'])
                score = data['score']
                if (isinstance(score, bool) or not isinstance(score, (int, float))
                        or not math.isfinite(score) or not 0 <= score <= 10
                        or not isinstance(data.get('reason'), str) or not data['reason'].strip()):
                    continue
            except (ValueError, KeyError, TypeError):
                continue
            hallazgos, avisos = auditar(data, row['metrica'], entrevista, documentos[row['origen']])
            row.update(puntaje=score / 10, estado='ok', error='', justificacion=data['reason'],
                       hallazgos=hallazgos, advertencias=avisos, intento_recuperado=index,
                       revision_evidencia='requiere_revision',
                       procedencia_puntaje='Respuesta original recuperada; no recalculada por el juez')
            break
    report['resumen'] = resumen(report['resultados'])
    report['estado'] = ('completado' if all(r['estado'] == 'ok' for r in report['resultados']) else 'incompleto')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('carpeta', type=Path)
    args = parser.parse_args()
    original = args.carpeta / 'resultados.json'
    report = recuperar(json.loads(original.read_text(encoding='utf-8')),
                       (args.carpeta / 'entrevista_evaluado.txt').read_text(encoding='utf-8'),
                       {k: (args.carpeta / f'{k}_evaluado.txt').read_text(encoding='utf-8')
                        for k in ('manual', 'sistema')})
    report['archivo_original'] = str(original.resolve())
    output = args.carpeta / 'recuperacion_exploratoria'
    escribir(report, output)
    print(output / 'resultados.json')
    for row in report['resultados']:
        print(row['origen'], row['metrica'], row['puntaje'], row['estado'])


if __name__ == '__main__':
    main()

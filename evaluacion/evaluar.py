"""Compara RF manuales y generados mediante DeepEval y un juez local de Ollama."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import random
import re
import statistics
import sys
import time
from urllib.parse import urlparse
from urllib.request import urlopen
from zipfile import ZipFile
import xml.etree.ElementTree as ET

from rubrica import ANCLAJES, CRITERIOS, VERSION, pasos

ROOT = Path(__file__).resolve().parent


def sha(data):
    return hashlib.sha256(data).hexdigest()


def presupuesto_contexto(source, documents):
    """Estimación para prosa ES/EN, no conteo exacto del tokenizador de Qwen.

    Reserva 10000 tokens para instrucciones, esquema, respuesta y reintento.
    Un byte por token rechazaba entrevistas que sí cabían en el contexto.
    """
    largest = max(len(source.encode('utf-8')) + len(t.encode('utf-8'))
                  for t in documents.values())
    return {'metodo': 'Estimación: bytes UTF-8 / 2 + reserva; no tokenización exacta',
            'bytes_entrada_maximos': largest, 'tokens_texto_estimados': math.ceil(largest / 2),
            'reserva_tokens': 10000, 'total_estimado': math.ceil(largest / 2) + 10000}


def leer_documento(path):
    if path.suffix.lower() in ('.txt', '.md'):
        text = path.read_text(encoding='utf-8-sig').strip()
    elif path.suffix.lower() == '.docx':
        ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
        with ZipFile(path) as archive:
            body = ET.fromstring(archive.read('word/document.xml')).find('w:body', ns)
        def texto(element):
            return ''.join(t.text or '' for t in element.findall('.//w:t', ns))
        parts = []
        for block in body:
            if block.tag.endswith('}p'):
                parts.append(texto(block))
            elif block.tag.endswith('}tbl'):
                for row in block.findall('w:tr', ns):
                    parts.append(' | '.join(' '.join(texto(p) for p in cell.findall('w:p', ns))
                                            for cell in row.findall('w:tc', ns)))
        text = '\n'.join(parts).strip()
    else:
        raise ValueError(f'Formato no admitido: {path.name}. Usa TXT, MD o DOCX.')
    if not text:
        raise ValueError(f'El archivo está vacío: {path.name}')
    return text


def seccion_rf(text):
    """Recorta únicamente el encabezado inequívoco del SRS exportado por el prototipo."""
    starts = list(re.finditer(r'(?im)^\s*(?:#{1,6}\s*)?3\.2\s+Requisitos funcionales\s*$', text))
    if len(starts) == 1:
        start = starts[0].end()
        end = re.search(r'(?m)^\s*(?:#{1,6}\s*)?3\.3\s+[^\n]+', text[start:])
        if end:
            result = text[start:start + end.start()].strip()
            if not result:
                raise ValueError('La sección 3.2 de requisitos está vacía.')
            return result, 'Sección 3.2; excluye 3.3 y apartados posteriores'
    return text, 'Texto completo; preparar solo RF si contiene otras secciones'


def local_url(value):
    url = urlparse(value)
    if url.scheme != 'http' or url.hostname not in ('localhost', '127.0.0.1', '::1'):
        raise ValueError('Este evaluador está configurado para Ollama en el equipo local.')
    return value.rstrip('/')


def model_info(base_url, model):
    with urlopen(base_url + '/api/tags', timeout=10) as response:
        models = json.load(response)['models']
    found = next((m for m in models if m['name'] == model), None)
    if not found:
        raise ValueError(f'Modelo no instalado: {model}. Comprueba ollama list.')
    with urlopen(base_url + '/api/version', timeout=10) as response:
        server_version = json.load(response).get('version')
    return {'name': model, 'digest': found.get('digest'), 'details': found.get('details'),
            'ollama_version': server_version}


def resumen(results):
    """Resume repeticiones pareadas; errores son ausencias, nunca ceros."""
    summary = {}
    for metric in dict.fromkeys(r['metrica'] for r in results):
        rows = [r for r in results if r['metrica'] == metric]
        groups = {}
        for origin in ('manual', 'sistema'):
            scores = [r['puntaje'] for r in rows if r['origen'] == origin and r['estado'] == 'ok']
            groups[origin] = {'n_validas': len(scores),
                'media': statistics.mean(scores) if scores else None,
                'de_muestral': statistics.stdev(scores) if len(scores) > 1 else None}
        pairs = []
        for repetition in sorted({r['repeticion'] for r in rows}):
            pair = {r['origen']: r['puntaje'] for r in rows
                    if r['repeticion'] == repetition and r['estado'] == 'ok'}
            if len(pair) == 2:
                pairs.append(pair['sistema'] - pair['manual'])
        groups['n_pares_validos'] = len(pairs)
        groups['diferencia_media_pareada'] = statistics.mean(pairs) if pairs else None
        summary[metric] = groups
    return summary


def escribir(report, folder):
    folder.mkdir(parents=True, exist_ok=True)
    temporary = folder / 'resultados.tmp'
    temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    temporary.replace(folder / 'resultados.json')
    with (folder / 'puntuaciones.csv').open('w', newline='', encoding='utf-8-sig') as stream:
        fields = ['caso', 'fase', 'repeticion', 'origen', 'metrica', 'puntaje', 'puntaje_inicial', 'estado_revision', 'estado', 'segundos', 'justificacion', 'advertencias', 'error']
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction='ignore')
        writer.writeheader()
        for row in report['resultados']:
            writer.writerow({'caso': report['caso'], 'fase': report['fase'], **row})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('entrevista', type=Path, help='Texto fuente en español revisado, no la transcripción errónea de Whisper')
    parser.add_argument('manual', type=Path, help='RF elaborados/revisados por una persona para esta entrevista')
    parser.add_argument('sistema', type=Path, help='RF o SRS exportados por el prototipo para la misma entrevista')
    parser.add_argument('--caso', required=True)
    parser.add_argument('--fase', choices=['piloto', 'evaluacion'], default='piloto')
    parser.add_argument('--modelo', default='gemma3:12b')
    parser.add_argument('--url', default='http://localhost:11434')
    parser.add_argument('--repeticiones', type=int, default=1)
    parser.add_argument('--metricas', nargs='+', choices=list(CRITERIOS), default=list(CRITERIOS))
    parser.add_argument('--contexto', type=int, default=32768)
    parser.add_argument('--salida', type=Path, default=ROOT / 'resultados')
    parser.add_argument('--validar', action='store_true', help='Revisa archivos sin llamar al modelo ni importar DeepEval')
    args = parser.parse_args(argv)
    if not 1 <= args.repeticiones <= 10:
        parser.error('Usa de 1 a 10 repeticiones.')
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.caso):
        parser.error('El código de caso solo admite letras, números, guiones y guiones bajos.')
    args.metricas = list(dict.fromkeys(args.metricas))
    try:
        base_url = local_url(args.url)
        source = leer_documento(args.entrevista)
        documents, files = {}, {}
        for name, path in [('entrevista', args.entrevista), ('manual', args.manual), ('sistema', args.sistema)]:
            text = leer_documento(path)
            scope = 'Entrevista íntegra'
            if name != 'entrevista':
                text, scope = seccion_rf(text)
                documents[name] = text
            files[name] = {'ruta': str(path.resolve()), 'sha256_archivo': sha(path.read_bytes()),
                           'sha256_texto_evaluado': sha(text.encode()), 'caracteres': len(text), 'alcance': scope}
        print(json.dumps(files, ensure_ascii=False, indent=2))
        if files['manual']['sha256_texto_evaluado'] == files['sistema']['sha256_texto_evaluado']:
            raise ValueError('Los dos documentos tienen el mismo texto. Revisa los archivos del par.')
        budget = presupuesto_contexto(source, documents)
        print(f"Presupuesto estimado de contexto: {budget['total_estimado']} / {args.contexto} tokens (incluye reserva).")
        if budget['total_estimado'] > args.contexto:
            raise ValueError('Entrada extensa para el presupuesto estimado de contexto. '
                             'Aumenta --contexto si el modelo/equipo lo admite o prepara solo la sección funcional. '
                             'No se ha truncado la entrevista.')
        if args.validar:
            print('Archivos válidos. No se ejecutó el juez. Revisa traducción, autoría manual y alcance antes de puntuar.')
            return 0
        info = model_info(base_url, args.modelo)
    except (ValueError, OSError, KeyError) as error:
        parser.error(str(error))

    # Keep evaluation local; do not use a global DeepEval model configuration.
    os.environ['DEEPEVAL_TELEMETRY_OPT_OUT'] = 'YES'
    os.environ['CONFIDENT_TRACE_ENABLED'] = 'false'
    os.environ['OTEL_SDK_DISABLED'] = 'true'
    os.environ.setdefault('DEEPEVAL_PER_ATTEMPT_TIMEOUT_SECONDS_OVERRIDE', '1800')
    os.environ.setdefault('DEEPEVAL_PER_TASK_TIMEOUT_SECONDS_OVERRIDE', '3600')
    from importlib.metadata import version
    from deepeval.metrics import GEval
    from deepeval.metrics.g_eval import Rubric
    from juez_local import JuezLocal
    from evidencia import VERSION as EVIDENCIA_VERSION, INSTRUCCION, CATEGORIAS
    from valoracion_directa import VERSION as DIRECTA_VERSION, INSTRUCCION as DIRECTA_INSTRUCCION
    from deepeval.test_case import LLMTestCase, SingleTurnParams

    instant = datetime.now(timezone.utc)
    folder = args.salida / f'{args.caso}_{instant.strftime("%Y%m%dT%H%M%S%fZ")}'
    settings = {'temperature': 0, 'num_ctx': args.contexto, 'num_predict': 1536,
                'keep_alive': '30m', 'think': False if args.modelo.startswith('qwen') else 'no_aplica',
                'reintentos_json_o_puntaje': 1, 'evidencia_no_bloqueante': True,
                'valoracion_directa': {'version': DIRECTA_VERSION, 'instruccion': DIRECTA_INSTRUCCION},
                'semilla_por_repeticion': '41 + repetición'}
    report = {'caso': args.caso, 'fase': args.fase, 'fecha_utc': instant.isoformat(),
        'estado': 'en_proceso', 'proveedor': 'Ollama local', 'modelo': info,
        'deepeval': version('deepeval'), 'python': sys.version, 'archivos': files,
        'rubrica_version': VERSION, 'criterios': CRITERIOS,
        'pasos': {k: pasos(k) for k in args.metricas}, 'anclajes': ANCLAJES,
        'control_evidencia': {'version': DIRECTA_VERSION, 'instruccion': DIRECTA_INSTRUCCION,
                             'categorias': {k: sorted(v) for k, v in CATEGORIAS.items()}},
        'configuracion': settings, 'repeticiones_solicitadas': args.repeticiones,
        'presupuesto_contexto': budget,
        'escala': '0 a 1, valoración del juez; no porcentaje de requisitos cumplidos',
        'resultados': []}
    protocol = {'rubrica_version': VERSION, 'pasos': report['pasos'], 'anclajes': ANCLAJES,
                'modelo_digest': info['digest'], 'deepeval': report['deepeval'],
                'configuracion': settings, 'repeticiones': args.repeticiones,
                'control_evidencia': report['control_evidencia']}
    report['protocolo_sha256'] = sha(json.dumps(protocol, sort_keys=True, ensure_ascii=False).encode())
    report['revision_humana'] = 'pendiente'
    report['alcance_resultados'] = 'Evaluación automatizada auxiliar; juez con limitaciones detectadas en el piloto.'
    folder.mkdir(parents=True)
    for name, text in {'entrevista': source, **documents}.items():
        (folder / f'{name}_evaluado.txt').write_text(text, encoding='utf-8')
    escribir(report, folder)
    try:
        for repetition in range(1, args.repeticiones + 1):
            order = ['manual', 'sistema']
            random.Random(41 + repetition).shuffle(order)
            judge = JuezLocal(model=args.modelo, base_url=base_url,
                options={'temperature': 0, 'num_ctx': args.contexto, 'num_predict': 1536, 'seed': 41 + repetition})
            judge.valoracion_directa = True
            for origin in order:
                case = LLMTestCase(input=source, actual_output=documents[origin])
                for name in args.metricas:
                    print(f'{args.caso} | repetición {repetition} | {origin} | {name}', flush=True)
                    start = time.perf_counter()
                    judge.intentos = []
                    judge.hallazgos = []
                    judge.advertencias = []
                    judge.revision = {}
                    judge.contexto_evidencia = (name, source, documents[origin])
                    result = {'repeticion': repetition, 'origen': origin, 'metrica': name,
                              'puntaje': None, 'estado': 'error', 'justificacion': '', 'error': ''}
                    try:
                        metric = GEval(name=name, model=judge, async_mode=False, threshold=None,
                            evaluation_params=[SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT],
                            evaluation_steps=pasos(name), rubric=[Rubric(**a) for a in ANCLAJES])
                        metric.measure(case)
                        if not isinstance(metric.score, (int, float)) or not math.isfinite(metric.score) or not 0 <= metric.score <= 1:
                            raise ValueError('El juez no devolvió un puntaje válido entre 0 y 1.')
                        result.update(puntaje=metric.score, estado='ok', justificacion=metric.reason)
                    except Exception as error:
                        result['error'] = f'{type(error).__name__}: {error}'
                    result['segundos'] = round(time.perf_counter() - start, 3)
                    result['respuestas_juez'] = judge.intentos
                    result['hallazgos_iniciales'] = judge.hallazgos
                    result['hallazgos'] = judge.revision.get('hallazgos', judge.hallazgos)
                    result['revision'] = judge.revision
                    result['puntaje_inicial'] = judge.revision.get('puntaje_inicial', result['puntaje'])
                    result['estado_revision'] = 'no_aplica_valoracion_directa'
                    result['advertencias'] = judge.advertencias
                    result['revision_evidencia'] = ('requiere_revision' if judge.advertencias
                                                   else 'sin_alertas_automaticas')
                    report['resultados'].append(result)
                    report['resumen'] = resumen(report['resultados'])
                    escribir(report, folder)
                    if result['estado'] == 'error':
                        print('Métrica sin puntuación; se conserva el error y continúa la siguiente.', flush=True)
                    else:
                        print(f"Puntuación: {result['puntaje']:.2f}; advertencias: {len(judge.advertencias)}", flush=True)
        report['estado'] = ('completado' if all(r['estado'] == 'ok' for r in report['resultados'])
                            else 'incompleto')
    except KeyboardInterrupt:
        report['estado'] = 'interrumpido'
    except Exception as error:
        report['estado'] = 'incompleto'
        report['error'] = str(error)
    finally:
        escribir(report, folder)
        print(f'Resultados: {folder / "resultados.json"}', flush=True)
    return 0 if report['estado'] == 'completado' else 1


if __name__ == '__main__':
    raise SystemExit(main())

"""Prepara transcripciones y referencias trazables sin modificar las fuentes."""
from pathlib import Path
import csv
import hashlib
import json
import sys
from collections import Counter

ROOT = Path(__file__).resolve().parent
WORK = ROOT / '.preparacion_entrevistas'
OUT = ROOT / 'entrevistas_limpias'
SCENARIOS = {0: ('salon', 'SALON'), 1: ('esqui', 'ESQUI')}
TRANSLATIONS = {
    'salon': [
        'El sistema deberá permitir a los clientes reservar citas.',
        'El sistema deberá disponer de una agenda digital para registrar las citas y la demanda de los clientes.',
        'El sistema deberá permitir enviar por correo electrónico los registros preparados al contador.',
        'El sistema de reservas deberá recopilar datos para el análisis del negocio y presentarlos en informes.',
        'El sistema deberá controlar las existencias de suministros y notificar cuando se estén agotando.',
        'El sistema deberá gestionar los horarios y turnos del personal mediante una función integrada en la agenda digital.',
        'El sistema contable deberá registrar recibos, gastos, salarios, GST y otros movimientos contables.',
        'El sistema deberá automatizar la contabilidad utilizando FAST ACCOUNTS.',
    ],
    'esqui': [
        'El sistema deberá ofrecer funciones de reserva en línea.',
        'El sitio web deberá conectarse con redes sociales como Twitter, Facebook e Instagram para publicidad.',
        'El sitio web deberá conectarse a una base de datos centralizada que registre reservas, alquileres e inventario de cada centro.',
        'El sistema deberá gestionar el inventario de equipos de esquí, ropa y otros artículos de alquiler en los tres centros.',
        'El sitio web deberá mostrar los pronósticos meteorológicos y de nieve de los centros.',
        'El sitio web deberá permitir reservar clases y alquilar ropa y equipos de esquí.',
        'El sistema deberá procesar en línea los pagos de todas las reservas y alquileres.',
        'El sistema centralizado deberá generar informes de reservas, pagos, inventario y otros aspectos del negocio.',
    ],
}


def write_text(path, text):
    path.write_text(text.rstrip() + '\n', encoding='utf-8')


def validate_reviews(entries, cases):
    indexed = {x['case_id']: x for x in cases}
    assert len(indexed) == len(cases) == len(entries), 'Casos duplicados o faltantes'
    assert set(indexed) == {x['case_id'] for x in entries}, 'Identificadores de casos incorrectos'
    evidence_count = 0
    for entry in entries:
        case = indexed[entry['case_id']]
        source = json.loads((ROOT / entry['source_json']).read_text(encoding='utf-8'))
        messages = {m['position']: m for m in source['messages']}
        assert [r['id'] for r in case['catalog']] == [f'R{i}' for i in range(1, 9)], entry['case_id']
        for req in case['catalog'] + case['additional']:
            if 'status' in req:
                assert req['status'] in ('respaldado', 'parcial', 'no_identificado')
                if req['status'] == 'no_identificado':
                    assert not req['requirement_es'] and not req['evidence'], (entry['case_id'], req['id'])
                    continue
            assert req['requirement_es'].strip() and req['evidence'], (entry['case_id'], req)
            assert any(messages[e['position']]['message_type'] == 2 for e in req['evidence']), (entry['case_id'], 'Falta evidencia del participante', req)
            for ev in req['evidence']:
                message = messages[ev['position']]
                assert message['message_type'] in (1, 2)
                assert ev['quote'] and ev['quote'] in message['message_text'], (entry['case_id'], ev)
                evidence_count += 1
        path = OUT / entry['interview_file']
        expected = '\n\n'.join(
            f"[M{m['position']:03d}] {'Entrevistador' if m['message_type'] == 1 else 'Participante'}\n" + m['message_text'].strip()
            for m in sorted(source['messages'], key=lambda m: m['position']) if m['message_type'] in (1, 2)
        ) + '\n'
        assert path.read_text(encoding='utf-8') == expected, 'Transcripción alterada'
        entry['interview_sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
    return indexed, evidence_count


def render_evidence(req, messages):
    lines = []
    for ev in req['evidence']:
        role = 'Participante' if messages[ev['position']]['message_type'] == 2 else 'Entrevistador'
        lines.append(f"    Evidencia M{ev['position']:03d} ({role}):")
        lines.extend('      ' + line for line in ev['quote'].splitlines())
    if req.get('note'):
        lines.append('    Alcance / observación: ' + req['note'])
    return lines


def build():
    entries = json.loads((WORK / 'inventory.json').read_text(encoding='utf-8'))
    cases = []
    for number in range(1, 4):
        cases.extend(json.loads((WORK / f'review_{number}.json').read_text(encoding='utf-8'))['cases'])
    indexed, evidence_count = validate_reviews(entries, cases)
    with (ROOT / 'requirements.csv').open(encoding='utf-8-sig', newline='') as stream:
        catalog = list(csv.DictReader(stream))
    for scenario, (folder, prefix) in SCENARIOS.items():
        label = 'SALÓN DE BELLEZA' if scenario == 0 else 'CENTROS DE ESQUÍ'
        column = 'Salon' if scenario == 0 else 'Ski'
        selected = [entry for entry in entries if entry['scenario'] == scenario]
        lines = [
            f'REQUISITOS FUNCIONALES — {label}',
            '=' * 72, '',
            'Este archivo es material de comparación. La entrada de tu sistema es',
            'cada archivo TXT de la subcarpeta entrevistas.', '',
            'A. CATÁLOGO ORIGINAL DEL ESCENARIO',
            'Fuente: requirements.csv, en la carpeta original, columna ' + column + '.',
            'Los textos en inglés se copian del catálogo. Las versiones españolas',
            'son traducciones de apoyo preparadas para esta entrega.',
            'Cada identificador incluye el escenario: Salon-R1 y Ski-R1 son distintos.', '',
        ]
        for i, row in enumerate(catalog[:8]):
            lines += [f"{column}-{row['ID']} — {TRANSLATIONS[folder][i]}",
                      f"  Original: {row[column]}",
                      f"  Localización: requirements.csv, fila de datos {i + 1}, columna {column}.", '']
        if scenario == 1:
            lines += ['Ski-R9 (PR), R10 (NFR), R11 y R12 (BR) quedan fuera del catálogo',
                      'funcional de esta entrega según sus etiquetas originales.', '']
        lines += [
            'B. REFERENCIA DERIVADA PARA CADA ENTREVISTA',
            'La clasificación y redacción siguientes se prepararon mediante revisión',
            'asistida por IA de las conversaciones originales. Son una propuesta de',
            'referencia para tu evaluación, pendiente de validación humana en la tesis.',
            'Estas clasificaciones no son las etiquetas originales de RQ2_data.csv.', '',
            'RESPALDADO: la conversación respalda el alcance funcional del catálogo.',
            'PARCIAL: respalda una parte; el requisito redactado se limita a esa parte.',
            'NO IDENTIFICADO: no se identificó respaldo suficiente en la conversación.',
            'Un NO IDENTIFICADO no debe exigirse como resultado de extracción.',
            'Los adicionales tienen evidencia en el diálogo y no son entradas nuevas',
            'del catálogo original. Comprueba su alcance antes de puntuar resultados.',
            'Las marcas M corresponden al campo position original (M009 = position 9).', '',
        ]
        for entry in selected:
            case = indexed[entry['case_id']]
            source = json.loads((ROOT / entry['source_json']).read_text(encoding='utf-8'))
            messages = {m['position']: m for m in source['messages']}
            lines += ['=' * 72, entry['case_id'], '=' * 72,
                      'Entrevista limpia: entrevistas/' + entry['case_id'] + '.txt',
                      'JSON de origen: ' + entry['source_json'],
                      'Excel correspondiente: ' + entry['source_xlsx'],
                      'Fuente de las citas: messages[position].message_text del JSON.',
                      'El Excel clasifica preguntas; no se utilizó como catálogo de RF.', '']
            if case.get('notes'):
                lines += ['Observaciones de la entrevista:'] + ['  - ' + n for n in case['notes']] + ['']
            for req in case['catalog']:
                lines.append(f"{entry['case_id']}-{req['id']} | {column}-{req['id']} | {req['status'].upper().replace('_', ' ')}")
                if req['status'] == 'no_identificado':
                    lines.append('  No se incluye como requisito esperado de esta entrevista.')
                    if req.get('note'):
                        lines.append('  Observación: ' + req['note'])
                else:
                    lines.append('  ' + req['requirement_es'])
                    lines.extend(render_evidence(req, messages))
                lines.append('')
            if case['additional']:
                lines += ['FUNCIONES ADICIONALES CON EVIDENCIA', '']
                for number, req in enumerate(case['additional'], 1):
                    lines += [f"{entry['case_id']}-A{number:02d} | Adicional al catálogo", '  ' + req['requirement_es']]
                    lines.extend(render_evidence(req, messages))
                    lines.append('')
        write_text(OUT / folder / 'requisitos_funcionales.txt', '\n'.join(lines))

    status_counts = Counter(r['status'] for c in cases for r in c['catalog'])
    report = {
        'date': '2026-11-23',
        'input_interviews': len(entries),
        'catalog_reviews': sum(len(c['catalog']) for c in cases),
        'catalog_status_counts': dict(status_counts),
        'additional_requirements': sum(len(c['additional']) for c in cases),
        'verified_evidence_quotes': evidence_count,
        'source_catalog_sha256': hashlib.sha256((ROOT / 'requirements.csv').read_bytes()).hexdigest(),
        'source_dataset_url': 'https://zenodo.org/records/15016930',
        'review_origin': 'Revisión asistida por IA de JSON locales; no son anotaciones RQ2 originales.',
        'entries': entries,
    }
    (OUT / 'fuentes_y_verificacion.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    index = ['ÍNDICE DE ENTREVISTAS Y ARCHIVOS DE ORIGEN', '=' * 72, '',
             'Las rutas de entrada son relativas a entrevistas_limpias.',
             'Las rutas JSON/Excel son relativas a la carpeta original entrevistas.',
             'Busca el código corto en requisitos_funcionales.txt de su escenario.', '']
    for entry in entries:
        index += [entry['case_id'], '  Entrada: ' + entry['interview_file'],
                  '  Referencia: ' + entry['folder'] + '/requisitos_funcionales.txt',
                  '  JSON: ' + entry['source_json'], '  Excel: ' + entry['source_xlsx'],
                  f"  Intervenciones: {entry['message_count']}", '']
    write_text(OUT / 'INDICE.txt', '\n'.join(index))
    guide = '''ENTREVISTAS LIMPIAS PARA EVALUAR EXTRACCIÓN DE REQUISITOS
======================================================================

1. QUÉ CARGAR EN TU SISTEMA

Abre salon/entrevistas o esqui/entrevistas y carga UN archivo TXT por prueba.
También puedes copiar y pegar todo su texto. Hay 15 entrevistas del salón
y 18 de centros de esquí. Son 33 conversaciones de dos escenarios.

Cada archivo contiene únicamente el diálogo, con el rol de quien habla
y la marca de mensaje M. Las preguntas y respuestas mantienen el orden
original indicado por position. M009 significa position = 9 en el JSON.

2. DÓNDE VER LOS REQUISITOS PARA COMPARAR

salon/requisitos_funcionales.txt
esqui/requisitos_funcionales.txt

Cada archivo presenta primero los ocho requisitos funcionales del catálogo
del escenario, con texto original y traducción española. Después contiene
una sección por entrevista: requisitos respaldados, parciales, no
identificados y funciones adicionales, con citas y mensajes de origen.

Reserva estos archivos para evaluar la salida de tu sistema. La entrada
del extractor es solo la entrevista. Busca el código corto, por ejemplo
SALON-01, para localizar la referencia que corresponde a esa entrada.

La referencia por entrevista es una revisión asistida por IA preparada para
esta entrega; requiere validación humana antes de usarla como referencia
definitiva de tesis. No sustituye las etiquetas publicadas por los autores.

3. DE DÓNDE SALIÓ CADA CONTENIDO

- Diálogo: interviews_json/<identificador>.json, campo messages.
- Roles: message_type 1 = entrevistador; 2 = participante.
- Orden y citas: campo position del mensaje original.
- Catálogo: requirements.csv, columna Salon o Ski, filas R1 a R8.
- Excel relacionado: interviews_categorized_rq3/<mismo identificador>.xlsx.
  Su columna Category clasifica preguntas, no requisitos funcionales.
- INDICE.txt vincula cada nombre corto con los archivos originales.
- fuentes_y_verificacion.json guarda identificadores, conteos y huellas
  SHA-256 para identificar exactamente las fuentes y las entradas.

Los archivos originales permanecen en la carpeta entrevistas. Las rutas
JSON/Excel citadas en las referencias parten de esa carpeta original.

4. QUÉ PREPARACIÓN SE REALIZÓ

Se ordenaron todos los mensajes por position (11 JSON tenían el arreglo
desordenado). Se excluyeron 21 mensajes de tipo 0, que son instrucciones
internas del entrevistador. Se conservaron las 1.194 intervenciones de
tipos 1 y 2. Se recortó únicamente el espacio en blanco al principio y al
final de cada intervención y se añadieron separadores y etiquetas de rol.

El idioma, las erratas y los caracteres presentes en las fuentes se
conservaron. Hay conversaciones en inglés y algunas en alemán o con
mezcla de idiomas. Los requisitos de apoyo se redactaron en español y
las citas conservan el idioma original. La transcripción incluye los
resúmenes y propuestas del entrevistador que forman parte del diálogo;
la referencia distingue su respaldo por parte del participante.

5. CÓMO COMPARAR

Para cada prueba guarda el código de entrevista y la salida de tu sistema.
Compara las funciones por significado y alcance, usando la evidencia de
la conversación. Un requisito parcial exige solo lo expresado. Uno no
identificado no debe contarse como omisión del extractor. Revisa también
funciones válidas que aparezcan en la entrevista y no estén en el catálogo.

Una fila del catálogo puede contener varias funciones y tu sistema puede
separarlas en varias filas. Define una misma unidad de comparación para
referencia y salida antes de calcular precisión, exhaustividad o F1.

6. FUENTE ACADÉMICA

Korn, A., Gorsch, S. y Vogelsang, A. LLMREI: Automating Requirements
Elicitation Interviews with LLMs. Paquete de replicación, versión 2.
https://zenodo.org/records/15016930
DOI: 10.5281/zenodo.15016930
Artículo: https://arxiv.org/html/2507.02564v1

El requirements.csv local coincide con el MD5 publicado:
0eb848d74512e39e055e0132546322c1.

El paquete completo publica también RQ2_data.csv, ausente de la carpeta
original recibida. Ese archivo no se utilizó para producir las etiquetas
de respaldo de esta entrega. El estudio analiza entrevistas simuladas;
la evaluación de tu extractor debe describir esa procedencia.
'''
    write_text(OUT / '00_LEEME.txt', guide)
    print(json.dumps({k: v for k, v in report.items() if k != 'entries'}, ensure_ascii=False, indent=2))


def prepare():
    WORK.mkdir(exist_ok=True)
    entries = []
    for scenario, (folder, prefix) in SCENARIOS.items():
        cases = []
        for path in sorted((ROOT / 'interviews_json').glob('*.json')):
            data = json.loads(path.read_text(encoding='utf-8'))
            if data['scenario'] == scenario:
                cases.append((path, data))
        for number, (path, data) in enumerate(cases, 1):
            case_id = f'{prefix}-{number:02d}'
            messages = sorted(data['messages'], key=lambda m: m['position'])
            conversation = [m for m in messages if m['message_type'] in (1, 2)]
            target = OUT / folder / 'entrevistas' / f'{case_id}.txt'
            target.parent.mkdir(parents=True, exist_ok=True)
            text = '\n\n'.join(
                f"[M{m['position']:03d}] {'Entrevistador' if m['message_type'] == 1 else 'Participante'}\n"
                + m['message_text'].strip()
                for m in conversation
            ) + '\n'
            target.write_text(text, encoding='utf-8')
            entry = {
                'case_id': case_id, 'scenario': scenario, 'folder': folder,
                'id': data['id'], 'source_json': str(path.relative_to(ROOT)).replace('\\', '/'),
                'source_xlsx': f'interviews_categorized_rq3/{data["id"]}.xlsx',
                'source_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                'interview_file': str(target.relative_to(OUT)).replace('\\', '/'),
                'message_count': len(conversation),
                'excluded_system_messages': len(messages) - len(conversation),
                'reordered': data['messages'] != messages,
            }
            entries.append(entry)
    (WORK / 'inventory.json').write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding='utf-8')
    assignments = [entries[:15], entries[15:24], entries[24:]]
    for i, batch in enumerate(assignments, 1):
        (WORK / f'batch_{i}.json').write_text(json.dumps(batch, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'interviews': len(entries), 'batches': [[x['case_id'] for x in batch] for batch in assignments]}, ensure_ascii=False))


if __name__ == '__main__':
    build() if len(sys.argv) > 1 and sys.argv[1] == 'build' else prepare()

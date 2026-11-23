"""Run explicitly with a local Ollama model; never modifies application data.

python -m tests.manual_transcription_model is not required: run this file directly.
"""
import argparse
import json
import sys
import time
import requests
import sqlite3
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.ollama_service import OllamaService
from app.services.transcription_correction import improve_transcription

CASES = {
    'ropa': (
        'Para comprobarlo registraría una tanceta con código 123456, nombre camiseta básica, '
        'talla M, color azul, precio de 10 dólares y la cantidad de sincúnidad. '
        'Si ese código no existe, debe aparecer un producto con esos datos y sincúnidades. '
        'No deben aparecer cinco productos separados. Debe seguir habiendo un producto, sin sumar otras cinco unidades.',
        ['registraría una camiseta', 'cantidad de cinco unidades'], ['tanceta', 'sincúnidad', 'sincunidad']),
    'clinica': (
        'El paciente pide una sitta médica. La cita es para una consulta con el médico. '
        'La recepcionista registra la fecha y el consultorio. No se pueden reservar dos citas '
        'con el mismo médico a las 10:30.', ['cita'], ['sitta']),
    'taller': (
        'El mecánico prepara un presupueso para reparar la bicicleta. El presupuesto '
        'debe indicar el coste y las piezas. Si el cliente no acepta, no se inicia la reparación.',
        ['presupuesto'], ['presupueso']),
}


class RecordingModel(OllamaService):
    def generate_json(self, prompt, schema, **kwargs):
        kwargs['timeout'] = 900
        if getattr(self, 'simple_prompt', False):
            text = prompt.split('<transcripcion>', 1)[1].split('</transcripcion>', 1)[0]
            prompt = ('Corrige esta transcripción de voz para que esté escrita en español natural. '
                      'Hay palabras mal reconocidas y palabras pegadas. Reconstruye lo que quiso '
                      'decir la persona a partir del contexto y corrige esos errores. '
                      'Mantén los datos, cantidades y condiciones. No agregues funcionalidades. '
                      'Devuelve el texto corregido completo en el campo text.\n' + text)
        if getattr(self, 'edits', False):
            text = prompt.split('<transcripcion>', 1)[1].split('</transcripcion>', 1)[0]
            edit_schema = {'type': 'object', 'properties': {'edits': {'type': 'array', 'maxItems': 16,
                'items': {'type': 'object', 'properties': {'original': {'type': 'string'},
                    'replacement': {'type': 'string'}}, 'required': ['original', 'replacement']}}}, 'required': ['edits']}
            answer = super().generate_json(
                'This is a Spanish speech-recognition transcript with garbled words, NOT invented product names. '
                'Find the garbled words and reconstruct their intended Spanish meaning using nearby words. '
                'Split accidentally joined words. Return only short literal replacements. '
                'Do not copy the text unchanged. Do not change valid words, numbers, negations or business rules. '
                'Never convert numbers written as words into digits or digits into words. '
                'If an object is explicitly named elsewhere, reuse that correct name. '
                'Do not change quantities; recover a malformed quantity only when another phrase confirms it.\n' + text,
                edit_schema, num_predict=1200, timeout=900)
            print(json.dumps({'edits': answer}, ensure_ascii=False), flush=True)
            result_text = text
            for edit in answer.get('edits', []):
                before, after = edit.get('original'), edit.get('replacement')
                if isinstance(before, str) and isinstance(after, str) and before:
                    result_text = result_text.replace(before, after)
            result = {'text': result_text}
        elif getattr(self, 'plain', False):
            text = prompt.split('<transcripcion>', 1)[1].split('</transcripcion>', 1)[0]
            prompt = ('Reescribe en español correcto esta transcripción de voz. Corrige las palabras '
                      'mal reconocidas usando el contexto. Mantén los datos y las condiciones. '
                      'Responde únicamente con el texto corregido, sin comentarios.\n\n' + text)
            response = requests.post(self.url, json={'model': self.model_name, 'prompt': prompt,
                **({'think': False} if self.model_name.startswith('qwen3') else {}),
                'stream': False, 'options': {'temperature': 0, 'num_ctx': 4096, 'num_predict': 500}}, timeout=900)
            response.raise_for_status()
            data = response.json()
            if data.get('done_reason') == 'length':
                raise ValueError('Respuesta truncada')
            result = {'text': data.get('response', '').strip()}
        else:
            result = super().generate_json(prompt, schema, **kwargs)
        print(json.dumps({'raw': result}, ensure_ascii=False), flush=True)
        return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--model', default='gemma3:12b')
    parser.add_argument('--case', choices=CASES, default='ropa')
    parser.add_argument('--simple-prompt', action='store_true')
    parser.add_argument('--think', action='store_true')
    parser.add_argument('--plain', action='store_true')
    parser.add_argument('--edits', action='store_true')
    parser.add_argument('--saved-correction', type=int)
    args = parser.parse_args()
    original, expected, errors = CASES[args.case]
    if args.saved_correction is not None:
        database = Path(__file__).resolve().parents[1] / 'instance' / 'srs.db'
        with sqlite3.connect(database.as_uri() + '?mode=ro', uri=True) as connection:
            row = connection.execute('SELECT original FROM transcription_correction WHERE id=?',
                                     (args.saved_correction,)).fetchone()
        if row is None:
            raise ValueError('No existe esa propuesta guardada')
        original = row[0]
    started = time.monotonic()
    model = RecordingModel(model_name=args.model, thinking=args.think if args.model.startswith('qwen3') else None)
    model.simple_prompt = args.simple_prompt
    model.plain = args.plain
    model.edits = args.edits
    result = improve_transcription(original, model)
    checks = {word: word.casefold() in result.casefold() for word in expected}
    checks.update({f'removed:{word}': word.casefold() not in result.casefold() for word in errors})
    print(json.dumps({'case': args.case, 'model': args.model, 'seconds': round(time.monotonic()-started, 1),
                      'result': result, 'checks': checks}, ensure_ascii=False), flush=True)
    sys.exit(0 if all(checks.values()) else 1)

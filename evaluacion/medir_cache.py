"""Microprueba de reutilización de entrada. No produce notas de evaluación."""
import json
import time
from pathlib import Path
from ollama import Client
from revision import indexar
from valoracion_directa import preparar_prompt, esquema


def main():
    root = Path(__file__).resolve().parent
    carpeta = sorted((root / 'resultados').glob('SALON-05_*'))[-1]
    e = indexar((carpeta / 'entrevista_evaluado.txt').read_text(encoding='utf-8'), 'E')
    d = indexar((carpeta / 'sistema_evaluado.txt').read_text(encoding='utf-8'), 'D')
    client = Client(host='http://localhost:11434', timeout=1800)
    salida = {'tipo': 'Microprueba de caché, salida deliberadamente limitada: NO son puntuaciones',
              'modelo': 'gemma3:12b', 'carpeta_fuente': str(carpeta), 'mediciones': []}
    for metrica in ('Completitud', 'Coherencia'):
        print('Midiendo lectura:', metrica, flush=True)
        start = time.perf_counter()
        r = client.chat(model='gemma3:12b',
            messages=[{'role': 'user', 'content': preparar_prompt(metrica, e, d)}],
            format=esquema(metrica, e, d).model_json_schema(), keep_alive='30m',
            options={'temperature': 0, 'num_ctx': 40960, 'num_predict': 8, 'seed': 42})
        fila = {'metrica': metrica, 'segundos': time.perf_counter() - start}
        for campo in ('prompt_eval_count', 'eval_count', 'prompt_eval_duration', 'eval_duration', 'load_duration'):
            fila[campo] = getattr(r, campo, None)
        salida['mediciones'].append(fila)
        (root / 'medicion_cache.json').write_text(json.dumps(salida, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps(fila), flush=True)


if __name__ == '__main__':
    main()

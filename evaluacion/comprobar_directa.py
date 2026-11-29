"""Prueba de integración real breve; no mide fiabilidad del conjunto."""
import os
os.environ['DEEPEVAL_TELEMETRY_OPT_OUT'] = 'YES'
os.environ['OTEL_SDK_DISABLED'] = 'true'
import json
import time
from pathlib import Path
from juez_local import JuezLocal
from rubrica import VERSION, pasos, ANCLAJES
from deepeval.metrics import GEval
from deepeval.metrics.g_eval import Rubric
from deepeval.test_case import LLMTestCase, SingleTurnParams


def main():
    source = 'Participante: Los clientes deben poder reservar citas y reprogramarlas. El sistema enviará confirmación por correo electrónico.'
    doc = 'RF-1: Permitir reservar citas.\nADICIONALES:\nPermitir reprogramar las citas y enviar confirmaciones por correo electrónico.\nPrioridad: pendiente de aclaración.'
    judge = JuezLocal('gemma3:12b', 'http://localhost:11434',
        {'temperature': 0, 'num_ctx': 32768, 'num_predict': 1536, 'seed': 42})
    judge.valoracion_directa = True
    judge.contexto_evidencia = ('Completitud', source, doc)
    metric = GEval(name='Completitud', model=judge, async_mode=False, threshold=None,
        evaluation_params=[SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT],
        evaluation_steps=pasos('Completitud'), rubric=[Rubric(**a) for a in ANCLAJES])
    start = time.perf_counter()
    metric.measure(LLMTestCase(input=source, actual_output=doc))
    result = dict(version=VERSION, tipo='Prueba breve; no evaluación de entrevista real',
        entrevista=source, documento=doc, puntaje=metric.score, justificacion=metric.reason,
        advertencias=judge.advertencias, respuestas=judge.intentos,
        segundos=round(time.perf_counter()-start, 2))
    (Path(__file__).parent / 'comprobacion_directa.json').write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='respuestas'}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()

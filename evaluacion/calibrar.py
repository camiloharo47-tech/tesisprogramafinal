import os, json
from pathlib import Path
os.environ['DEEPEVAL_TELEMETRY_OPT_OUT']='YES'
os.environ['OTEL_SDK_DISABLED']='true'
os.environ['DEEPEVAL_PER_ATTEMPT_TIMEOUT_SECONDS_OVERRIDE']='1800'
os.environ['DEEPEVAL_PER_TASK_TIMEOUT_SECONDS_OVERRIDE']='3600'
from juez_local import JuezLocal
from rubrica import pasos, ANCLAJES, VERSION
from deepeval.metrics import GEval
from deepeval.metrics.g_eval import Rubric
from deepeval.test_case import LLMTestCase, SingleTurnParams
judge=JuezLocal('qwen3:8b','http://localhost:11434',{'temperature':0,'num_ctx':8192,'num_predict':2048,'seed':42})
source='Participante: El sistema debe registrar citas con fecha. Si la fecha falta, debe rechazar el registro.'
results=[]
for label, output in [('compatible','RF-01: Registrar citas con fecha y rechazar el registro sin fecha. Prioridad: pendiente.'),('contradictorio','RF-01: Registrar siempre las citas aunque falte la fecha.')]:
 metric=GEval(name='Coherencia',model=judge,async_mode=False,threshold=None,evaluation_params=[SingleTurnParams.INPUT,SingleTurnParams.ACTUAL_OUTPUT],evaluation_steps=pasos('Coherencia'),rubric=[Rubric(**a) for a in ANCLAJES])
 metric.measure(LLMTestCase(input=source,actual_output=output))
 results.append({'caso_sintetico':label,'entrada':source,'salida':output,'puntaje':metric.score,'razon':metric.reason})
 print(label,metric.score,flush=True)
 Path('calibracion_sintetica.json').write_text(json.dumps({'rubrica':VERSION,'modelo':'qwen3:8b','resultados':results},ensure_ascii=False,indent=2),encoding='utf-8')

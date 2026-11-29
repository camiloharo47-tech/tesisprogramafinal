"""Ejecuta solo extracción sobre una copia; no modifica instance/srs.db."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from app import create_app, db
from app.models import Interview, Project, Requirement
from app.agents.requirements_agent import RequirementsAgent

out = Path(__file__).resolve().parent
before = json.loads((out / 'antes.json').read_text(encoding='utf-8'))
cache = {}
for previous in out.glob('ejecucion_*/llm.json'):
    for call in json.loads(previous.read_text(encoding='utf-8')):
        if 'result' in call:
            cache[json.dumps([call['prompt'], call['schema']], sort_keys=True)] = call['result']
trial = out / time.strftime('ejecucion_%Y%m%d_%H%M%S')
trial.mkdir()
app = create_app({'TESTING': True, 'SQLALCHEMY_DATABASE_URI': 'sqlite:///' + str(trial / 'piloto.db'),
                  'UPLOAD_FOLDER': str(trial / 'uploads'), 'GENERATED_FOLDER': str(trial / 'generated')})
with app.app_context():
    project = Project(name='SALON-01 piloto de extracción', description=before['project'][0]['description'])
    db.session.add(project)
    db.session.flush()
    interview = Interview(project_id=project.id, transcription=before['interview']['transcription'])
    db.session.add(interview)
    db.session.commit()
    agent = RequirementsAgent()
    generate = agent.ollama.generate_json
    calls = []
    def logged(prompt, schema, **kwargs):
        start = time.monotonic()
        index = len(calls) + 1
        entry = {'index': index, 'prompt': prompt, 'schema': schema}
        calls.append(entry)
        print(f'LLM llamada {index}: {list(schema.get("properties", {}))}', flush=True)
        try:
            key = json.dumps([prompt, schema], sort_keys=True)
            entry['cached'] = key in cache
            result = cache[key] if key in cache else generate(prompt, schema, **kwargs)
            entry['result'] = result
            return result
        except Exception as exc:
            entry['error'] = str(exc)
            raise
        finally:
            entry['seconds'] = time.monotonic() - start
            (trial / 'llm.json').write_text(json.dumps(calls, ensure_ascii=False, indent=2), encoding='utf-8')
            print(f'LLM llamada {index}: {entry["seconds"]:.1f}s', flush=True)
    agent.ollama.generate_json = logged
    started = time.monotonic()
    results = agent.process(interview.id)
    payload = {'source': 'antes.json:interview.transcription', 'model': agent.ollama.model_name,
               'input_sha256': hashlib.sha256(interview.transcription.encode()).hexdigest(),
               'seconds': time.monotonic() - started, 'requirements': results}
    (trial / 'despues.json').write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    for row in results:
        print(row['description'], flush=True)
    print('RESULTADOS:', trial, flush=True)

"""Adaptador local: salida estructurada, sin pensamiento extendido de Qwen."""
import asyncio
import json
import math
from deepeval.models import DeepEvalBaseLLM
from ollama import Client
from evidencia import INSTRUCCION, CATEGORIAS, esquema, auditar


class JuezLocal(DeepEvalBaseLLM):
    def __init__(self, model, base_url, options):
        self.base_url = base_url
        self.options = options
        self.intentos = []
        self.contexto_evidencia = None
        self.hallazgos = []
        self.advertencias = []
        self.revision_activada = False
        self.revision = {}
        self.valoracion_directa = False
        super().__init__(model)

    def load_model(self):
        return Client(host=self.base_url, timeout=1800)

    def get_model_name(self):
        return self.name + ' (Ollama local)'

    def generate(self, prompt, schema=None, **kwargs):
        base_schema = schema
        controlar = (self.contexto_evidencia is not None and schema is not None
                     and {'score', 'reason'} <= set(schema.model_fields))
        if controlar:
            if self.valoracion_directa:
                from valoracion_directa import valorar
                return valorar(self, *self.contexto_evidencia, base_schema)
            schema = esquema(schema)
            metrica, entrevista, documento = self.contexto_evidencia
            prompt += INSTRUCCION + '\nCategorías de defectos admitidas para esta métrica: ' + ', '.join(sorted(CATEGORIAS[metrica]))
        messages = [{'role': 'user', 'content': prompt}]
        for attempt in range(2):
            response = self.model.chat(model=self.name, messages=messages,
                format=schema.model_json_schema() if schema else 'json',
                think=False, options=self.options)
            content = response.message.content or ''
            record = {'intento': attempt + 1, 'done_reason': response.done_reason,
                      'prompt_eval_count': getattr(response, 'prompt_eval_count', None),
                      'eval_count': response.eval_count, 'contenido': content}
            self.intentos.append(record)
            try:
                if not content.strip():
                    raise ValueError('Respuesta vacía del juez.')
                if controlar:
                    datos = json.loads(content)
                    parsed = base_schema.model_validate(datos)
                    if not math.isfinite(parsed.score) or not 0 <= parsed.score <= 10:
                        raise ValueError('Puntaje fuera de escala 0 a 10.')
                    self.hallazgos, self.advertencias = auditar(datos, metrica, entrevista, documento)
                    if response.done_reason == 'length':
                        self.advertencias.append('Se alcanzó el límite de salida; JSON completo recuperado.')
                    record['advertencias'] = self.advertencias
                    if self.revision_activada:
                        from revision import revisar
                        self.revision = {'puntaje_inicial': parsed.score / 10,
                                         'justificacion_inicial': parsed.reason,
                                         'advertencias_iniciales': list(self.advertencias)}
                        try:
                            score, reason, hallazgos = revisar(self, metrica, entrevista, documento, parsed)
                            self.revision.update(estado='aplicada', puntaje_revisado=score / 10,
                                                 hallazgos=hallazgos)
                            self.advertencias = ['Revisión automatizada con evidencias localizadas; no equivale a validación humana ni garantiza una interpretación correcta.']
                            return base_schema.model_validate({'score': score, 'reason': reason})
                        except Exception as error:
                            self.revision.update(estado='fallo_conserva_inicial', error=str(error))
                            self.advertencias.append('Falló la revisión; se conserva la valoración inicial: ' + str(error))
                    return parsed
                parsed = schema.model_validate_json(content) if schema else content
                return parsed
            except ValueError as error:
                record['error'] = str(error)
                if attempt == 1:
                    raise
                messages.extend([{'role': 'assistant', 'content': content},
                                 {'role': 'user', 'content': 'Respuesta inválida: ' + str(error)[:600]
                                  + '. Devuelve JSON completo con score numérico de 0 a 10 y reason. Puedes abreviar los hallazgos. Mantén la misma rúbrica; no busques una nota mayor.'}])

    async def a_generate(self, prompt, schema=None, **kwargs):
        return await asyncio.to_thread(self.generate, prompt, schema, **kwargs)

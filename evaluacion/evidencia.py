"""Control de citas y categorías; no certifica la interpretación semántica del juez."""
import unicodedata
from typing import Literal

from pydantic import BaseModel, Field, create_model


VERSION = 'evidencia-2-advertencias'
CATEGORIAS = {
    'Completitud': {'omision'},
    'Coherencia': {'contradiccion', 'afirmacion_sin_respaldo'},
    'Claridad': {'ambiguedad'},
    'Verificabilidad': {'limitacion_verificacion', 'afirmacion_sin_respaldo'},
}


class Hallazgo(BaseModel):
    tipo: Literal['cumplimiento', 'limitacion_entrada', 'omision', 'contradiccion',
                  'afirmacion_sin_respaldo', 'ambiguedad', 'limitacion_verificacion']
    cita_entrevista: str
    cita_documento: str
    cita_documento_contrapuesta: str
    explicacion: str


INSTRUCCION = '''
CONTROL OBLIGATORIO DE EVIDENCIA:
Devuelve hallazgos estructurados además de score y reason. Usa citas breves LITERALES,
sin puntos suspensivos añadidos. Usa cadena vacía cuando no corresponda una cita.
Incluye al menos un hallazgo; resume los hallazgos más relevantes sin repetirlos.
INPUT contiene la entrevista fuente. ACTUAL_OUTPUT es el documento evaluado,
que puede incluir citas de respaldo en otro idioma. Esas citas siguen siendo
parte de ACTUAL_OUTPUT: no las atribuyas literalmente a INPUT ni las traduzcas
como si fueran citas literales. Copia cita_entrevista solo desde INPUT.
No añadas códigos RF, encabezados ni la fórmula El sistema deberá a las citas
si no aparecen juntos literalmente. Pon identificadores en explicacion.
Usa fragmentos cortos y como máximo cuatro hallazgos representativos.
Para cumplimiento cita el documento. Para limitacion_entrada cita la entrevista.
Para omision cita una petición CONFIRMADA en INPUT y revisa TODO ACTUAL_OUTPUT,
incluidos anexos y otros RF, por cobertura semántica antes de afirmar su ausencia.
La ausencia de una palabra exacta no demuestra omisión. No exijas elementos
marcados como no mencionados, no identificados o propuestas no confirmadas.
Para contradiccion cita el documento y la entrevista incompatible, o dos citas
incompatibles del documento (cita_documento_contrapuesta).
Para afirmacion_sin_respaldo cita la afirmación del documento y revisa toda la
entrevista. Para ambiguedad cita el enunciado y explica DOS lecturas incompatibles;
varias acciones relacionadas no son automáticamente ambiguas.
Para limitacion_verificacion cita el comportamiento que no permite comprobar un
resultado. Reconoce también los comportamientos observables que sí se pueden probar.
Separa limitaciones de la entrevista de defectos introducidos al documentar.
reason debe resumir EXCLUSIVAMENTE estos hallazgos. No agregues otros defectos.
Calcula score según los anclajes y la extensión de los problemas demostrados,
no por cantidad de campos vacíos ni por cantidad de hallazgos enumerados.
'''


def esquema(base):
    return create_model('PuntuacionConEvidencia', __base__=base,
                        hallazgos=(list[Hallazgo], Field(default_factory=list)))


def auditar(datos, metrica, entrevista, documento):
    """Conserva la nota: los problemas de evidencias son advertencias, no errores."""
    avisos = []
    hallazgos = datos.get('hallazgos', [])
    if not isinstance(hallazgos, list):
        return [], ['Hallazgos con formato no válido; revisar justificación.']
    if not hallazgos:
        avisos.append('El juez no proporcionó hallazgos estructurados.')
    for i, dato in enumerate(hallazgos, 1):
        try:
            validar([Hallazgo.model_validate(dato)], metrica, entrevista, documento)
        except ValueError as error:
            avisos.append(f'Hallazgo {i}: {error}')
    return hallazgos, avisos


def normalizar(text):
    return ' '.join(unicodedata.normalize('NFC', text).split()).casefold()


def validar(hallazgos, metrica, entrevista, documento):
    permitidas = CATEGORIAS[metrica] | {'cumplimiento', 'limitacion_entrada'}
    for h in hallazgos:
        if h.tipo not in permitidas:
            raise ValueError(f'Categoría {h.tipo} no válida para {metrica}.')
        for cita, texto in [(h.cita_entrevista, entrevista),
                            (h.cita_documento, documento),
                            (h.cita_documento_contrapuesta, documento)]:
            if cita and normalizar(cita) not in normalizar(texto):
                raise ValueError(f'Cita no localizada en su texto de origen: {cita[:120]}')
        if not h.explicacion.strip():
            raise ValueError('Hallazgo sin explicación.')
        if h.tipo in {'omision', 'limitacion_entrada'} and not h.cita_entrevista.strip():
            raise ValueError('Omisión o limitación de entrada sin cita de la entrevista.')
        if h.tipo not in {'omision', 'limitacion_entrada'} and not h.cita_documento.strip():
            raise ValueError('Hallazgo sin cita del documento evaluado.')
        if h.tipo == 'contradiccion' and not (
                h.cita_entrevista.strip() or h.cita_documento_contrapuesta.strip()):
            raise ValueError('Contradicción sin las dos afirmaciones incompatibles.')

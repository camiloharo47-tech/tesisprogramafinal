"""Conservative text correction: proposals never replace audio evidence silently."""
import re
import unicodedata
from collections import Counter
from difflib import SequenceMatcher
from app.services.ollama_service import OllamaService
from flask import current_app, has_app_context
from config import Config


def _protected_details(text):
    return (re.findall(r'\d+(?:[.,]\d+)*', text),
            re.findall(r'\b(?:no|nunca|sin|ni|jamás|tampoco|ninguno|ninguna|ningún|ningunos|ningunas|nadie|nada|es|son|o|mayor|menor|igual|diferente)\b', text.casefold()))


def _preserve_sensitive_edits(original, proposed):
    """Keep independent local corrections even when a different edit is unsafe."""
    pattern = r'\d+(?:[.,]\d+)*|\w+|[^\w\s]'
    before = list(re.finditer(pattern, original))
    after = list(re.finditer(pattern, proposed))
    matcher = SequenceMatcher(None, [m.group().casefold() for m in before],
                              [m.group().casefold() for m in after], autojunk=False)
    changes = []
    number_words = dict(enumerate(('cero', 'uno', 'dos', 'tres', 'cuatro', 'cinco',
                                  'seis', 'siete', 'ocho', 'nueve', 'diez')))
    for tag, i, j, k, l in matcher.get_opcodes():
        if tag == 'equal':
            continue
        start = before[i].start() if i < len(before) else len(original)
        end = before[j-1].end() if j > i else start
        old = original[start:end]
        new = proposed[after[k].start():after[l-1].end()] if l > k else ''
        if any(new.count(quote) != old.count(quote) for quote in ('"', "'", '«', '»')):
            continue
        if tag == 'insert':
            # Only punctuation and small grammatical connectors may be added.
            if any(w not in {'a', 'al', 'de', 'del', 'el', 'la', 'los', 'las', 'que', 'y', 'o', 'en'}
                   for w in re.findall(r'\w+', new.casefold())):
                continue
            if re.search(r'\w', new):
                new += ' '
        elif tag == 'delete':
            continue
        else:
            if len(old.split()) > 12 or len(new.split()) > len(old.split()) + 3:
                continue
            # Recover malformed spoken quantities only when the same number is
            # explicitly written in words elsewhere and resembles the ASR span.
            if not re.search(r'\d', old):
                for digit in re.findall(r'\b\d+\b', new):
                    word = number_words.get(int(digit))
                    if word and re.search(r'\b' + word + r'\b', original.casefold()):
                        candidate = re.sub(r'\b' + digit + r'\b', word, new)
                        if SequenceMatcher(None, old.casefold(), candidate.casefold(), autojunk=False).ratio() >= .60:
                            new = candidate
            if SequenceMatcher(None, old.casefold(), new.casefold(), autojunk=False).ratio() < .30:
                continue
        if _protected_details(old) != _protected_details(new):
            continue
        unusual = lambda value: Counter(c for c in value if unicodedata.category(c)[0] in {'S', 'C'} and c not in '\n\r\t')
        if unusual(new) - unusual(old):
            continue
        changes.append((start, end, new))
    result = original
    for start, end, replacement in reversed(changes):
        result = result[:start] + replacement + result[end:]
    result = re.sub(r'\s+([,.;:])', r'\1', result)
    result = re.sub(r'([,;:.])(?=[^\W\d_])', r'\1 ', result)
    return result


def improve_transcription(text, llm=None):
    if not text or not text.strip():
        raise ValueError('No hay texto para mejorar.')
    # Small independent chunks avoid overflowing the local model context.
    chunks = []
    remaining = text.strip()
    while len(remaining) > 1200:
        cut = max(remaining.rfind('. ', 500, 1200), remaining.rfind('\n', 500, 1200))
        if cut < 0:
            cut = remaining.rfind(' ', 500, 1200)
        if cut < 0:
            raise ValueError('El texto contiene un fragmento demasiado largo sin separaciones.')
        chunks.append(remaining[:cut + 1])
        remaining = remaining[cut + 1:]
    chunks.append(remaining)
    if len(chunks) > 20:
        raise ValueError('La transcripción es demasiado larga para una corrección en una sola solicitud.')
    schema = {'type': 'object', 'properties': {'text': {'type': 'string'}},
              'required': ['text'], 'additionalProperties': False}
    results = []
    settings = current_app.config if has_app_context() else vars(Config)
    model_name = settings.get('TRANSCRIPTION_CORRECTION_MODEL', Config.TRANSCRIPTION_CORRECTION_MODEL)
    timeout = settings.get('TRANSCRIPTION_CORRECTION_TIMEOUT', Config.TRANSCRIPTION_CORRECTION_TIMEOUT)
    model = llm or OllamaService(model_name=model_name,
                                thinking=False if model_name.startswith('qwen3') else None)
    for chunk in chunks:
        prompt = ('Corrige esta transcripción de voz para que esté escrita en español natural. '
                  'Hay palabras mal reconocidas y palabras pegadas. Reconstruye lo que quiso '
                  'decir la persona a partir del contexto y corrige esos errores. '
                  'Mantén los datos, cantidades y condiciones. No agregues funcionalidades. '
                  'Si el nombre correcto de un objeto aparece en el texto, reutiliza ese nombre '
                  'para corregir su mención deformada; no lo sustituyas por un término más general. '
                  'Conserva los números escritos en letras como palabras, y las cifras como cifras. '
                  'Devuelve el texto corregido completo en el campo text.\n'
                  '<transcripcion>' + chunk + '</transcripcion>')
        value = model.generate_json(prompt, schema, num_predict=1800, timeout=timeout)
        corrected = value.get('text') if isinstance(value, dict) else None
        if not isinstance(corrected, str) or not corrected.strip():
            raise ValueError('La IA no devolvió una corrección válida. El texto original se conserva.')
        corrected = corrected.strip()
        original_comparison = ' '.join(chunk.casefold().split())
        corrected_comparison = ' '.join(corrected.casefold().split())
        if SequenceMatcher(None, original_comparison, corrected_comparison,
                           autojunk=False).ratio() < .70:
            raise ValueError('La propuesta cambia demasiado el texto original; no se aplicó.')
        results.append(_preserve_sensitive_edits(chunk, corrected))
    return ''.join(results)



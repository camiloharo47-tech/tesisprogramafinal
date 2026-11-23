# Pruebas locales de corrección de transcripción

Fecha: 2026-11-17. Ejecución local en CPU; estos casos exploratorios no constituyen una evaluación general del modelo.

## Qwen3 8B (Q4_K_M)

Descargado mediante Ollama. No activado como corrector en la aplicación.

| Variante | Duración observada | Resultado en el fragmento de ropa |
|---|---:|---|
| Instrucción conservadora, JSON, sin razonamiento | 42,4 s | Conservó `tanceta` y `sincúnidad`. |
| Instrucción breve, JSON, sin razonamiento | 29,6 s | Corrigió puntuación; conservó las palabras incorrectas. |
| Texto directo, sin JSON ni razonamiento | 26,5 s | Conservó las palabras incorrectas. |
| Sustituciones breves, sin razonamiento | 19,0 s | Propuso `tanda` y `sincunidad`, sin recuperar el significado. |
| Razonamiento habilitado | Prueba detenida | Sin resultado utilizable dentro del tiempo observado; no se concluye sobre su calidad. |

La comprobación por mera desaparición de la palabra con tilde produjo un falso positivo en la variante de sustituciones. El instrumento se ajustó para exigir la corrección dentro de su frase (`registraría una camiseta`, `cantidad de cinco unidades`) y rechazar también `sincunidad` sin tilde.

El script `tests/manual_transcription_model.py` permite repetir las pruebas sin modificar proyectos, entrevistas ni requisitos.

## Gemma 3 12B

Descargado mediante Ollama; seleccionado únicamente para la mejora de transcripciones. Los agentes restantes mantienen su modelo anterior.

| Caso | Duración observada | Resultado |
|---|---:|---|
| Fragmento de ropa | 49,6 s | Recuperó `camiseta` y `cinco unidades`; conservó código, precio y negaciones. |
| Clínica | 26,2 s | Corrigió `sitta` a `cita`; conservó el horario y la prohibición de duplicar citas. |
| Taller | 19,2 s | Corrigió `presupueso` a `presupuesto`; conservó la condición de aceptación del cliente. |
| Transcripción completa, bloque grande | 231,4 s | El modelo corrigió palabras, pero el filtro rechazó globalmente el resultado por otros cambios. |
| Transcripción completa, bloques breves y filtrado local | 248,6 s | La propuesta final recuperó `camiseta` y `cinco unidades` sin reemplazar la entrevista almacenada. |

Se sustituyó el rechazo global por comprobaciones de cambios locales. Los cambios que alteran cifras, negaciones o determinados operadores se conservan en su forma original. Las cantidades mal reconocidas se pueden reconstruir como palabras cuando la misma cantidad aparece expresamente en el contexto. Tras observar una reformulación de una condición, se añadió una prueba específica para conservar predicados y comparaciones.

Estas comprobaciones son heurísticas: no garantizan equivalencia semántica completa. Algunas frases ambiguas siguen sin corregirse. Se mantiene la vista previa y la aceptación explícita. Las pruebas no escribieron en la base de datos de proyectos.

Configuración: `TRANSCRIPTION_CORRECTION_MODEL=gemma3:12b`, tiempo máximo de respuesta por bloque de 900 segundos. El tiempo observado depende de la longitud y de la carga del equipo.

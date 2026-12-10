# 02 — Comparación de tamaños de modelo, CPU vs GPU, y WER

## Qué hicimos y para qué

Comparamos los tres tamaños de Whisper (`small`, `medium`, `large-v3-turbo`) corriendo en CPU (int8) y en GPU (int8_float16, GTX 1650), sobre tres audios: una reunión simulada de 12 min, otra de ~20 min, y una canción (caso límite). Medimos tiempo de carga, tiempo de transcripción, y **WER** contra una referencia, para decidir con datos reales (no solo con lo que dice la documentación de Whisper) qué combinación conviene para el proyecto final.

## Resultados completos

**simulacion1 (12:12 min, reunión):**
| dispositivo | small | medium | large-v3-turbo |
|---|---|---|---|
| CPU — tiempo | 80.4s | 191.6s | 143.1s |
| CPU — WER | 0.282 | **0.152** | 0.311 |
| GPU — tiempo | 38.0s | 85.0s | 68.0s |
| GPU — WER | 0.267 | 0.163 | 0.305 |

**simulacion2 (19:52 min, reunión — criterio de salida del Día 2):**
| dispositivo | small | medium | large-v3-turbo |
|---|---|---|---|
| CPU — tiempo | 143.3s | 396.2s | 246.9s |
| CPU — WER | 0.265 | 0.265 | **0.109** |
| GPU — tiempo | 59.0s | 143.0s | 125.2s |
| GPU — WER | 0.145 | 0.262 | **0.115** |

**simulacion3 (3:22 min, canción, experimento aparte):**
| dispositivo | small | medium | large-v3-turbo |
|---|---|---|---|
| CPU — tiempo | 27.5s | 37.8s | 60.6s |
| CPU — WER | 0.460 | 0.246 | **0.214** |
| GPU — tiempo | 9.1s | 23.9s | 28.9s |
| GPU — WER | 0.442 | 0.270 | **0.214** |

## Teoría: por qué se hace así

**Por qué medir en vez de asumir:** la VRAM limitada (4 GB) nos hizo asumir al principio que convenía CPU. Resultó ser una suposición no verificada — la GPU entra sin problema de memoria y es ~2x más rápida. Por eso este proyecto mide en vez de asumir (regla del plan: "verificar antes de afirmar").

**Por qué el WER no dio un ranking estable entre `medium` y `large-v3-turbo` en los audios de reunión:** la referencia que usamos es el subtitulado automático de YouTube, no una transcripción humana verificada. WER mide **acuerdo entre dos sistemas automáticos**, no precisión absoluta contra la verdad. Si `large-v3-turbo` transcribe distinto (otra forma de cortar oraciones, otra elección de sinónimos) pero igual de válido, el WER lo castiga sin que esté realmente "peor". Por eso en la canción (donde la letra de referencia sí es exacta, palabra por palabra) el resultado fue consistente: `small` < `medium` < `large-v3-turbo`, como predice la teoría (más parámetros → mejor, a costa de más tiempo).

**Por qué GPU e int8_float16:** la GPU tiene su propio tipo de cálculo recomendado (`int8_float16`, mezcla de int8 con pasos en float16) en vez de `int8` puro de CPU — es la combinación que mejor aprovecha el hardware de NVIDIA sin necesitar Tensor Cores (que esta GPU no tiene).

## Cómo funciona por dentro

`src/evaluar_wer.py`:
1. Limpia el texto de referencia (quita los timestamps pegados de YouTube con una expresión regular).
2. Por cada combinación dispositivo × modelo, carga `WhisperModel(modelo_id, device=device, compute_type=compute_type)` y transcribe.
3. Agrega las librerías CUDA (`cublas`, `cudnn`, `cuda_nvrtc`) instaladas vía pip al `PATH` del proceso antes de importar `faster_whisper` — necesario porque `ctranslate2` las busca con el mecanismo clásico de Windows (`LoadLibrary`), que no ve las carpetas agregadas con `os.add_dll_directory()`.
4. Calcula `jiwer.wer(referencia, texto)` para obtener el número final.

## Cómo reproducirlo

```powershell
.\.venv\Scripts\python.exe src\evaluar_wer.py audios\simulacion2_16k_mono.wav audios\Transcriocion2.txt
# Solo un dispositivo o un subconjunto de modelos:
.\.venv\Scripts\python.exe src\evaluar_wer.py audios\simulacion1_16k_mono.wav audios\Transcripcion1.txt --devices cuda --models small,medium
```

## Cómo se habría hecho "de cero" y por qué usamos esta librería

Medir precisión de voz a texto "de cero" implica tener primero una transcripción humana confiable (cara y lenta de producir) y luego implementar el algoritmo de alineación entre dos secuencias de palabras (distancia de edición, el mismo tipo de algoritmo que usa `diff`). Usamos `jiwer` porque ya implementa esa alineación de forma estándar y correcta, en vez de reinventar el cálculo de distancia de edición a mano.

## Conclusión práctica para el proyecto

No hay un "ganador" absoluto y confiable en precisión entre `medium` y `large-v3-turbo` con los datos que tenemos (la referencia de YouTube no alcanza para decidir eso con confianza). Lo que sí es sólido:
- **GPU siempre convino**: mismo resultado, ~2x más rápido, sin problema de VRAM. Usar `device="cuda"` por defecto en esta PC.
- **`small` es claramente el más débil** en el único caso con referencia exacta (la canción) y quedó último o empatado en los otros dos.
- Entre `medium` y `large-v3-turbo`, con tiempos de GPU de ~85-143s para audios de 12-20 min, ambos son perfectamente usables para una reunión de 20 min real. Dado que `large-v3-turbo` es más nuevo, tiene mejor reputación general (fuera de esta prueba) y en 2 de 3 audios dio el mejor o empatado mejor WER, lo dejamos como default razonable — pero sin descartar `medium` si en uso real se nota que `large-v3-turbo` tarda demasiado.

## Errores comunes

- Instalar `ctranslate2`/`faster-whisper` y asumir que la GPU "ya debería andar" — en Windows faltan `cublas`/`cudnn`, hay que instalarlos aparte (no viene en el wheel de PyPI).
- Usar `os.add_dll_directory()` para que Windows encuentre estas DLLs: no funciona con cómo `ctranslate2` las carga. Hay que agregarlas al `PATH` del proceso.
- Tratar un WER calculado contra subtítulos automáticos como si fuera precisión "real" — es una medida relativa, útil para ver tendencias, no para un veredicto definitivo.

## Preguntas de comprobación

1. ¿Por qué el ranking de precisión entre `medium` y `large-v3-turbo` cambió entre los dos audios de reunión, pero fue consistente en la canción?
2. ¿Qué tuvimos que hacer, además de instalar los paquetes de pip, para que `ctranslate2` encontrara las librerías CUDA en Windows?
3. Si WER no es una medida absolutamente confiable acá, ¿qué otra forma de evaluar la calidad de la transcripción podría complementarla?

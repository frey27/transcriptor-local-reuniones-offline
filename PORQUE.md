# Por qué hicimos cada cosa, día a día

> Nota: este registro se escribió durante el desarrollo con asistencia de Claude Code. Donde dice "el usuario" se refiere al autor del repositorio (Frey Enciso), quien definió el alcance, probó cada paso y tomó las decisiones.

Esta no es una bitácora de cambios (eso es `BITACORA.md`: comandos, resultados, errores, tiempos). Esta es una bitácora **explicativa**, organizada por día del plan: por cada pieza de software que instalamos o cosa que construimos, qué problema resuelve, qué rol cumple dentro del pipeline completo, y qué va a hacer concretamente en este proyecto. Se añade una sección nueva por cada día, y dentro de cada día, una entrada por cada instalación o decisión importante.

---

# Día 0 — entorno

Sin instalaciones todavía. Solo se revisó qué había disponible en la PC (Python, ffmpeg, GPU, disco) antes de tocar nada — ver `BITACORA.md` para el detalle de esa revisión.

---

# Día 1 — transcripción básica

## ffmpeg

**Qué es:** un programa (no una librería de Python) para leer, convertir y manipular archivos de audio y video. No tiene nada de inteligencia artificial — es procesamiento de señal clásico, determinístico.

**Por qué lo instalamos:** porque faster-whisper espera recibir el audio en un formato específico: 16.000 Hz de frecuencia de muestreo (cuántas veces por segundo se mide la onda de sonido) y un solo canal (mono). Un audio de reunión grabado con Zoom, el celular o una webcam normalmente viene en otra frecuencia (44.100 o 48.000 Hz) y a veces en estéreo (2 canales). Si no lo convertimos, Whisper lo reconvierte él solo por dentro, pero de forma menos predecible y a veces más lenta; nosotros preferimos controlar explícitamente qué le llega al modelo.

**Para qué sirve en este proyecto puntual:** es el primer paso del pipeline. Recibe el archivo de audio original (cualquier formato común: mp3, mp4, wav, m4a) y produce un `.wav` a 16 kHz mono, listo para pasarle a faster-whisper. No entiende nada de lo que se dice, no "sabe" que es una reunión ni qué idioma se habla — solo transforma la onda de sonido de un formato a otro.

**Qué va a hacer en la práctica:**
```
ffmpeg -i audios/reunion.mp4 -ar 16000 -ac 1 audios/reunion_16k_mono.wav
```
`-ar 16000` fija la frecuencia de muestreo, `-ac 1` fuerza un solo canal.

## faster-whisper (y su motor, ctranslate2)

**Qué es:** la librería de Python que carga el modelo Whisper y lo ejecuta para convertir audio en texto. `ctranslate2` es el motor en C++ que hace el cálculo pesado por debajo; `faster-whisper` es la capa en Python que lo usa con la "forma" de Whisper (sabe cómo cortar el audio, qué pesos cargar, cómo decodificar la salida).

**Por qué lo instalamos:** es la pieza central de todo el proyecto (Prioridad 1). Sin esto no hay transcripción. Usamos esta variante y no la librería original `openai-whisper` porque `ctranslate2` reimplementa la inferencia (la ejecución del modelo ya entrenado) de forma mucho más eficiente, tanto en CPU como en GPU.

**Qué rol cumple en el pipeline:** es el segundo paso, justo después de ffmpeg. Recibe el `.wav` a 16 kHz mono y hace el trabajo de reconocimiento de voz propiamente dicho:
1. Corta el audio en ventanas y calcula, para cada una, un **espectrograma** (qué frecuencias de sonido hay en cada instante — la "forma" que el modelo sabe leer, en vez del sonido crudo).
2. Un modelo de red neuronal (arquitectura *transformer*, la misma familia que usan los modelos de lenguaje tipo GPT, pero entrenada para audio) convierte esos espectrogramas en una secuencia de **tokens** (fragmentos de palabras).
3. Decodifica esos tokens eligiendo en cada paso el más probable dado el contexto — no es una lista fija de palabras, es una estimación de probabilidad sobre todo el vocabulario del modelo en cada posición.
4. Devuelve el texto final, con marcas de tiempo de inicio/fin por segmento.

**Qué hacía en la práctica en el Día 1** (ver más abajo la corrección del Día 2):
```python
from faster_whisper import WhisperModel

model = WhisperModel("small", device="cpu", compute_type="int8")
segments, info = model.transcribe("audios/reunion_16k_mono.wav", language="es")
```
- `device="cpu"`: en el Día 1 asumimos (sin verificar todavía) que la GPU de 4 GB no alcanzaba.
- `compute_type="int8"`: **cuantización** — guarda los números internos del modelo con menos precisión (8 bits en vez de 32), lo que lo hace más rápido y liviano en memoria, a cambio de una pérdida de calidad normalmente pequeña.
- La primera vez que se llama a `WhisperModel(...)`, la librería descarga el modelo entrenado desde Hugging Face (paso de red aparte, confirmado antes de hacerlo).

## El modelo Whisper "small" (los pesos descargados)

**Qué es:** no es software, es el resultado de un entrenamiento — un archivo (`model.bin`, ~484 MB) con millones de números (los "pesos" de la red neuronal) que codifican todo lo que el modelo "aprendió" sobre cómo sonidos se corresponden con palabras, en decenas de idiomas. `faster-whisper` es el programa que sabe leer y ejecutar ese archivo; sin el archivo, el programa no tiene nada que ejecutar.

**Por qué descargamos justo este tamaño ("small"):** OpenAI publicó Whisper en varios tamaños (tiny, base, small, medium, large). Más grande generalmente significa más precisión pero más lento y más memoria. Empezamos por `small` porque es liviano y nos sirve como punto de partida medible; en el Día 2 lo comparamos contra `medium` y `large-v3-turbo`.

**Qué rol cumple:** es el "conocimiento" que usa faster-whisper en el paso 2 del pipeline — sin este archivo no hay transcripción posible, por más que ffmpeg y faster-whisper estén instalados.

**Dónde queda:** en la caché de Hugging Face (`~/.cache/huggingface/hub`), no dentro de la carpeta del proyecto. Se descarga una sola vez; las próximas ejecuciones lo reutilizan sin tocar internet.

**Resultado de este día:** primera transcripción real funcionando (audio bilingüe de prueba), con 4 errores notados en palabras raras — ver `docs/01-primera-transcripcion.md`.

---

# Día 2 — comparar tamaños de modelo, CPU vs GPU, WER, VAD, initial_prompt

## Corrección importante: sí hay que usar GPU

En el Día 1 instalamos todo asumiendo CPU, porque la GPU de la PC principal (GTX 1650, 4 GB de VRAM) parecía insuficiente — esa fue una suposición, no algo verificado. En el Día 2 se probó de verdad: **los 3 tamaños de modelo entran sin problema en 4 GB, y la GPU corrió consistentemente ~2x más rápido que la CPU, con la misma calidad.** Desde este día, `device="cuda"` es el default en los scripts del proyecto (ver sección "Resultados" más abajo para los números).

## Los modelos "medium" y "large-v3-turbo"

**Qué son:** dos versiones más grandes del mismo modelo Whisper que ya teníamos en "small" — mismo tipo de red, más parámetros (más "neuronas" y conexiones), entrenadas con más capacidad para capturar matices del habla.

**Por qué los instalamos:** el plan pide comparar tamaños antes de elegir uno para el proyecto final. Un modelo más grande generalmente transcribe mejor (menos errores) pero tarda más y usa más memoria — necesitábamos datos reales de esta PC para decidir si vale la pena el costo.

**Qué rol cumplen:** son alternativas intercambiables en el mismo paso del pipeline (transcripción). Se elige uno pasándole su nombre a `WhisperModel(...)`; no cambia nada más del flujo.

## nvidia-cublas-cu12 y nvidia-cudnn-cu12 (habilitar la GPU)

**Qué son:** dos paquetes de Python que no son código propio, sino que empaquetan **librerías de NVIDIA** (cuBLAS: álgebra lineal acelerada; cuDNN: operaciones de redes neuronales) necesarias para que `ctranslate2` pueda correr cálculos en la GPU.

**Por qué los instalamos:** al intentar usar `device="cuda"`, `ctranslate2` falló porque Windows no encontraba `cublas64_12.dll`. El wheel de `ctranslate2` que bajamos de PyPI no trae estas librerías incluidas (a diferencia de Linux, donde sí vienen empaquetadas). En vez de instalar el CUDA Toolkit completo de NVIDIA (varios GB, instalación a nivel de sistema), instalamos solo estos dos paquetes de pip (~1.25 GB), que es el método que recomienda el propio proyecto `faster-whisper` para Windows.

**Qué rol cumplen:** no transcriben ni participan directamente del pipeline — son infraestructura: le dan a `ctranslate2` las piezas de bajo nivel que necesita para hablarle a la GPU.

**Qué hicieron en la práctica:** incluso instalados, no alcanzaba — Windows seguía sin encontrar las DLLs porque pip las deja dentro de `.venv\Lib\site-packages\nvidia\...\bin`, una carpeta que no está en el `PATH` del sistema. Hubo que agregar esas carpetas al `PATH` del proceso manualmente, al principio de `src/transcribir.py` y `src/evaluar_wer.py`, antes de importar `faster_whisper`. (Se probó primero `os.add_dll_directory()`, que no funcionó porque `ctranslate2` no carga las DLLs por ese mecanismo.)

## jiwer

**Qué es:** una librería que calcula WER (*word error rate*, tasa de error por palabra) — compara dos textos (la transcripción que hizo Whisper y una transcripción de referencia) y cuenta cuántas palabras hubo que insertar, borrar o sustituir para convertir una en la otra, como porcentaje del total de palabras de referencia.

**Por qué la instalamos:** sin una medida numérica, "comparar modelos" sería solo una opinión ("este se ve mejor"). WER da un número objetivo y comparable entre `small`, `medium` y `large-v3-turbo`.

**Qué rol cumple:** no participa del pipeline de producción (no transcribe ni traduce nada) — es una herramienta de evaluación, solo para esta fase de comparación de modelos.

**Qué va a hacer en la práctica:** recibe el texto de referencia (limpio, sin los timestamps pegados de YouTube) y el texto que generó Whisper, y devuelve un número: 0.0 sería "idéntico", 1.0 significa "tantos errores como palabras tiene la referencia" (puede superar 1.0 si Whisper agregó muchas palabras de más).

## Resultados: comparación CPU vs GPU y tamaños de modelo

Se corrieron los 3 tamaños de modelo, en CPU y en GPU, sobre 3 audios: dos reuniones simuladas (12 min y ~20 min, con subtítulos de YouTube como referencia) y una canción (con su letra exacta como referencia, un caso más confiable para medir WER). Detalle completo y metodología en [docs/02-comparacion-modelos.md](docs/02-comparacion-modelos.md).

**Audio 1 — reunión simulada, 12:12 min:**
| dispositivo | small | medium | large-v3-turbo |
|---|---|---|---|
| CPU — tiempo / WER | 80.4s / 0.282 | 191.6s / 0.152 | 143.1s / 0.311 |
| GPU — tiempo / WER | 38.0s / 0.267 | 85.0s / 0.163 | 68.0s / 0.305 |

**Audio 2 — reunión simulada, 19:52 min (criterio de salida del Día 2):**
| dispositivo | small | medium | large-v3-turbo |
|---|---|---|---|
| CPU — tiempo / WER | 143.3s / 0.265 | 396.2s / 0.265 | 246.9s / 0.109 |
| GPU — tiempo / WER | 59.0s / 0.145 | 143.0s / 0.262 | 125.2s / 0.115 |

**Audio 3 — canción, 3:22 min (referencia exacta, no un ASR automático):**
| dispositivo | small | medium | large-v3-turbo |
|---|---|---|---|
| CPU — tiempo / WER | 27.5s / 0.460 | 37.8s / 0.246 | 60.6s / **0.214** |
| GPU — tiempo / WER | 9.1s / 0.442 | 23.9s / 0.270 | 28.9s / **0.214** |

**Qué aprendimos:**
- **GPU ganó siempre en velocidad**, consistentemente ~2x más rápida que CPU, con VRAM de sobra (4 GB alcanzan para los tres tamaños).
- **El WER contra los subtítulos de YouTube (audios 1 y 2) no dio un ranking confiable**: `large-v3-turbo` fue el peor en el audio 1 y el mejor en el audio 2. Es porque esa referencia es otro sistema automático, no un texto humano verificado — mide acuerdo entre dos IAs, no precisión absoluta.
- **En la canción (referencia exacta), el orden fue el esperado por teoría:** `small` peor, `medium` en el medio, `large-v3-turbo` mejor — consistente en CPU y GPU. Es el dato más confiable de los tres para juzgar calidad real.

**Mirando hacia adelante (anotado por el usuario, no implementado todavía):** el objetivo final de este proyecto es correr esto en un servidor, transcribiendo reuniones de 1-2 horas, no en esta PC de prueba. Ahí la prioridad cambia: en un servidor con más cómputo, el tiempo importa menos y lo que más importa es minimizar el WER — podría tener sentido evaluar el modelo `large-v3` completo (no la versión "turbo", recortada para velocidad) para ver si baja el error, algo que acá no se corrió por ser demasiado pesado para esta GPU de 4 GB. Por ahora seguimos probando en local con lo que esta PC puede correr; esta nota queda para cuando se diseñe el despliegue en servidor, no es una tarea pendiente de esta semana.

## VAD e initial_prompt (sin instalar nada nuevo)

**Qué son:** dos parámetros que ya venían incluidos en `faster-whisper`, no paquetes aparte. `vad_filter` activa un modelo chico de detección de voz (Silero VAD, empaquetado adentro) que salta silencios y ruido. `initial_prompt` es un texto de ejemplo que se le da al modelo antes de transcribir, para sesgarlo hacia cierto vocabulario.

**Prueba de VAD** (simulacion1, GPU, large-v3-turbo):
| | segmentos | tiempo | WER |
|---|---|---|---|
| sin VAD | 299 | 69.7s | 0.305 |
| con VAD | 286 | 71.4s | 0.312 |

No mostró efecto claro en este audio (una persona leyendo un guion casi sin pausas) — ni más rápido ni mejor WER. Se espera que ayude más en audios reales con silencios largos (y, como se vio más abajo en el bug de la canción, puede incluso ser contraproducente si es demasiado agresivo).

**Prueba de initial_prompt** (Audio_test del Día 1, modelo small, GPU), con el prompt `"Vocabulario: onomatopeya, hipopotomonstrosesquipedaliofobia, otorrinolaringologia, esternocleidomastoideo."`:

| Sin prompt | Con prompt |
|---|---|
| "o nomatopeia" | **"onomatopeya"** |
| "hipopomonstrosa, esquípera, alofobia" | **"hipopotomonstrosesquipedaliofobia"** |
| "otorriendo la necrología" | **"otorrinolaringología"** |
| "esterocleido mastoideo" | **"esternocleidomastoideo"** |

Las 4 palabras que habían fallado en el Día 1 salieron **perfectas** al incluirlas en el prompt. Se probó también con nombres propios comunes de la reunión (Ezequiel, Pinedo, Nayeli, Rosales) y no hubo cambio — ya salían bien sin ayuda, porque son nombres frecuentes en español.

**Conclusión práctica:** `initial_prompt` ayuda mucho con vocabulario raro/técnico específico, pero no con vocabulario común. Para el proyecto final conviene armar un `initial_prompt` con nombres del equipo y jerga específica de cada reunión, no un texto genérico. Detalle completo en [docs/03-vad-y-prompt.md](docs/03-vad-y-prompt.md).

---

# Día 3 — marcas de tiempo y exportación .srt

## Exportación a .srt

**Qué es:** `.srt` es el formato estándar de subtítulos (número de secuencia, rango de tiempo, texto) — no es algo nuevo que instalamos, es un formato de archivo que armamos nosotros a partir de datos que Whisper ya nos daba.

**Por qué lo hicimos:** desde el Día 1 ya teníamos marcas de tiempo por segmento (inicio/fin), pero solo las guardábamos en un `.txt` con formato propio. `.srt` es el formato que cualquier reproductor de video o editor ya sabe leer, así que lo sumamos como segunda salida sin perder la primera.

**Qué rol cumple:** es el último paso del pipeline de transcripción (antes de la traducción, que es el Día 4) — convierte los segmentos con tiempo que ya calculó Whisper en un archivo `.srt` bien formado.

**Qué cambiamos de paso:** los valores por defecto de `src/transcribir.py` pasaron de `cpu`/`small` a `cuda`/`large-v3-turbo`, siguiendo la conclusión del Día 2 — el script ahora refleja lo que decidimos usar, no lo que asumíamos en el Día 1. Detalle completo en [docs/04-timestamps-srt.md](docs/04-timestamps-srt.md).

## Interfaz local (Gradio) y auditoría de privacidad

**Qué es:** `gradio` es una librería que genera una página web local a partir de una función Python — subís un archivo, se ejecuta una función, se muestra el resultado. No tiene nada que ver con IA en sí misma, es solo la "cara" del proyecto.

**Por qué la instalamos:** para no tener que pedir que corras el script por línea de comandos cada vez — subís el audio en una página y bajás el resultado.

**Por qué hizo falta una auditoría exhaustiva:** el usuario fue explícito — estas son reuniones confidenciales de empresa, una fuga de información podría costar mucho dinero. "Es de código abierto" no es lo mismo que "no manda nada a internet", así que en vez de asumirlo se verificó.

**Qué rol cumple:** es la última pieza del pipeline de transcripción (lo que ve el usuario) — no cambia nada de cómo se procesa el audio, solo cómo se le entrega al usuario el control del proceso.

### Informe de auditoría — fugas de información

**Metodología:** (1) auditoría estática — se leyó el código fuente real instalado en `.venv` (no la documentación pública, que puede estar desactualizada); (2) búsqueda de todas las URLs externas (`https?://...`) en el código de `gradio` para ver qué las dispara; (3) auditoría dinámica — se corrió la app de verdad, se abrió en un navegador, y se capturó el tráfico de red real durante la carga de la página y durante una transcripción completa de punta a punta.

**Hallazgo 1 — Telemetría de Gradio, activada por defecto.** `gradio/analytics.py`:
```python
def analytics_enabled() -> bool:
    return os.getenv("GRADIO_ANALYTICS_ENABLED", "True") == "True"
```
El default es `"True"` — Gradio manda telemetría salvo que se diga explícitamente lo contrario. Hay 6 puntos donde se dispara (inicio, lanzamiento, errores, etc.), todos revisan `analytics_enabled()` antes de mandar nada. **Mitigación:** `GRADIO_ANALYTICS_ENABLED=False` fijado antes de importar `gradio`. Verificado llamando a `analytics_enabled()` directamente: devuelve `False`.

**Hallazgo 1b — el modo offline de Hugging Face no alcanza.** La telemetría de Gradio llama directo a una función interna de `huggingface_hub` (`_send_telemetry_in_thread`) que **se salta** el control normal de `HF_HUB_OFFLINE`/`HF_HUB_DISABLE_TELEMETRY`. Es decir: activar el modo offline de Hugging Face no bloquea la telemetría de Gradio — hace falta el interruptor específico de Gradio. No estaba documentado de forma obvia; se encontró leyendo el código fuente.

**Hallazgo 2 — `version_check()` es código muerto en esta versión.** Existe una función que consultaría `api.gradio.app/pkg-version`, pero no la llama nadie en `gradio` 6.33.0. No es un riesgo activo hoy.

**Hallazgo 3 — `hf-gradio` es solo un cliente CLI.** Dependencia nueva de Gradio 6.x que agrega comandos de terminal (`gradio info`/`gradio predict`) para consultar apps **remotas** (Hugging Face Spaces). No se ejecuta solo; nuestra app no lo usa.

**Hallazgo 4 — Fuentes (Google Fonts), mitigado.** El tema por defecto puede pedir tipografías a `fonts.googleapis.com` si la fuente no está disponible localmente. Se forzó un tema con fuentes de sistema (`Arial`/`Consolas`) para eliminar esa posibilidad.

**Hallazgo 5 — Otras vías de conexión externa de Gradio, no usadas.** `gr.load()` (carga modelos/Spaces remotos), `gr.LoginButton`/OAuth con Hugging Face, `share=True` (túnel público vía gradio.live), `mcp_server=True`. Ninguno se usa en `app.py`. Se desactivaron además `run_history` (guardaría corridas, con opción de conectar un bucket de Hugging Face) y `footer_links` (links al pie hacia gradio.app).

**Hallazgo 6 — Verificación dinámica (la más confiable):**
- `Get-NetTCPConnection` mientras la app corría: el servidor solo escucha en `127.0.0.1:7860`, nunca en `0.0.0.0` (que sería visible desde otras máquinas de la red).
- Se abrió la app en un navegador real: **71 requests de red** durante la carga completa de la interfaz, **las 71 a `127.0.0.1:7860`** — cero dominios externos.
- Se llamó a la API con un audio real (conversión ffmpeg + transcripción Whisper completas) y se monitorearon las conexiones de red del proceso durante el procesamiento: ninguna conexión saliente fuera de `127.0.0.1`.

**Conclusión del informe:** con las mitigaciones aplicadas (`GRADIO_ANALYTICS_ENABLED=False`, `server_name="127.0.0.1"`, `share=False`, `run_history=False`, tema con fuentes de sistema), y verificado tanto por lectura de código como por tráfico de red real, **no se detectó ninguna fuga de información hacia internet** en la interfaz, ni en la carga de la página ni en el procesamiento de audio. Detalle completo, con fragmentos de código citados, en [docs/05-interfaz-y-auditoria.md](docs/05-interfaz-y-auditoria.md).

## Bug encontrado por el usuario: alucinación por repetición

**Qué pasó:** probando la interfaz con la canción, apareció un bucle de "Gracias" repetido ~20 veces cerca del final. Es un fallo conocido de Whisper (alucinación por repetición): en tramos de audio ambiguos (acá, el fade-out musical), el modelo se apoya en el texto que ya generó antes en vez de en el audio, y una palabra repetida se retroalimenta a sí misma.

**Qué se probó:** `vad_filter=True` eliminaba el bucle pero cortaba ~70 segundos de letra real (muy agresivo para audio musical); `condition_on_previous_text=False` eliminó el bucle sin perder audio real.

**Qué se cambió:** `condition_on_previous_text=False` quedó fijo por default en `transcribir()`. `vad_filter` quedó como opción manual (checkbox en la interfaz), no activada por defecto. Detalle completo en [docs/06-hallucination-fix.md](docs/06-hallucination-fix.md).

## Diarización (pyannote) — pendiente de decisión

Todavía no se instaló nada de esto. Si se hace, lo que entra es: `pyannote.audio` (paquete chico) más `torch` como dependencia (~127 MB en Windows, versión CPU — la versión con GPU es mucho más pesada y viene de otro índice). Además, a diferencia de todo lo anterior, requiere que el usuario (no yo) cree una cuenta en Hugging Face, acepte las condiciones de dos modelos "gated" (`pyannote/speaker-diarization-3.1` y `pyannote/segmentation-3.0`), y genere un token de acceso. Por eso quedó como decisión pendiente en vez de avanzar directo — se actualiza esta sección cuando se resuelva.

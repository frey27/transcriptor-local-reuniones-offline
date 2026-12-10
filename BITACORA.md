# Bitácora

> Nota: este registro se escribió durante el desarrollo con asistencia de Claude Code. Donde dice "el usuario" se refiere al autor del repositorio (Frey Enciso), quien definió el alcance, probó cada paso y tomó las decisiones.

Registro de avance del proyecto. Solo se añade al final, nunca se reescribe lo anterior.

Formato por entrada: fecha/hora, objetivo del paso, comandos ejecutados, resultado, errores y cómo se resolvieron, tiempos medidos, qué sigue.

---

## 2026-12-02 — Día 0: setup inicial

**Objetivo:** revisar el entorno disponible y crear la estructura del proyecto, sin instalar nada todavía.

**Comandos ejecutados:**
```powershell
python --version
py --version
winget --version
ffmpeg -version
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
Get-PSDrive C
```

**Resultado:**
- Python 3.11.9 y 3.14.2 instalados. Se usará 3.11 para el `.venv` del proyecto (mejor compatibilidad de wheels con faster-whisper/ctranslate2/pyannote).
- winget disponible (v1.29.380).
- ffmpeg **no** está instalado (pendiente para Día 1, con confirmación previa).
- GPU: NVIDIA GeForce GTX 1650, 4096 MiB VRAM, driver 616.56. Confirma que esta PC trabajará en CPU con cuantización int8 (poca VRAM para modelos medianos/grandes en GPU).
- Disco: ~147 GB libres en C:. Suficiente para los modelos de Whisper (hasta ~3 GB el más grande).
- Carpeta de trabajo `C:\Portafolio\IA-Local` estaba vacía.

**Errores:** ninguno. ffmpeg no encontrado no es un error, es un hallazgo esperado (se instalará en Día 1).

**Tiempos:** comprobación de entorno, sin instalaciones, <1 minuto.

**Conexión a internet:** ninguna todavía. No se descargó nada.

**Qué sigue:** crear estructura de carpetas (`docs/`, `audios/`, `src/`, `salidas/`), `IDEAS.md`, `docs/glosario.md` y `docs/00-plan-y-arquitectura.md`. Luego mostrar plan del Día 1 y esperar confirmación antes de instalar ffmpeg y faster-whisper.

---

## 2026-12-03 — Día 1, paso 1: entorno virtual

**Objetivo:** crear el `.venv` aislado con Python 3.11, sin tocar internet ni instalar paquetes todavía.

**Comandos ejecutados:**
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip --version
```

**Resultado:** `.venv` creado en `transcriptor\.venv` con Python 3.11.9 y pip 24.0.

**Errores:** ninguno.

**Tiempos:** creación del venv, pocos segundos.

**Conexión a internet:** ninguna.

**Qué sigue:** confirmar con el usuario la instalación de ffmpeg (vía winget, descarga ~80-100 MB) antes de continuar.

---

## 2026-12-03 — Día 1, paso 2: instalación de ffmpeg

**Objetivo:** instalar ffmpeg para poder normalizar el audio antes de transcribir.

**Comandos ejecutados:**
```powershell
winget install --id Gyan.FFmpeg -e --accept-source-agreements --accept-package-agreements
# ffmpeg quedó en el PATH, pero la sesión de PowerShell actual no lo recarga solo:
$machinePath = [System.Environment]::GetEnvironmentVariable("Path","Machine")
$userPath = [System.Environment]::GetEnvironmentVariable("Path","User")
$env:Path = $machinePath + ";" + $userPath
ffmpeg -version
```

**Resultado:** FFmpeg 9.1 (full_build, gyan.dev) instalado correctamente. Alias de línea de comandos agregados: `ffmpeg`, `ffplay`, `ffprobe`.

**Errores:** después de instalar, `ffmpeg` no se reconocía en la misma sesión de PowerShell (el instalador avisó "Path environment variable modified; restart your shell to use the new value"). Se resolvió recargando `$env:Path` desde el registro (Machine + User) en la sesión actual, sin necesidad de abrir una terminal nueva.

**Tiempos:** descarga + instalación, bajo 1 minuto.

**Conexión a internet:** sí — descarga del zip `ffmpeg-9.1-full_build.zip` desde `github.com/GyanD/codexffmpeg` (release 9.1), vía winget.

**Qué sigue:** confirmar instalación de `faster-whisper` en el `.venv`.

---

## 2026-12-03 — Día 1, paso 3: instalación de faster-whisper

**Objetivo:** instalar la librería de transcripción dentro del `.venv`.

**Comandos ejecutados:**
```powershell
.\.venv\Scripts\python.exe -m pip install faster-whisper==1.2.1
.\.venv\Scripts\python.exe -m pip freeze
```

**Resultado:** instalado `faster-whisper` 1.2.1 junto con 23 dependencias (la principal: `ctranslate2` 4.9.1). Versiones exactas fijadas en `requirements.txt`.

**Errores:** ninguno.

**Tiempos:** descarga + instalación, ~15 segundos (conexión rápida; el paquete más grande, `av`, pesó 29 MB).

**Conexión a internet:** sí, descarga de los wheels desde PyPI.

**Qué sigue:** confirmar descarga del modelo Whisper (`small`) y conseguir audios de prueba para la primera transcripción.

---

## 2026-12-03 — Día 1, paso 4: descarga del modelo Whisper "small"

**Objetivo:** descargar los pesos del modelo para poder transcribir.

**Comandos ejecutados:**
```python
from huggingface_hub import snapshot_download
snapshot_download('Systran/faster-whisper-small')
```

**Resultado:** modelo descargado en `C:\Users\User\.cache\huggingface\hub\models--Systran--faster-whisper-small\snapshots\536b0662742c02347bc0e980a01041f333bce120` (fuera de la carpeta del proyecto, caché reutilizable por huggingface_hub). 6 archivos, ~486 MB en total (`model.bin` es el grueso, ~484 MB).

**Errores:** no hubo errores, pero dos warnings informativos:
- `huggingface_hub` no puede usar symlinks en este Windows sin Modo de desarrollador activado o permisos de administrador → usa copia completa en vez de symlink (ocupa algo más de disco, no afecta funcionalidad).
- Aviso de "unauthenticated requests" → sin `HF_TOKEN` el límite de descargas es más bajo y algo más lento; no es un problema para un modelo chico como este, se podría revisar si más adelante descargamos varios modelos grandes seguidos.

**Tiempos:** 15.4 segundos (descarga de ~486 MB).

**Conexión a internet:** sí, descarga desde huggingface.co.

**Qué sigue:** conseguir audios de prueba en inglés y español, y hacer la primera transcripción con `src/transcribir.py`.

---

## 2026-12-03 — Día 1, paso 5: primera transcripción real

**Objetivo:** transcribir un audio de prueba propio (mezcla español/inglés) y medir tiempos.

**Comandos ejecutados:**
```powershell
Copy-Item "C:\Users\User\Documents\Grabaciones de sonido\Audio_test.m4a" "audios\Audio_test.m4a"
ffmpeg -y -i "audios\Audio_test.m4a" -ar 16000 -ac 1 "audios\Audio_test_16k_mono.wav"
.\.venv\Scripts\python.exe src\transcribir.py "audios\Audio_test_16k_mono.wav"
```

**Resultado:**
- Audio original: `Audio_test.m4a`, 2:01.92 min, AAC 48 kHz estéreo. Convertido a wav 16 kHz mono (3.8 MB).
- Carga del modelo "small": 1.4s. Transcripción completa: 12.5s (19 segmentos). Es decir, ~14s de proceso para 2 minutos de audio (~8.7x más rápido que tiempo real, en CPU).
- Idioma detectado automáticamente: español, probabilidad 0.99.
- Transcripción guardada en `salidas/Audio_test_16k_mono.txt`.
- Hallazgo notable: aunque la detección de idioma global dio "es", las frases en inglés intercaladas ("no matter what", "I don't care", "come on, let's go", "just do it") se transcribieron correctamente en inglés — el modelo decide el idioma por segmento al decodificar, no solo por la detección inicial.

**Errores de Whisper detectados (2-3 pedidos en el plan):**
1. "onomatopeya" → transcrito como "o nomatopeia" (mal segmentado y con error ortográfico).
2. "hipopotomonstrosesquipedaliofobia" (palabra real, miedo a las palabras largas) → partida y deformada en "hipopomonstrosa, esquiperalofobia".
3. "otorrinolaringólogo" → transcrito como "otorriendo la necrología" (error grave, cambia el significado por completo).

**Tiempos:** detallados arriba.

**Conexión a internet:** ninguna (modelo ya estaba en caché).

**Qué sigue:** documentar en `docs/01-primera-transcripcion.md`. Pendiente: audio de prueba 100% en inglés (el plan original pedía uno en inglés y otro en español; este audio mezcla ambos).

---

## 2026-12-03 — Día 1: verificación del usuario y cierre

**Objetivo:** que el usuario escuche el audio original y confirme si la transcripción fue precisa.

**Resultado (verificación humana, no automática):** confirmado como razonablemente preciso. El inglés intercalado se captó "más o menos" bien. Las palabras raras en español que fallaron son exactamente las 4 que el usuario dijo a propósito para probar el límite del modelo: `hipopotomonstrosesquipedaliofobia`, `onomatopeya`, `otorrinolaringología`, `esternocleidomastoideo`. El usuario notó además que el modelo "se comió" (omitió) algún conector que dijo — pendiente identificar cuál exactamente si hace falta precisión fina.

**Decisión:** se da por cumplido el criterio de "audio de prueba transcrito de forma legible" del Día 1 con un solo audio bilingüe (en vez de dos audios separados en/es) — cubre ambos idiomas a la vez y ya dio timing + errores reales.

**Qué sigue:** el usuario quiere eventualmente probar con un audio real de reunión y detección de hablantes (diarización) — eso es Día 3 (opcional, requiere `pyannote` e internet + aceptar condiciones). Por ahora seguimos el orden del plan: Día 2 (comparar tamaños de modelo, cuantización, VAD, WER).

---

## 2026-12-03 — Día 2, paso 1: material de referencia e instalación de jiwer + modelos

**Objetivo:** preparar la comparación de tamaños de modelo con WER.

**Material aportado por el usuario** (en `audios/`):
- `simulacion1.mp3` (12:12 min) + `Transcripcion1.txt` — reunión simulada con subtítulos automáticos de YouTube como referencia.
- `simulacion2.mp3` (19:52 min) + `Transcriocion2.txt` — ídem, cubre el criterio de salida de audio ~20 min.
- `simulacion3.mp3` (3:22 min) + `simulacion3.txt` — una canción en español con su letra, como caso límite (voz cantada, no hablada).

**Nota metodológica:** los `.txt` de referencia son subtítulos automáticos de YouTube, no transcripción humana verificada. El WER que midamos compara Whisper contra otro sistema automático, no contra un "ground truth" perfecto — sirve para comparar `small` vs `medium` vs `large-v3-turbo` entre sí, no como medida absoluta. Además, esos textos traen timestamps pegados al texto sin espacio (artefacto de copiado desde YouTube) que hay que limpiar con una función antes de calcular WER.

**Comandos ejecutados:**
```powershell
.\.venv\Scripts\python.exe -m pip install jiwer==4.0.0
```
```python
from huggingface_hub import snapshot_download
snapshot_download('Systran/faster-whisper-medium')
snapshot_download('deepdml/faster-whisper-large-v3-turbo-ct2')
```

**Resultado:**
- `jiwer` 4.0.0 instalado (trae `rapidfuzz` como dependencia, para comparación rápida de strings). Versiones fijadas en `requirements.txt`.
- Modelo `medium`: descargado en 44.6s (~1.53 GB).
- Modelo `large-v3-turbo` (repo `deepdml/faster-whisper-large-v3-turbo-ct2`): descargado en 45.8s (~1.62 GB).
- Mismos warnings de siempre (symlinks en Windows, sin HF_TOKEN) — no bloquean nada.

**Tiempos:** instalación de jiwer, segundos. Descarga de ambos modelos, ~90s combinados (~3.1 GB).

**Conexión a internet:** sí, PyPI (jiwer) y Hugging Face (ambos modelos).

**Qué sigue:** escribir el script de limpieza + WER, correr `small`/`medium`/`large-v3-turbo` sobre los 3 audios y comparar.

---

## 2026-12-03 — Día 2, paso 2: primeros resultados (CPU, simulacion1 — 12 min)

**Comando:** `python src\evaluar_wer.py audios\simulacion1_16k_mono.wav audios\Transcripcion1.txt --devices cpu`

**Resultado (CPU, int8):**
| modelo | carga | transcripción | WER |
|---|---|---|---|
| small | 1.1s | 80.4s | 0.282 |
| medium | 1.9s | 191.6s | **0.152** |
| large-v3-turbo | 2.3s | 143.1s | 0.311 |

**Observación:** `medium` dio el mejor WER, mejor incluso que `large-v3-turbo`. Esto puede deberse a que la referencia es el propio subtitulado automático de YouTube (no un ground truth humano): si `large-v3-turbo` transcribe distinto pero igual de válido (otra forma de puntuar, de separar palabras, etc.), eso penaliza el WER sin significar que esté "peor". No sacar conclusiones definitivas todavía — falta ver el patrón en los otros dos audios.

**Nota aparte:** en medio de esto, el usuario preguntó por qué no se usaba la GPU. Se aclaró que CPU fue una decisión explícita del Día 0 por la VRAM limitada (4 GB), pero el usuario corrigió: quiere que se aproveche la GPU donde sea posible, no asumir que 4 GB es insuficiente sin probarlo. Se verificó que los 3 modelos cargan en GPU sin problema de memoria (large-v3-turbo usa ~967 MiB), pero la inferencia falló por falta de `cublas64_12.dll` (CUDA 12). Se decidió instalar `nvidia-cublas-cu12` + `nvidia-cudnn-cu12` vía pip (~1.25 GB) en vez del CUDA Toolkit completo — es el método que recomienda el propio proyecto faster-whisper para Windows. Se encontró una copia de esa DLL dentro de la carpeta de DaVinci Resolve, pero se descartó usarla por depender de una app de terceros.

**Qué sigue:** terminar de instalar las librerías CUDA, repetir la prueba en GPU, y correr la comparación completa (CPU + GPU) sobre `simulacion2` (20 min) y `simulacion3` (canción).

---

## 2026-12-03 — Día 2, paso 3: librerías CUDA y GPU funcionando

**Comandos ejecutados:**
```powershell
.\.venv\Scripts\python.exe -m pip install "nvidia-cublas-cu12==12.9.2.10" "nvidia-cudnn-cu12==9.29.0.40"
```

**Resultado:** instalados `nvidia-cublas-cu12` 12.9.2.10, `nvidia-cudnn-cu12` 9.29.0.40, y `nvidia-cuda-nvrtc-cu12` 12.9.86 (dependencia agregada automáticamente, no pedida explícitamente — 76.4 MB). Versiones fijadas en `requirements.txt`.

**Errores:** después de instalar, seguía el mismo error `cublas64_12.dll is not found`. Causa: pip instala las DLLs dentro de `.venv\Lib\site-packages\nvidia\...\bin`, pero esa carpeta no está en el PATH del proceso, y `ctranslate2` busca la DLL con `LoadLibrary` clásico — probé primero con `os.add_dll_directory()` (no funcionó, ese mecanismo no aplica a cómo ctranslate2 carga la librería) y luego agregando esas carpetas directamente a la variable de entorno `PATH` antes de importar `faster_whisper` — eso sí funcionó. Se dejó ese parche al inicio de `src/transcribir.py` y `src/evaluar_wer.py`.

**Tiempos:** instalación ~2-3 min (1.25 GB + 76 MB). Diagnóstico del PATH, unos minutos de prueba y error.

**Conexión a internet:** sí, PyPI.

**Qué sigue:** correr la comparación en GPU para `simulacion1`, y la comparación completa (CPU + GPU, los 3 tamaños) para `simulacion2` y `simulacion3`.

---

## 2026-12-03 — Día 2, paso 4: GPU vs CPU en simulacion1 (12 min)

**Resultado (GPU, int8_float16):**
| modelo | carga | transcripción | WER |
|---|---|---|---|
| small | 1.2s | 38.0s | 0.267 |
| medium | 2.2s | 85.0s | 0.163 |
| large-v3-turbo | 2.2s | 68.0s | 0.305 |

**Comparación CPU vs GPU:** la GPU corrió en aproximadamente la mitad de tiempo en los tres tamaños (ej: medium 191.6s CPU vs 85.0s GPU). El WER varió levemente entre dispositivos (ej: medium 0.152 CPU vs 0.163 GPU) — diferencia esperable por precisión numérica distinta (`int8` puro en CPU vs `int8_float16` en GPU), no indica que uno sea "más preciso" de forma consistente.

**Qué sigue:** comparación completa (CPU + GPU, 3 tamaños) sobre `simulacion2` (20 min) y `simulacion3` (canción).

---

## 2026-12-03 — Día 2, paso 5: resultados simulacion2 (20 min) — criterio de salida del Día 2

**Comando:** `python src\evaluar_wer.py audios\simulacion2_16k_mono.wav audios\Transcriocion2.txt`

| dispositivo | modelo | carga | transcripción | WER |
|---|---|---|---|---|
| CPU int8 | small | 1.1s | 143.3s | 0.265 |
| CPU int8 | medium | 2.1s | 396.2s | 0.265 |
| CPU int8 | large-v3-turbo | 2.1s | 246.9s | **0.109** |
| GPU int8_float16 | small | 1.0s | 59.0s | 0.145 |
| GPU int8_float16 | medium | 2.2s | 143.0s | 0.262 |
| GPU int8_float16 | large-v3-turbo | 2.4s | 125.2s | **0.115** |

**Observaciones:**
- **Criterio de salida del Día 2 cumplido:** un audio de ~20 min se transcribió de forma legible con los 3 tamaños, sin recortar alcance.
- GPU volvió a ser ~2x más rápida que CPU en los tres tamaños (ej: medium 396.2s CPU vs 143.0s GPU).
- Acá `large-v3-turbo` fue el mejor (WER ~0.11), al revés de lo que pasó en `simulacion1` donde fue el peor. Esto confirma la sospecha anotada antes: el WER contra subtítulos de YouTube no da un ranking estable y confiable entre modelos — varía según el audio. No se puede elegir "el mejor modelo" solo con este dato.
- Anomalía a investigar si hace falta más adelante: `small` dio WER muy distinto entre CPU (0.265) y GPU (0.145) en este audio — más diferencia de la esperable solo por precisión numérica. No se investigó la causa raíz todavía (no es bloqueante para el Día 2).

**Qué sigue:** correr `simulacion3` (la canción) como experimento aparte, y cerrar el Día 2 con una conclusión sobre qué combinación usar en el proyecto final.

---

## 2026-12-03 — Día 2, paso 7: VAD e initial_prompt

**VAD (`vad_filter=True`) sobre simulacion1, GPU, large-v3-turbo:**
- Sin VAD: 299 segmentos, 69.7s, WER 0.305.
- Con VAD: 286 segmentos, 71.4s, WER 0.312.
- **Resultado:** sin efecto claro acá (hasta un poco más lento). Es esperable: este audio es una persona leyendo un guion casi sin pausas largas, así que no hay mucho silencio que VAD pueda aprovechar filtrando. El beneficio de VAD se espera más en grabaciones reales con pausas largas, ruido de fondo entre turnos de habla, etc. — no se puede concluir que "VAD no sirve" solo con este caso.

**initial_prompt sobre Audio_test (Día 1), modelo small, GPU**, con el prompt `"Vocabulario: onomatopeya, hipopotomonstrosesquipedaliofobia, otorrinolaringologia, esternocleidomastoideo."`:
- Sin prompt: `"o nomatopeia, hipopomonstrosa, esquípera, alofobia, otorriendo la necrología, esterocleido mastoideo"` (los 4 errores del Día 1).
- Con prompt: `"onomatopeya, hipopotomonstrosesquipedaliofobia, otorrinolaringología, esternocleidomastoideo"` — **las 4 palabras salieron perfectas.**
- **Resultado:** efecto dramático y claro. También se probó `initial_prompt` con nombres propios de la reunión (`simulacion1`) y no hubo mejora visible — esos nombres (Ezequiel, Pinedo, Nayeli, Rosales) ya salían bien sin ayuda, porque son nombres españoles comunes, bien representados en el entrenamiento de Whisper. La conclusión: `initial_prompt` ayuda mucho con vocabulario raro/técnico específico, pero no hace falta (ni cambia mucho) con vocabulario común.

**Qué sigue:** documentar en `docs/03-vad-y-prompt.md`. Con esto se cierra el alcance completo del Día 2.

---

## 2026-12-03 — Día 3, paso 1: exportación .txt / .srt

**Objetivo:** agregar marcas de tiempo exportables en formato `.srt` (subtítulos), además del `.txt` que ya teníamos.

**Cambios:** `src/transcribir.py` ahora guarda siempre `<nombre>.txt` y `<nombre>.srt`. De paso, se actualizaron los *defaults* del script a `device="cuda"` y `model="large-v3-turbo"`, siguiendo la conclusión del Día 2 (antes el default era `cpu`/`small`, que ya no reflejaba lo que decidimos usar).

**Comando ejecutado:**
```powershell
.\.venv\Scripts\python.exe src\transcribir.py audios\simulacion1_16k_mono.wav --language es
```

**Resultado:** modelo cargado en 2.5s (GPU), transcripción en 70.5s, 299 segmentos. Generó `salidas/simulacion1_16k_mono.txt` y `.srt`. Formato `.srt` verificado manualmente (índice, rango de tiempo `HH:MM:SS,mmm`, texto, línea en blanco) — válido.

**Errores:** ninguno.

**Tiempos:** detallados arriba.

**Conexión a internet:** ninguna (modelo ya en caché).

**Qué sigue:** documentar en `docs/04-timestamps-srt.md`, y preguntar al usuario si seguimos con diarización (pyannote, opcional).

---

## 2026-12-03 — Día 2, paso 6: experimento con canción (simulacion3, 3:22 min)

| dispositivo | modelo | transcripción | WER |
|---|---|---|---|
| CPU | small | 27.5s | 0.460 |
| CPU | medium | 37.8s | 0.246 |
| CPU | large-v3-turbo | 60.6s | **0.214** |
| GPU | small | 9.1s | 0.442 |
| GPU | medium | 23.9s | 0.270 |
| GPU | large-v3-turbo | 28.9s | **0.214** |

**Observación:** acá sí hay un patrón consistente y esperable: `small` < `medium` < `large-v3-turbo` en calidad (WER más bajo = mejor), igual en ambos dispositivos. El WER general es más alto que en los audios de reunión (0.21-0.46 vs 0.11-0.31) — confirma que la voz cantada es más difícil para Whisper que la voz hablada (cambia ritmo, entonación, y hay instrumental de fondo). No es representativo de uso real de reuniones, pero sirvió para ver un caso donde el tamaño del modelo sí hizo una diferencia clara y predecible.

**Qué sigue:** documentar conclusiones del Día 2 en `docs/02-comparacion-modelos.md` y decidir la combinación de tamaño/dispositivo a usar en el proyecto final.

---

## 2026-12-03 — Día 3, paso 2: redefinición de alcance y decisión sobre diarización

**Qué pasó:** al investigar la instalación real de `pyannote.audio` (versión 4.2.0, la más nueva), se encontró que trae ~90 paquetes, incluyendo `pyannoteai-sdk` (cliente del servicio de nube pago de pyannoteAI) y librerías de telemetría (`opentelemetry-*`, `grpcio`) — esto choca directo con la regla de privacidad del proyecto. No se instaló nada.

**Redefinición de alcance (indicada por el usuario):** lo esencial del proyecto es transcripción **con identificación de quién habla** (diarización) — no es opcional, es el núcleo. La traducción EN↔ES sí es opcional y separada. Todo tiene que ser local, sin telemetría, sin fuga de datos (reuniones privadas de empresa).

**Investigación de alternativas:**
- `pyannote.audio==3.3.2` (versión anterior a que agregaran el SDK de nube): ~65 paquetes, sin SDK de nube ni telemetría, ~300 MB. Pero el modelo que usa (`pyannote/speaker-diarization-3.1`) está "gated" — requiere cuenta de Hugging Face, aceptar condiciones y token.
- `pyannote-community/speaker-diarization-community-1` (espejo sin gate del mismo proyecto, modelo más nuevo): se descarga sin cuenta ni token, pero requiere `pyannote.audio>=4.0.0` (la versión con el SDK de nube instalado, aunque no se usaría en el código).
- No existe combinación que dé ambas cosas (cero cuenta y cero SDK de nube instalado) con los modelos disponibles hoy.

**Decisión del usuario:** pausar diarización por ahora (ninguna de las dos opciones), seguir con el resto del proyecto. Queda esta investigación documentada para retomarla más adelante si se decide.

**Qué sigue:** definir próximo paso con el usuario.

---

## 2026-12-03 — Día 3, paso 3: interfaz local (Gradio) + auditoría de privacidad

**Objetivo:** construir una interfaz web local para subir audio y descargar la transcripción, con auditoría exhaustiva de fugas de información (pedida explícitamente por el usuario dado lo confidencial de las reuniones).

**Instalación:** `gradio==6.33.0` y ~33 dependencias (FastAPI, pydantic, pandas, pillow, etc.), ~70-90 MB, sin nada del peso de la investigación de diarización (confirmado con `pip install --dry-run` antes de instalar).

**Auditoría realizada** (detalle completo en `docs/05-interfaz-y-auditoria.md`):
- Lectura del código fuente real de `gradio/analytics.py`: la telemetría está **activada por defecto** (`GRADIO_ANALYTICS_ENABLED` default `"True"`). Mitigado fijando esa variable en `"False"` antes de importar gradio. Verificado llamando a `analytics_enabled()` directamente: devuelve `False`.
- Hallazgo importante: la telemetría de Gradio llama directo a una función interna de `huggingface_hub` que **no respeta** `HF_HUB_OFFLINE`/`HF_HUB_DISABLE_TELEMETRY` — esos interruptores no bastan, hace falta el de Gradio específicamente.
- `version_check()` (pediría versión a `api.gradio.app`) existe en el código pero no la llama nadie en esta versión — no es un riesgo activo.
- `hf-gradio` (dependencia nueva) es solo un cliente CLI para Spaces remotos, no se ejecuta con nuestra app.
- Tema configurado con fuentes de sistema (`Arial`/`Consolas`) para evitar que el navegador pida `fonts.googleapis.com`.
- `server_name="127.0.0.1"`, `share=False`, `run_history=False`, `footer_links=[]` — sin túnel público, sin guardar corridas, sin links a gradio.app.
- **Verificación dinámica:** se abrió la app en un navegador real y se capturaron 71 requests de red durante la carga — las 71 fueron a `127.0.0.1:7860`, cero dominios externos. Se confirmó con `Get-NetTCPConnection` que el servidor solo escucha en loopback. Se llamó a la API con un audio real (ffmpeg + Whisper de punta a punta) y se monitorearon las conexiones del proceso durante el procesamiento: ninguna conexión saliente fuera de `127.0.0.1`.

**Errores encontrados y resueltos:**
- Warning de Gradio 6.0: el parámetro `theme` se movió del constructor `Blocks()` a `launch()` — corregido.
- `FileNotFoundError` al llamar a `ffmpeg` desde `app.py`: el proceso de la app no tenía el PATH de winget cargado (mismo problema que ya habíamos visto con las DLLs de CUDA). Se agregó la ruta de instalación de ffmpeg al `PATH` del proceso al inicio de `app.py`.

**Resultado:** interfaz funcionando en `http://127.0.0.1:7860`, probada de punta a punta con audio real, sin fugas de red detectadas.

**Conexión a internet:** sí, para la instalación de `gradio` (PyPI). Ninguna durante el uso de la app.

**Qué sigue:** a decidir con el usuario.

---

## 2026-12-03 — Día 3, paso 4: bug de alucinación por repetición (encontrado probando la interfaz)

**Qué pasó:** el usuario probó la interfaz con `simulacion3.mp3` (la canción) y encontró que cerca del final la transcripción se trababa repitiendo "Gracias" ~20 veces junto con texto sin sentido.

**Diagnóstico:** se reprodujo el caso directamente con `src/transcribir.py` sobre el mismo audio. Es alucinación por repetición: con `condition_on_previous_text=True` (default de faster-whisper), en tramos de audio ambiguos (acá, el fade-out musical del final) el modelo se apoya en el texto previo en vez del audio, y una palabra repetida se retroalimenta a sí misma.

**Pruebas realizadas:**
- Default: comportamiento no determinístico entre corridas (a veces normal, a veces con el bucle).
- `vad_filter=True`: eliminó el bucle, pero cortó ~70 segundos de letra real (demasiado agresivo para audio musical).
- `condition_on_previous_text=False`: eliminó el bucle sin recortar audio real — 37 segmentos, termina limpio en el segundo 190.

**Fix aplicado:** `condition_on_previous_text=False` como default fijo en `transcribir()` (`src/transcribir.py`). `vad_filter` quedó como opción (checkbox en la interfaz, apagada por defecto) en vez de activarse por defecto, dado que puede recortar audio real.

**Verificación:** se reinició la app y se volvió a probar `simulacion3.mp3` vía la API — 37 líneas, sin repeticiones, termina limpio.

**Tiempos:** diagnóstico y pruebas, ~10 minutos.

**Conexión a internet:** ninguna.

**Qué sigue:** a decidir con el usuario.

# Transcriptor local de reuniones (offline)

Transcriptor de reuniones que corre **100 % en local**: el audio y el texto nunca salen de tu computadora. Pensado para reuniones privadas de una empresa que no deben exponerse a servicios en la nube.

> **English summary:** a fully offline meeting transcriber (Spanish/English) built on `faster-whisper`, with a local Gradio interface and `.txt`/`.srt` export. The network behavior was audited (all 71 requests during a page load went to `127.0.0.1`). Includes a CPU vs GPU benchmark of three Whisper model sizes and a documented fix for a repetition-hallucination bug.

## Qué hace

- Transcribe audio en español e inglés con `faster-whisper` (Whisper sobre CTranslate2), en CPU o GPU.
- Exporta `.txt` con marcas de tiempo y `.srt` (subtítulos).
- Interfaz web local (Gradio) para subir un audio y descargar el resultado, auditada para confirmar que no envía nada a internet ([auditoría](docs/05-interfaz-y-auditoria.md)).

## Arquitectura

```
Audio → ffmpeg (16 kHz mono) → faster-whisper → .txt / .srt → interfaz local (Gradio)
```

Detalle y justificación de cada pieza en [docs/00-plan-y-arquitectura.md](docs/00-plan-y-arquitectura.md).

## Resultados

Comparación de tres tamaños de Whisper en CPU (int8) y GPU (GTX 1650, `int8_float16`), sobre una reunión simulada de 12 min, otra de 20 min y una canción (caso límite). Modelo `large-v3-turbo`:

| Audio | CPU | GPU | WER (CPU / GPU) |
|---|---|---|---|
| Reunión simulada, 12:12 min | 143 s | 68 s | 0.311 / 0.305 |
| Reunión simulada, 19:52 min | 247 s | 125 s | 0.109 / 0.115 |
| Canción, 3:22 min | 61 s | 29 s | 0.214 / 0.214 |

- **La GPU resultó ~2 veces más rápida** que la CPU con el mismo resultado, incluso con solo 4 GB de VRAM. Una suposición inicial (que convenía CPU) se descartó midiendo.
- **Límite de la medición:** en las reuniones, la referencia del WER son subtítulos automáticos de YouTube, así que el WER mide acuerdo entre dos sistemas automáticos, no precisión absoluta. Solo en la canción la referencia es exacta. Análisis completo en [docs/02-comparacion-modelos.md](docs/02-comparacion-modelos.md).
- **Un bug real encontrado y corregido:** alucinación por repetición al final de un audio; se resolvió con `condition_on_previous_text=False` ([docs/06-hallucination-fix.md](docs/06-hallucination-fix.md)).

## Privacidad

Sin telemetría ni servicios en la nube. La única conexión a internet es la descarga inicial de los modelos desde Hugging Face. Se verificó de forma dinámica: durante la carga de la interfaz y una transcripción completa, todas las conexiones fueron a `127.0.0.1`. Un hallazgo de la auditoría: la telemetría de Gradio **no** respeta `HF_HUB_OFFLINE`, por lo que se desactiva con `GRADIO_ANALYTICS_ENABLED=False`.

## Instalación

Requiere Python 3.11 y [ffmpeg](https://www.gyan.dev/ffmpeg/builds/) en el PATH.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Para GPU NVIDIA en Windows hacen falta `nvidia-cublas-cu12` y `nvidia-cudnn-cu12` (ya incluidos en `requirements.txt`). Sin GPU, usa `--device cpu`.

## Uso

```powershell
# Línea de comandos
.\.venv\Scripts\python.exe src\transcribir.py audio.wav --model large-v3-turbo --device cuda

# Interfaz web local
.\.venv\Scripts\python.exe src\app.py
# abrir http://127.0.0.1:7860
```

## Hoja de ruta

Implementado: transcripción, marcas de tiempo, exportación `.srt`, interfaz local, evaluación de WER y auditoría de privacidad.

Pendiente:
- Traducción EN↔ES con un LLM abierto en [Ollama](https://ollama.com), por bloques.
- Diarización (quién habla) con `pyannote`.

## Documentación

Cada paso del desarrollo está explicado en [`docs/`](docs/) con teoría, decisiones y resultados. Un resumen día a día está en [`PORQUE.md`](PORQUE.md) y el registro de comandos y resultados en [`BITACORA.md`](BITACORA.md).

## Cómo se construyó

Proyecto de aprendizaje desarrollado con asistencia de Claude Code: yo definí el alcance, probé cada paso y tomé las decisiones; la documentación detallada quedó registrada en la bitácora.

## Licencia

[MIT](LICENSE)

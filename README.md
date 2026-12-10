# Transcriptor local de reuniones (offline)

Transcriptor de reuniones que corre 100% en local, sin enviar audio ni texto a internet. Proyecto de aprendizaje: cada paso está documentado explicando el *por qué*, no solo el *cómo*.

## Qué hace

- Transcribe audio (español/inglés) a texto con `faster-whisper` (Whisper vía CTranslate2), en CPU o GPU.
- Exporta `.txt` (con marcas de tiempo) y `.srt` (subtítulos).
- Interfaz web local (Gradio) para subir un audio y descargar el resultado — auditada para confirmar que no manda nada a internet (ver [docs/05-interfaz-y-auditoria.md](docs/05-interfaz-y-auditoria.md)).

## Arquitectura

```
Audio → ffmpeg (16 kHz mono) → faster-whisper (transcripción) → .txt / .srt → Gradio (interfaz local)
```

Detalle completo en [docs/00-plan-y-arquitectura.md](docs/00-plan-y-arquitectura.md).

## Instalación

Requiere Python 3.11 y [ffmpeg](https://www.gyan.dev/ffmpeg/builds/) en el PATH.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Para GPU (NVIDIA, Windows) hacen falta además `nvidia-cublas-cu12` y `nvidia-cudnn-cu12` (ya incluidos en `requirements.txt`); sin GPU, correr con `--device cpu`.

## Uso

```powershell
# Línea de comandos
.\.venv\Scripts\python.exe src\transcribir.py audio.wav --model large-v3-turbo --device cuda

# Interfaz web local
.\.venv\Scripts\python.exe src\app.py
# abrir http://127.0.0.1:7860
```

## Documentación

Cada paso del desarrollo quedó documentado en [`docs/`](docs/), con teoría, decisiones y resultados de las pruebas (comparación de modelos, CPU vs GPU, WER, auditoría de privacidad, un bug de alucinación encontrado y corregido). Un resumen explicativo día a día está en [`PORQUE.md`](PORQUE.md); el registro de comandos y resultados en [`BITACORA.md`](BITACORA.md).

## Privacidad

Sin telemetría, sin servicios en la nube. La única conexión a internet es la descarga inicial (una sola vez) de los modelos desde Hugging Face; a partir de ahí, todo el procesamiento es local.

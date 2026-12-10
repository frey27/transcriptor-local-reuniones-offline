"""Interfaz local (Gradio) para transcribir audio. Uso:
    python app.py

Medidas de privacidad (ver docs/05-interfaz-y-auditoria.md para el detalle de la auditoría):
- GRADIO_ANALYTICS_ENABLED=False antes de importar gradio: desactiva TODA la telemetría de
  Gradio (confirmado leyendo gradio/analytics.py: sin esta variable, el default es enviar).
- server_name="127.0.0.1" y share=False: el servidor no escucha fuera de esta máquina y
  nunca se crea un túnel público (gradio.live).
- Tema con fuentes de sistema (no gr.themes.GoogleFont): evita que el navegador pida
  fonts.googleapis.com al cargar la página.
- No se usa gr.load(), gr.LoginButton ni mcp_server=True (son las otras vías de Gradio
  que sí hablan con Hugging Face/internet).
"""
import os
from pathlib import Path

os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"

# winget instala ffmpeg en el PATH de usuario, pero un proceso ya arrancado no lo relee solo.
_FFMPEG_BIN = Path.home() / "AppData/Local/Microsoft/WinGet/Packages" \
    / "Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe/ffmpeg-9.1-full_build/bin"
if _FFMPEG_BIN.exists():
    os.environ["PATH"] = str(_FFMPEG_BIN) + os.pathsep + os.environ.get("PATH", "")

import subprocess
import sys
import tempfile

import gradio as gr

sys.path.insert(0, str(Path(__file__).parent))
from transcribir import MODELOS, transcribir

SALIDAS = Path(__file__).parent.parent / "salidas"

TEMA = gr.themes.Default(
    font=["Arial", "sans-serif"],
    font_mono=["Consolas", "monospace"],
)


def procesar(audio_path: str, modelo: str, idioma: str, device: str, vad: bool):
    if audio_path is None:
        raise gr.Error("Subí un archivo de audio primero.")

    idioma = None if idioma == "detectar" else idioma
    nombre = Path(audio_path).stem

    with tempfile.TemporaryDirectory() as tmp:
        wav_path = str(Path(tmp) / f"{nombre}_16k_mono.wav")
        resultado = subprocess.run(
            ["ffmpeg", "-y", "-i", audio_path, "-ar", "16000", "-ac", "1", wav_path],
            capture_output=True, text=True,
        )
        if resultado.returncode != 0:
            raise gr.Error(f"ffmpeg falló: {resultado.stderr[-500:]}")

        salida_base = str(SALIDAS / nombre)
        txt_path, srt_path = transcribir(wav_path, modelo, idioma, salida_base, device, vad)

    texto = Path(txt_path).read_text(encoding="utf-8")
    return texto, txt_path, srt_path


with gr.Blocks(title="Transcriptor local") as demo:
    gr.Markdown("# Transcriptor local de reuniones\nTodo corre en esta máquina — el audio no sale a internet.")
    with gr.Row():
        audio_in = gr.Audio(sources=["upload"], type="filepath", label="Audio")
        with gr.Column():
            modelo_in = gr.Dropdown(list(MODELOS), value="large-v3-turbo", label="Modelo")
            idioma_in = gr.Dropdown(["detectar", "es", "en"], value="detectar", label="Idioma")
            device_in = gr.Dropdown(["cuda", "cpu"], value="cuda", label="Dispositivo")
            vad_in = gr.Checkbox(
                value=False,
                label="Filtrar silencios (VAD)",
                info="Puede recortar partes reales del audio — probar si aparecen repeticiones raras al final (ver docs/06-hallucination-fix.md)",
            )
    boton = gr.Button("Transcribir", variant="primary")
    texto_out = gr.Textbox(label="Transcripción", lines=15)
    with gr.Row():
        txt_out = gr.File(label="Descargar .txt")
        srt_out = gr.File(label="Descargar .srt")

    boton.click(procesar, [audio_in, modelo_in, idioma_in, device_in, vad_in], [texto_out, txt_out, srt_out])


if __name__ == "__main__":
    demo.launch(
        server_name="127.0.0.1",
        share=False,
        inbrowser=False,
        theme=TEMA,
        run_history=False,
        footer_links=[],
    )

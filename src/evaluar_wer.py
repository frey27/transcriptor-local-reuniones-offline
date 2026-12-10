"""Compara tamaños de modelo de Whisper midiendo WER contra una referencia.
Uso:
    python evaluar_wer.py <audio.wav> <referencia.txt> --models small,medium,large-v3-turbo-ct2

La referencia puede venir en texto plano, o en el formato de subtítulos de YouTube
pegados sin espacio (ej: "0:1212 segundostexto..."), que esta función limpia.
"""
import argparse
import os
import re
import time
from pathlib import Path

# ctranslate2 busca cublas/cudnn con LoadLibrary clásico (no ve os.add_dll_directory),
# así que hay que agregar las carpetas de los paquetes nvidia-*-cu12 al PATH a mano.
_NVIDIA_DLLS = Path(__file__).parent.parent / ".venv" / "Lib" / "site-packages" / "nvidia"
for _sub in ("cublas/bin", "cudnn/bin", "cuda_nvrtc/bin"):
    _p = _NVIDIA_DLLS / _sub
    if _p.exists():
        os.environ["PATH"] = str(_p) + os.pathsep + os.environ["PATH"]

import jiwer
from faster_whisper import WhisperModel

MODELOS = {
    "small": "small",
    "medium": "medium",
    "large-v3-turbo-ct2": "deepdml/faster-whisper-large-v3-turbo-ct2",
}

# Quita prefijos tipo "0:1212 segundos" o "1:061 minuto y 6 segundos" pegados al texto.
PATRON_TIMESTAMP = re.compile(r"\d+:\d+.*?segundos")


def limpiar_referencia(texto: str) -> str:
    texto = PATRON_TIMESTAMP.sub("", texto)
    return " ".join(texto.split())


def transcribir(
    audio_path: str,
    modelo_id: str,
    device: str,
    compute_type: str,
    vad_filter: bool = False,
    initial_prompt: str | None = None,
) -> tuple[str, float, float, int]:
    t0 = time.time()
    model = WhisperModel(modelo_id, device=device, compute_type=compute_type)
    t1 = time.time()
    segments, _ = model.transcribe(
        audio_path, language="es", vad_filter=vad_filter, initial_prompt=initial_prompt
    )
    segments = list(segments)
    texto = " ".join(seg.text.strip() for seg in segments)
    t2 = time.time()
    return texto, t1 - t0, t2 - t1, len(segments)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("audio")
    parser.add_argument("referencia")
    parser.add_argument("--models", default="small,medium,large-v3-turbo-ct2")
    parser.add_argument("--devices", default="cpu,cuda")
    parser.add_argument("--vad", action="store_true", help="activa vad_filter")
    parser.add_argument("--initial-prompt", default=None)
    args = parser.parse_args()

    referencia = limpiar_referencia(Path(args.referencia).read_text(encoding="utf-8"))
    compute_type_por_device = {"cpu": "int8", "cuda": "int8_float16"}

    for device in args.devices.split(","):
        compute_type = compute_type_por_device[device]
        for nombre in args.models.split(","):
            modelo_id = MODELOS[nombre]
            texto, t_carga, t_transcripcion, n_segmentos = transcribir(
                args.audio, modelo_id, device, compute_type, args.vad, args.initial_prompt
            )
            wer = jiwer.wer(referencia, texto)
            print(
                f"{device:4s} {compute_type:12s} {nombre:20s} vad={args.vad!s:5s} "
                f"carga={t_carga:5.1f}s  transcripcion={t_transcripcion:6.1f}s  "
                f"segmentos={n_segmentos:3d}  WER={wer:.3f}"
            )

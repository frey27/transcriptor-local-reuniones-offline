"""Transcribe un audio local con faster-whisper. Uso:
    python transcribir.py <audio.wav> [--model large-v3-turbo] [--language es|en] [--device cuda]

El audio debe venir ya normalizado a 16 kHz mono (ver docs/00-plan-y-arquitectura.md).
Sin --language, Whisper detecta el idioma automáticamente a partir de los primeros ~30s.
Guarda siempre dos archivos: un .txt con marcas de tiempo legibles y un .srt (subtítulos).

Defaults (GPU + large-v3-turbo) según la comparación del Día 2 — ver docs/02-comparacion-modelos.md.
"""
import argparse
import os
import time
from pathlib import Path

# ctranslate2 busca cublas/cudnn con LoadLibrary clásico (no ve os.add_dll_directory),
# así que hay que agregar las carpetas de los paquetes nvidia-*-cu12 al PATH a mano.
_NVIDIA_DLLS = Path(__file__).parent.parent / ".venv" / "Lib" / "site-packages" / "nvidia"
for _sub in ("cublas/bin", "cudnn/bin", "cuda_nvrtc/bin"):
    _p = _NVIDIA_DLLS / _sub
    if _p.exists():
        os.environ["PATH"] = str(_p) + os.pathsep + os.environ["PATH"]

from faster_whisper import WhisperModel

MODELOS = {
    "small": "small",
    "medium": "medium",
    "large-v3-turbo": "deepdml/faster-whisper-large-v3-turbo-ct2",
}


def _srt_timestamp(segundos: float) -> str:
    ms = round(segundos * 1000)
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def escribir_srt(segments: list, salida_path: str) -> None:
    bloques = []
    for i, seg in enumerate(segments, start=1):
        inicio, fin = _srt_timestamp(seg.start), _srt_timestamp(seg.end)
        bloques.append(f"{i}\n{inicio} --> {fin}\n{seg.text.strip()}\n")
    Path(salida_path).write_text("\n".join(bloques), encoding="utf-8")


def transcribir(
    audio_path: str,
    model_size: str,
    language: str | None,
    salida_base: str,
    device: str = "cuda",
    vad_filter: bool = False,
) -> tuple[str, str]:
    compute_type = "int8" if device == "cpu" else "int8_float16"
    modelo_id = MODELOS.get(model_size, model_size)

    t0 = time.time()
    model = WhisperModel(modelo_id, device=device, compute_type=compute_type)
    t1 = time.time()
    print(f"Modelo '{model_size}' cargado en {t1 - t0:.1f}s ({device})")

    # condition_on_previous_text=False: evita que una frase repetida se refuerce a sí misma
    # en tramos de audio ambiguos (silencios, ruido, fade-outs) — ver docs/06-hallucination-fix.md.
    segments, info = model.transcribe(
        audio_path, language=language, vad_filter=vad_filter, condition_on_previous_text=False
    )
    segments = list(segments)
    print(f"Idioma detectado: {info.language} (probabilidad {info.language_probability:.2f})")

    t2 = time.time()
    print(f"Transcripción completa en {t2 - t1:.1f}s ({len(segments)} segmentos)")

    txt_lineas = [f"[{seg.start:7.2f} -> {seg.end:7.2f}] {seg.text.strip()}" for seg in segments]
    Path(salida_base).parent.mkdir(parents=True, exist_ok=True)
    txt_path, srt_path = f"{salida_base}.txt", f"{salida_base}.srt"
    Path(txt_path).write_text("\n".join(txt_lineas), encoding="utf-8")
    escribir_srt(segments, srt_path)
    print(f"Guardado en {txt_path} y {srt_path}")
    return txt_path, srt_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("audio")
    parser.add_argument("--model", default="large-v3-turbo", choices=list(MODELOS))
    parser.add_argument("--language", default=None)
    parser.add_argument("--salida", default=None)
    parser.add_argument("--device", default="cuda", choices=["cpu", "cuda"])
    parser.add_argument("--vad", action="store_true", help="activa vad_filter (puede recortar audio real, ver docs/06)")
    args = parser.parse_args()

    salida = args.salida or f"salidas/{Path(args.audio).stem}"
    transcribir(args.audio, args.model, args.language, salida, args.device, args.vad)

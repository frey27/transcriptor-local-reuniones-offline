# 04 — Marcas de tiempo y exportación .srt

## Qué hicimos y para qué

`faster-whisper` ya devuelve marcas de tiempo por segmento (`seg.start`, `seg.end`) desde el Día 1 — solo las estábamos guardando en un formato propio dentro del `.txt`. Ahora `src/transcribir.py` también genera un archivo `.srt`, el formato estándar de subtítulos, que cualquier reproductor de video (VLC, YouTube, editores) puede leer directamente.

## Teoría: por qué se hace así

Whisper no transcribe el audio entero de una sola vez: lo procesa en **segmentos** (ventanas de tiempo, normalmente de unos segundos cada una, cortadas donde detecta pausas o cambios). Cada segmento ya viene con su tiempo de inicio y fin porque el modelo necesita saber "dónde" está parado en el audio para generar el texto en orden. El formato `.srt` es solo una forma estandarizada de escribir esa misma información (número de secuencia, rango de tiempo, texto), que ya veníamos calculando.

## Cómo funciona por dentro

Formato `.srt`, un bloque por segmento:
```
1
00:00:00,000 --> 00:00:07,200
Muy buenas noches con todos

2
00:00:07,200 --> 00:00:08,500
ustedes. Mi nombre es Edwin
```
`_srt_timestamp()` convierte los segundos (float, ej. `7.2`) al formato `HH:MM:SS,mmm` que exige el estándar `.srt` (horas:minutos:segundos,milisegundos), haciendo la aritmética de división entera en cascada (milisegundos → segundos → minutos → horas).

## Cómo reproducirlo

```powershell
.\.venv\Scripts\python.exe src\transcribir.py audios\mi_audio_16k_mono.wav --language es
# genera salidas/mi_audio_16k_mono.txt y salidas/mi_audio_16k_mono.srt
```

Nota: se actualizaron los valores por defecto del script a `--device cuda --model large-v3-turbo`, siguiendo la conclusión del Día 2. Para forzar CPU (por ejemplo en una máquina sin GPU): `--device cpu --model small`.

## Cómo se habría hecho "de cero"

Sin que Whisper diera marcas de tiempo, habría que alinear manualmente el texto generado contra la forma de onda del audio (un problema de alineación forzada, *forced alignment*, que es un campo de estudio aparte dentro del reconocimiento de voz). Al venir ya resuelto segmento por segmento, solo queda dar formato a un dato que el modelo ya calculó.

## Errores comunes

- Confundir el separador de milisegundos: `.srt` usa **coma** (`00:00:07,200`), no punto, a diferencia de otros formatos de subtítulos (como `.vtt`, que sí usa punto).
- Asumir que cada segmento de Whisper es una "oración completa" — no necesariamente; puede cortar una oración a la mitad si el límite de duración del segmento llega antes.

## Preguntas de comprobación

1. ¿De dónde salen exactamente los tiempos de inicio y fin que terminan en el `.srt` — los calcula una herramienta aparte o ya venían de Whisper?
2. ¿Qué diferencia de formato hay entre `.srt` y `.vtt` en la marca de milisegundos?
3. ¿Por qué cambiamos los valores por defecto del script de `cpu`/`small` a `cuda`/`large-v3-turbo`?

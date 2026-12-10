# 01 — Primera transcripción

## Qué hicimos y para qué

Tomamos un audio de prueba real (`Audio_test.m4a`, ~2 minutos, grabado con micrófono, mezcla de español e inglés), lo normalizamos con ffmpeg y lo transcribimos con `faster-whisper` usando el modelo `small` en CPU. El objetivo era ver el pipeline funcionando de punta a punta por primera vez, medir tiempos reales y detectar errores típicos de Whisper.

## Teoría: por qué se hace así

Whisper detecta el **idioma** de un audio analizando, por defecto, solo los primeros ~30 segundos y se queda con esa decisión para todo el archivo (a menos que se le indique el idioma explícitamente con `language=`). Sin embargo, al decodificar cada segmento, el modelo igual puede "cambiar de registro" palabra por palabra si el contenido lo pide — por eso en nuestra prueba, aunque detectó "español" globalmente, las frases en inglés salieron bien escritas en inglés. Esto es relevante en reuniones reales: si una reunión empieza en español, Whisper tratará el resto como español, aunque haya tramos en otro idioma.

Los errores que vimos (palabras largas o poco comunes mal transcritas) son típicos de cualquier sistema de reconocimiento de voz: el modelo elige, para cada fragmento de sonido, la secuencia de **tokens** más probable según lo que "aprendió" en su entrenamiento. Palabras muy infrecuentes (como "esternocleidomastoideo") tienen baja probabilidad en su vocabulario interno, así que el modelo las reemplaza por algo fonéticamente parecido pero más común.

## Cómo funciona por dentro

En `src/transcribir.py`:
1. `WhisperModel("small", device="cpu", compute_type="int8")` carga los pesos del modelo (una sola vez; tardó 1.4s porque ya estaba en caché local).
2. `model.transcribe(audio_path, language=None)` — con `language=None`, Whisper detecta el idioma automáticamente antes de transcribir. Devuelve un generador de `segments` (cada uno con `start`, `end`, `text`) y un objeto `info` con el idioma detectado y su probabilidad.
3. Se recorre `segments` y se escribe cada uno con sus marcas de tiempo a un `.txt`.

## Cómo reproducirlo

```powershell
# (una sola vez) activar el venv o usar la ruta completa al intérprete
.\.venv\Scripts\python.exe src\transcribir.py "audios\Audio_test_16k_mono.wav"
```

Con audio propio: convertir primero con `ffmpeg -i entrada.ext -ar 16000 -ac 1 salida.wav`, luego pasar `salida.wav` al script.

## Cómo se habría hecho "de cero" y por qué usamos esta librería

Sin faster-whisper, habría que: extraer manualmente el espectrograma del audio (con `librosa` o similar), cargar los pesos entrenados de una red transformer, programar la decodificación token por token con *beam search* (explorar varias secuencias posibles y quedarse con la más probable), y manejar la detección de idioma aparte. Todo eso ya está resuelto dentro de `faster-whisper` — por eso lo usamos en vez de reconstruirlo.

## Errores comunes

- Pasar un audio sin normalizar (estéreo, otra frecuencia) funciona, pero no es la forma recomendada ni la más predecible.
- Asumir que la detección automática de idioma es por segmento: no lo es, es global (primeros ~30s), aunque el modelo puede igual acertar palabras sueltas en otro idioma.
- Palabras muy infrecuentes o inventadas (como ejercicio de trabalenguas) son el peor caso para Whisper — no es representativo de una reunión normal, pero es útil para encontrar el límite del modelo.

## Preguntas de comprobación

1. ¿Por qué Whisper transcribió correctamente frases como "come on, let's go" si detectó que todo el audio era en español?
2. ¿Qué tienen en común los tres errores que encontramos ("onomatopeya", "hipopotomonstrosesquipedaliofobia", "otorrinolaringólogo")?
3. Si quisiéramos forzar que Whisper no intente detectar el idioma y asuma siempre español, ¿qué parámetro de `model.transcribe()` cambiaríamos?

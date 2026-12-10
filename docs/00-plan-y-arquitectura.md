# 00 — Plan y arquitectura

## Qué hicimos y para qué

Definimos la arquitectura completa del transcriptor antes de escribir código, y creamos la estructura de carpetas (`docs/`, `audios/`, `src/`, `salidas/`), `BITACORA.md`, `IDEAS.md` y `docs/glosario.md`. El objetivo es tener claro, antes de instalar nada, qué pieza hace qué y por qué, para no tratar el sistema como una caja negra.

La arquitectura, en orden:

```
Audio (wav/mp3/mp4...)
   │
   ▼
ffmpeg            → normaliza el audio: 16 kHz, mono
   │
   ▼
faster-whisper    → transcribe voz a texto (EN/ES), con marcas de tiempo
   │
   ▼
pyannote (opcional) → identifica quién habla y cuándo (diarización)
   │
   ▼
Ollama + LLM pequeño → traduce el texto por bloques (EN↔ES)
   │
   ▼
archivos .txt / .srt
   │
   ▼
Gradio            → interfaz local para subir audio, elegir idioma, descargar resultado
```

## Teoría: por qué se hace así

- **ffmpeg normaliza el audio** porque Whisper fue entrenado con audio a 16.000 Hz y un solo canal (mono). Si le damos un audio a 44.1 kHz estéreo, igual "funciona" porque internamente se reconvierte, pero hacerlo nosotros explícitamente nos deja controlar el formato, evitar archivos gigantes y entender qué le llega realmente al modelo.
- **faster-whisper es el núcleo** porque es la única pieza que convierte sonido en texto. Es un modelo de reconocimiento de voz: por dentro, corta el audio en ventanas, calcula un **espectrograma** (una representación de qué frecuencias de sonido hay en cada instante, como una "foto" del audio en vez del sonido crudo) y predice, a partir de eso, qué palabras (en realidad **tokens**, fragmentos de palabras) son más probables.
- **Ollama NO transcribe audio.** Ollama es un motor que corre modelos de lenguaje (LLM) de forma local, como si fuera una mini-API de ChatGPT pero en tu PC. Un LLM entiende y genera texto, no sonido — no tiene "oídos". Por eso en este proyecto Ollama entra *después* de Whisper, solo para traducir o corregir el texto que Whisper ya produjo. Son dos modelos distintos para dos tareas distintas (oído vs. lenguaje).
- **pyannote (diarización) es opcional** porque es un problema distinto al de transcribir: no dice "qué se dijo" sino "quién lo dijo y cuándo habló cada uno". Requiere su propio modelo y, la primera vez, aceptar condiciones de uso y descargarlo de internet.
- **Gradio** es solo la cara visible: una página web local (no sale a internet) para no tener que llamar a los scripts por línea de comandos cada vez.

## Cómo funciona por dentro (piezas clave)

- **ffmpeg**: `ffmpeg -i entrada.mp3 -ar 16000 -ac 1 salida.wav` — `-ar 16000` fija la frecuencia de muestreo (16 kHz), `-ac 1` fuerza un solo canal (mono).
- **faster-whisper**: se le pasa la ruta del audio y un tamaño de modelo (`small`, `medium`, `large-v3-turbo`, etc.). Parámetros que más importan:
  - `device="cpu"` o `"cuda"`: dónde corre el cálculo.
  - `compute_type="int8"`: cuantización — reduce la precisión numérica interna para que sea más rápido y use menos memoria, a cambio de algo de exactitud.
  - `initial_prompt`: texto de ejemplo que "orienta" al modelo sobre vocabulario esperado (nombres propios, jerga).
  - VAD (*voice activity detection*): detecta qué partes del audio tienen voz real, para no transcribir silencios.
- **Ollama**: corre como un servicio local (`ollama serve`) y expone una API HTTP en `localhost`. Nuestro script de traducción le manda el texto por bloques (no todo de una vez, para no perder contexto ni calidad) y recibe la traducción.
- **Gradio**: define una función Python (subir audio → llamar a los scripts → devolver texto) y Gradio genera la interfaz web automáticamente a partir de esa función.

## Cómo se habría hecho "de cero" y por qué usamos esta librería

Transcribir voz a texto "de cero" implicaría entrenar o al menos ejecutar manualmente una red neuronal (extraer espectrogramas con una librería de audio como `librosa`, construir o cargar los pesos de un modelo tipo transformer, programar la decodificación de tokens a texto). Es años de trabajo de investigación condensado en un modelo ya entrenado (Whisper). Usamos `faster-whisper` en vez de la librería original `openai-whisper` porque reimplementa la inferencia con CTranslate2, una librería en C++ optimizada que corre notablemente más rápido en CPU y con menos RAM — crítico porque no tenemos GPU con VRAM suficiente en la PC principal.

Para el LLM de traducción, "de cero" sería entrenar un modelo de lenguaje — inviable localmente. Usamos Ollama porque empaqueta modelos ya entrenados y optimizados (cuantizados) y da una API simple, sin depender de servicios en la nube.

## Errores comunes (anticipados)

- Pasar audio estéreo o a otra frecuencia directamente a Whisper sin pasar por ffmpeg: funciona, pero es más lento y menos predecible.
- Elegir un modelo Whisper demasiado grande para la VRAM/RAM disponible: se cuelga o tarda muchísimo. Por eso en la GTX 1650 (4 GB) usaremos CPU + int8.
- Confundir "traducir" con "transcribir": son dos pasos distintos y en este proyecto los hace software distinto (Whisper vs. Ollama).
- Olvidar que pyannote pide aceptar condiciones y descargar modelos la primera vez: si no se hace con internet disponible y de forma consciente, falla.

## Preguntas de comprobación

1. ¿Por qué Ollama no puede transcribir el audio directamente, aunque sea un modelo de IA que corre localmente?
2. ¿Qué dos cosas cambia `ffmpeg -ar 16000 -ac 1` en el audio, y por qué Whisper las necesita?
3. ¿Por qué en la PC principal (GTX 1650, 4 GB VRAM) el plan es usar CPU con `compute_type="int8"` en vez de GPU?

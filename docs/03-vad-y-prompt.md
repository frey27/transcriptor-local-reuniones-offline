# 03 — VAD e initial_prompt

## Qué hicimos y para qué

Probamos dos parámetros de `faster-whisper` que no requieren instalar ni descargar nada (vienen con la librería): `vad_filter` (detección de actividad de voz) e `initial_prompt` (vocabulario esperado). El objetivo era ver si ayudan a mejorar la transcripción antes de pasar al Día 3.

## Teoría: por qué se hace así

**VAD (Voice Activity Detection):** un modelo chico aparte (Silero VAD, incluido dentro de `faster-whisper`) que detecta qué partes del audio tienen voz real y cuáles son silencio o ruido de fondo. Sin VAD, Whisper a veces "alucina" texto durante silencios largos (inventa palabras porque el modelo siempre tiene que generar algo). Con VAD, esos tramos se saltean directamente.

**initial_prompt:** un texto de ejemplo que se le da al modelo *antes* de empezar a transcribir, para "sesgarlo" hacia cierto vocabulario. Internamente, el modelo genera cada palabra basándose en las palabras anteriores (incluyendo el prompt) — si el prompt ya contiene la palabra rara bien escrita, el modelo tiene mucha más probabilidad de repetirla igual cuando la escucha en el audio.

## Resultados

**VAD** (simulacion1, GPU, large-v3-turbo):
| | segmentos | tiempo | WER |
|---|---|---|---|
| sin VAD | 299 | 69.7s | 0.305 |
| con VAD | 286 | 71.4s | 0.312 |

Sin efecto claro en este audio — tiene sentido, es una persona leyendo un guion casi sin pausas. El beneficio esperado de VAD (evitar alucinaciones en silencios largos) no se puso a prueba acá; haría falta un audio con pausas reales para verlo.

**initial_prompt** (Audio_test del Día 1, modelo `small`, GPU), probado con dos prompts distintos:

1. Con el vocabulario técnico raro (`"Vocabulario: onomatopeya, hipopotomonstrosesquipedaliofobia, otorrinolaringologia, esternocleidomastoideo."`):

   | Sin prompt | Con prompt |
   |---|---|
   | "o nomatopeia" | **"onomatopeya"** |
   | "hipopomonstrosa, esquípera, alofobia" | **"hipopotomonstrosesquipedaliofobia"** |
   | "otorriendo la necrología" | **"otorrinolaringología"** |
   | "esterocleido mastoideo" | **"esternocleidomastoideo"** |

   Las 4 palabras que habían fallado en el Día 1 salieron perfectas.

2. Con nombres propios de `simulacion1` (Ezequiel Pinedo, Nayeli, Rosales): sin cambios — ya salían bien sin prompt, porque son nombres comunes en español.

**Conclusión:** `initial_prompt` es muy efectivo para vocabulario técnico o poco frecuente (jerga de la empresa, términos médicos/legales, nombres raros), pero no aporta nada con vocabulario común que el modelo ya reconoce bien. Para el proyecto final, conviene armar un `initial_prompt` con nombres de la empresa/equipo y términos técnicos propios de cada reunión, no un texto genérico.

## Cómo funciona por dentro

```python
model.transcribe(
    audio_path,
    language="es",
    vad_filter=True,                 # activa el filtro de silencios
    initial_prompt="Vocabulario: ...",  # sesga el vocabulario esperado
)
```
Ambos son simples argumentos de `transcribe()`, no cambian nada de la instalación ni de cómo se carga el modelo.

## Cómo reproducirlo

```powershell
.\.venv\Scripts\python.exe src\evaluar_wer.py audios\simulacion1_16k_mono.wav audios\Transcripcion1.txt --devices cuda --models large-v3-turbo-ct2 --vad
```

## Cómo se habría hecho "de cero"

Sin `initial_prompt`, la única forma de "enseñarle" vocabulario nuevo a un modelo ya entrenado sería reentrenarlo (*fine-tuning*) con audios que contengan esas palabras — carísimo y lento. `initial_prompt` logra un efecto parecido, gratis, aprovechando que el modelo ya sabe "seguir el hilo" de lo que viene antes en el texto.

## Errores comunes

- Esperar que `initial_prompt` arregle todo tipo de error: solo ayuda con vocabulario específico que se le pasa explícitamente, no mejora la calidad general del modelo.
- Usar un audio sin pausas reales para medir el efecto de VAD y concluir que "no sirve" — hay que probarlo en un audio con silencios reales para verlo.

## Preguntas de comprobación

1. ¿Por qué `initial_prompt` arregló las palabras técnicas raras pero no cambió nada con los nombres propios comunes?
2. ¿Por qué no se notó ningún efecto de VAD en `simulacion1`?
3. ¿Qué tendría un `initial_prompt` bien armado para una reunión real de tu equipo de trabajo?

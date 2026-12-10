# 06 — Alucinación por repetición (bug encontrado por el usuario)

## Qué hicimos y para qué

Al probar la interfaz, el usuario subió `simulacion3.mp3` (la canción) y encontró que, cerca del final del audio, la transcripción se trababa repitiendo una palabra ("Gracias") decenas de veces, mezclada con texto sin sentido ("CAL Laporta", "Inter Ngustis"). Se diagnosticó la causa y se aplicó una corrección.

## Teoría: por qué pasa esto

Esto se llama **alucinación por repetición**, un fallo conocido de los modelos tipo Whisper. Por defecto, Whisper decide cada palabra nueva mirando no solo el audio, sino también **el texto que ya generó antes** (parámetro `condition_on_previous_text=True`). Esto normalmente ayuda (da coherencia), pero tiene un punto débil: en un tramo de audio ambiguo — silencio, ruido de fondo, un fade-out musical, aplausos — el modelo no tiene una señal de audio clara que seguir, así que termina apoyándose casi exclusivamente en el texto previo. Si en ese momento "cree" haber escuchado algo como "Gracias", esa misma palabra pasa a formar parte del contexto, lo cual hace *más* probable que la repita de nuevo, y así se retroalimenta en un bucle.

## Qué probamos

Sobre el mismo audio (la canción, que termina con una sección repetitiva y después un fade-out):

| Configuración | Segmentos | Último segmento |
|---|---|---|
| Default (`condition_on_previous_text=True`, sin VAD) | 43 | a veces normal, a veces un bloque gigante repetido (no determinístico entre corridas en GPU) |
| `vad_filter=True` | 14 | se corta en el segundo 131 — **perdió ~70 segundos de letra real** |
| `condition_on_previous_text=False` | 37 | termina limpio en el segundo 190, sin repetición |
| `vad_filter=True` + `condition_on_previous_text=False` | 19 | igual de recortado que solo VAD |

**VAD no es la solución acá:** en este audio (canto con instrumental de fondo) fue demasiado agresivo y descartó partes reales de la letra, no solo el ruido del final. Por eso VAD queda como casilla opcional en la interfaz (apagada por defecto), no activada por defecto — puede ayudar en audios con silencios reales, pero hay que probarlo caso por caso, como ya habíamos visto en el Día 2.

**`condition_on_previous_text=False` sí resolvió el problema**, sin recortar el audio. Por eso se dejó como default fijo en `transcribir()`.

## Cómo funciona por dentro

En `src/transcribir.py`:
```python
segments, info = model.transcribe(
    audio_path, language=language, vad_filter=vad_filter, condition_on_previous_text=False
)
```
`condition_on_previous_text=False` le dice al modelo que decida cada segmento nuevo basándose solo en el audio de ese segmento, sin "recordar" el texto que generó justo antes. Se pierde algo de coherencia entre oraciones consecutivas (por ejemplo, mayúsculas después de un punto puede fallar más seguido), pero se gana robustez contra este tipo de bucle.

## Cómo reproducirlo

```powershell
.\.venv\Scripts\python.exe src\transcribir.py audios\simulacion3_16k_mono.wav --model large-v3-turbo --device cuda
# comparar contra forzar VAD:
.\.venv\Scripts\python.exe src\transcribir.py audios\simulacion3_16k_mono.wav --model large-v3-turbo --device cuda --vad
```

## Cómo se habría hecho "de cero"

Sin este parámetro, habría que post-procesar el texto manualmente buscando repeticiones anómalas (por ejemplo, la misma palabra/frase 5+ veces seguidas) y recortarlas a mano — un parche sobre el síntoma, no la causa. `condition_on_previous_text=False` ataca la causa (la retroalimentación del contexto) en vez del síntoma.

## Errores comunes

- Asumir que VAD siempre ayuda con silencios/ruido — en audio musical puede ser demasiado agresivo y cortar voz real.
- Confiar en una sola corrida para diagnosticar: la inferencia en GPU no es 100% determinística corrida a corrida en tramos ambiguos — por eso se probaron varias configuraciones, no una sola.
- No reproducir el bug con el archivo real antes de "arreglarlo a ciegas" — se buscó el audio exacto que usó el usuario (`simulacion3.mp3`) en vez de adivinar con otro archivo.

## Preguntas de comprobación

1. ¿Por qué `condition_on_previous_text=True` puede convertir un error chico en un bucle de repetición?
2. ¿Por qué VAD, que en teoría "ayuda" filtrando silencios, terminó siendo peor en este caso puntual?
3. ¿Por qué la inferencia en GPU no dio el mismo resultado exacto en corridas repetidas del mismo audio?

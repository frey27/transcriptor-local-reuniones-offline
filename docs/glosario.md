# Glosario

Términos nuevos que van apareciendo, explicados en una frase simple cada uno.

- **Whisper**: modelo de reconocimiento de voz (speech-to-text) de OpenAI, aquí lo usamos vía `faster-whisper`, una reimplementación que corre más rápido y con menos memoria en CPU.
- **faster-whisper**: librería que ejecuta modelos Whisper usando CTranslate2, optimizada para CPU/GPU con cuantización (int8, float16).
- **Ollama**: programa que corre modelos de lenguaje (LLM) en tu propia máquina, con una API local. En este proyecto NO transcribe audio, solo traduce/corrige texto.
- **int8 / float16**: formas de guardar los números internos del modelo con menos precisión para que ocupe menos memoria y corra más rápido, a cambio de una pequeña pérdida de calidad.
- **espectrograma**: una "foto" de qué frecuencias de sonido hay en cada instante del audio; es lo que el modelo lee, en vez del sonido crudo.
- **token**: fragmento de palabra (a veces una palabra entera, a veces menos) que el modelo usa como unidad mínima al leer o generar texto.
- **beam search**: técnica de decodificación que explora varias secuencias de palabras posibles en paralelo y se queda con la más probable en conjunto, en vez de elegir la palabra más probable una por una (lo que a veces da peor resultado global).
- **WER (Word Error Rate)**: porcentaje de palabras que hay que insertar, borrar o cambiar para convertir la transcripción del modelo en el texto de referencia. 0.0 = idéntico; más alto = más errores. Solo es confiable si el texto de referencia es realmente correcto.
- **cuantización (int8, float16, int8_float16)**: formas de representar los números del modelo con menos precisión que la original (float32) para que ocupe menos memoria y corra más rápido. `int8_float16` es una mezcla: cálculos en int8 con algunos pasos en float16, típica de GPU.
- **.srt**: formato de archivo de subtítulos (número de línea, rango de tiempo, texto), leíble por reproductores de video y editores.
- **diarización**: identificar *quién* habla en cada momento de un audio (hablante 1, hablante 2...), distinto de transcribir *qué* se dijo.
- **telemetría**: datos de uso (no el contenido en sí) que un programa manda automáticamente a su fabricante — por ejemplo "la app se inició", versión usada, etc. Suele poder desactivarse, pero hay que verificar cómo exactamente.
- **loopback / 127.0.0.1**: la "dirección de la propia máquina" — un servidor que escucha ahí solo es alcanzable desde la misma computadora, nunca desde otra en la red.
- **alucinación (de un modelo)**: cuando el modelo "inventa" contenido que no está realmente en el audio — típicamente en tramos ambiguos (silencio, ruido, fade-outs), a veces como una frase repetida en bucle.
- **condition_on_previous_text**: si el modelo usa el texto que ya generó como parte del contexto para decidir la próxima palabra. Ayuda a la coherencia, pero puede alimentar bucles de repetición en tramos de audio ambiguos.

# 05 — Interfaz local (Gradio) y auditoría de privacidad

## Qué hicimos y para qué

Se construyó `src/app.py`, una interfaz web local (Gradio) para subir un audio, elegir modelo/idioma/dispositivo, y descargar la transcripción en `.txt`/`.srt` — sin pasar por la línea de comandos. Dado que el proyecto maneja reuniones de empresa potencialmente confidenciales, antes de darlo por terminado se hizo una **auditoría exhaustiva de fugas de información**: qué conexiones a internet hace Gradio, cuáles se pueden desactivar, y verificación empírica (no solo leer documentación) de que quedó así.

## Metodología de la auditoría

1. **Auditoría estática:** se leyó el código fuente real instalado en `.venv` (no la documentación pública, que puede estar desactualizada) — específicamente `gradio/analytics.py`, los call-sites de cada función de telemetría en `gradio/blocks.py`, y `huggingface_hub/utils/_telemetry.py`.
2. **Búsqueda de dominios externos:** se buscaron todas las URLs (`https?://...`) en el código Python de `gradio` para ver qué funciones las usan y si se activan por defecto.
3. **Auditoría dinámica (la más confiable):** se corrió la app de verdad, se abrió en un navegador, y se capturó el tráfico de red real durante la carga de la página y durante una transcripción completa de punta a punta (incluyendo conversión con ffmpeg y el modelo de Whisper).

## Hallazgos

### 1. Telemetría de Gradio — activada por defecto, desactivable

`gradio/analytics.py`, función `analytics_enabled()`:
```python
def analytics_enabled() -> bool:
    return os.getenv("GRADIO_ANALYTICS_ENABLED", "True") == "True"
```
**El default es `"True"` — Gradio manda telemetría salvo que se diga explícitamente lo contrario.** Hay 6 puntos donde se dispara (inicio de la app, lanzamiento, errores, uso de componentes custom, etc.), todos verificados en `gradio/blocks.py` y todos revisan `analytics_enabled()` antes de mandar nada. Mitigación: `os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"` al principio de `app.py`, antes de importar `gradio`. Verificado llamando a `analytics_enabled()` directamente después de fijar la variable: devuelve `False`.

**Hallazgo técnico más fino:** la telemetría de Gradio no pasa por el mecanismo normal de `huggingface_hub` (que si tiene activado `HF_HUB_OFFLINE=1` o `HF_HUB_DISABLE_TELEMETRY=1`, no manda nada). Gradio llama directo a una función interna (`_send_telemetry_in_thread`, con guion bajo, "privada") que **se salta ese control**. Es decir: activar el modo offline de Hugging Face **no alcanza** para bloquear la telemetría de Gradio — hace falta específicamente `GRADIO_ANALYTICS_ENABLED=False`. Esto no estaba documentado de forma obvia y solo se encontró leyendo el código fuente.

### 2. `version_check()` — código muerto en esta versión

Existe una función que consulta `api.gradio.app/pkg-version` para avisar si hay una versión más nueva. Se buscó en todo el paquete quién la llama: **nadie, en la versión 6.33.0**. No representa un riesgo activo, pero se documenta por si una versión futura la reactiva.

### 3. `hf-gradio` — solo un cliente CLI, no se ejecuta solo

Es un paquete nuevo (dependencia de Gradio 6.x) que agrega comandos `gradio info`/`gradio predict` para consultar apps de Gradio **remotas** (Hugging Face Spaces). Es una herramienta que el usuario invocaría a mano desde la terminal — nuestra app no la importa ni la usa.

### 4. Fuentes (Google Fonts) — mitigado explícitamente

El tema por defecto de Gradio puede pedir tipografías a `fonts.googleapis.com` si la fuente no está disponible localmente (`gradio/themes/utils/fonts.py`, clase `GoogleFont`). Se forzó un tema con fuentes de sistema (`font=["Arial", "sans-serif"]`) para eliminar esa posibilidad por completo, en vez de confiar en la detección automática.

### 5. Otras vías de conexión externa de Gradio — no usadas, verificado

Se encontraron en el código: `gr.load()` (carga modelos/Spaces de Hugging Face), `gr.LoginButton`/`oauth.py` (login con cuenta de Hugging Face), `tunneling.py`/`share=True` (túnel público vía `gradio.live`), `mcp_server=True` (expone la app como servidor MCP). Ninguno se usa en `app.py`. Se desactivaron explícitamente `run_history` (guardaría corridas, con opción de conectarlas a un bucket de Hugging Face) y `footer_links` (quita los links al pie que apuntan a gradio.app).

### 6. Verificación dinámica — tráfico de red real

- **Servidor:** `netstat`/`Get-NetTCPConnection` mientras la app corría mostró que solo escucha en `127.0.0.1:7860` — nunca en `0.0.0.0` (que sería visible desde otras máquinas de la red). No hubo ningún `share=True` ni túnel.
- **Carga de página:** se abrió la app en un navegador y se capturaron **71 requests de red** durante la carga completa de la interfaz. **Las 71 fueron a `127.0.0.1:7860`** — cero dominios externos (ni `fonts.googleapis.com`, ni `api.gradio.app`, ni `huggingface.co`).
- **Transcripción real de punta a punta:** se llamó a la API de la app con un audio real (conversión ffmpeg + Whisper completos) y se monitorearon las conexiones de red del proceso durante el procesamiento — no se observó ninguna conexión saliente fuera de `127.0.0.1`.

## Cómo funciona por dentro

`app.py` hace tres cosas de privacidad antes de cualquier otra cosa:
1. Fija `GRADIO_ANALYTICS_ENABLED=False` como primera línea ejecutable, antes del `import gradio`.
2. Agrega el `PATH` de `ffmpeg` (instalado por winget) al proceso, igual que se hizo para las DLLs de CUDA — un proceso recién iniciado no relee el `PATH` del sistema automáticamente.
3. Al lanzar (`demo.launch(...)`), fija `server_name="127.0.0.1"`, `share=False`, `run_history=False`, `footer_links=[]`, y el tema con fuentes de sistema.

## Cómo reproducirlo

```powershell
.\.venv\Scripts\python.exe src\app.py
# abrir http://127.0.0.1:7860 en el navegador
```

Para repetir la auditoría de red: abrir la app en un navegador con panel de red, y/o correr `Get-NetTCPConnection -LocalPort 7860` mientras se usa, para confirmar que no aparecen direcciones remotas fuera de `127.0.0.1`.

## Cómo se habría hecho "de cero"

Sin Gradio, habría que escribir un servidor web propio (Flask/FastAPI) más el HTML/JS del formulario de subida de archivos — mucho más control pero mucho más trabajo para un caso de uso simple. La auditoría que hicimos acá es, en cierto sentido, el "costo" de usar una librería de terceros: hay que verificar qué trae por dentro en vez de asumir que por ser de código abierto es automáticamente inofensivo.

## Errores comunes

- Confiar en que `HF_HUB_OFFLINE=1` o `HF_HUB_DISABLE_TELEMETRY=1` alcanza para bloquear toda la telemetría relacionada con Hugging Face — en el caso de Gradio, no es así (ver hallazgo 1).
- Asumir que "de código abierto" significa "sin telemetría" — Gradio es de código abierto y aun así manda telemetría por defecto.
- No verificar el comportamiento real (solo leer documentación): la auditoría dinámica (ver tráfico de red real) es más confiable que solo leer el código, porque confirma que las mitigaciones realmente funcionan en la práctica.

## Preguntas de comprobación

1. ¿Por qué activar `HF_HUB_OFFLINE=1` no es suficiente para bloquear la telemetría de Gradio?
2. ¿Qué diferencia hay entre `server_name="127.0.0.1"` y `server_name="0.0.0.0"` en términos de quién puede acceder a la app?
3. ¿Por qué la verificación con el navegador y `netstat` (auditoría dinámica) es más confiable que solo leer el código fuente (auditoría estática)?

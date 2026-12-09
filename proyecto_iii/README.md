# Proyecto III - Sueño, hábitos nocturnos y clima (solución end-to-end)

Una aplicación web que predice la **deuda de sueño** de una persona a partir de sus hábitos antes de dormir (minutos de móvil, cafeína, ejercicio...) y del clima de ese día, y en la que un **modelo de lenguaje** explica la predicción y responde dudas en un **chatbot**.

Es la continuación del Proyecto II (mismo repo, mismos datos, mismo modelo de scikit-learn y mismo cliente de IA). Aquí se completa el ciclo: **API + web + monitorización + CI + despliegue**.

- **Web:** https://dsia-sueno-web-reydelafe.onrender.com
- **API:** https://dsia-sueno-api-reydelafe.onrender.com (prueba `/health`)

> Render, en el plan gratuito, "duerme" los servicios que no se usan: la primera visita puede tardar alrededor de un minuto.

## Arquitectura

```text
CSV del sueño (Kaggle) + clima real 2025 (API Open-Meteo)
        │  ingesta.py          une las dos fuentes en una tabla
        ▼
  entrenamiento.py             Random Forest de scikit-learn → models/modelo.joblib
        │
        ▼
  procesamiento.py             carga el modelo y predice
        │
        ▼
  cliente_ia.py                Nemotron (NVIDIA) explica la predicción y hace de chatbot · modo mock sin internet
        │
        ▼
  api.py  (Flask + gunicorn)   /health · /predict · /chat · /metrics · /logs · /opciones
        │  HTTP (JSON)
        ▼
  web.py  (Streamlit)          3 pestañas: Predicción · Chatbot · Monitorización
        │
        ▼
  Render                       dos servicios (API y web) descritos en render.yaml
```

La idea principal es que **cada pieza hace una sola cosa** y se comunica con la siguiente por un "contrato":

- La **web no toca el modelo**: todo se lo pide a la API por HTTP (hasta los valores de los desplegables salen de `/opciones`).
- La **API no limpia datos ni entrena**: reutiliza las funciones del Proyecto II.
- El **modelo de lenguaje es un borde sustituible**: por defecto es `mock` (respuesta fija, sin internet ni clave), y con `AI_PROVIDER=nvidia` usa Nemotron. Por eso los tests y el CI funcionan sin claves.

## Estructura

```text
proyecto_iii/
  ingesta.py          lee el CSV del sueño, descarga el clima y une las dos tablas
  entrenamiento.py    entrena el modelo, lo mide y lo guarda
  procesamiento.py    carga el modelo y predice
  cliente_ia.py       explicación y chatbot (mock o NVIDIA)
  pipeline.py         ejecuta ingesta → entrenamiento → inferencia → explicación
  api.py              API Flask (nuevo en el III)
  web.py              interfaz web Streamlit (nuevo en el III)
  tests/              29 tests con pytest
  scripts/smoke_test.sh  comprobación rápida de una API desplegada
  data/  models/      datos y modelo entrenado
  AGENTS.md  opencode.json  .qwen/   contexto y configuración para agentes de IA
  .env.example  .python-version  requirements.txt
  RELEASE.md  AI_USAGE.md
../render.yaml        despliegue en Render (en la raíz del repo)
```

## Instalación (local)

Con [uv](https://docs.astral.sh/uv/):

```bash
cd proyecto_iii
uv venv --python 3.12
source .venv/bin/activate
uv pip install -r requirements.txt
```

O con pip normal: `python3.12 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`.

Para usar el modelo de lenguaje real hace falta una clave gratuita de NVIDIA (https://build.nvidia.com → iniciar sesión → *Get API Key*):

```bash
cp .env.example .env      # y rellenar NVIDIA_API_KEY
```

Sin clave todo funciona igual en modo `mock`.

## Cómo usarlo

Todos los comandos, desde `proyecto_iii/` con el entorno activado.

**1. Entrenar e inferir (el pipeline del Proyecto II):**

```bash
python pipeline.py --sin-descarga      # entrena y predice con la tabla ya guardada
python entrenamiento.py                # solo reentrenar el modelo
```

**2. Arrancar la API** (terminal 1):

```bash
python api.py                          # IA en modo mock
AI_PROVIDER=nvidia python api.py       # IA real con Nemotron (usa la clave del .env)
```

**3. Arrancar la web** (terminal 2) → se abre en http://localhost:8501:

```bash
streamlit run web.py
```

**4. Probar la API a mano:**

```bash
curl http://127.0.0.1:8000/health

curl -X POST http://127.0.0.1:8000/predict -H 'Content-Type: application/json' -d '{
  "age": 29, "gender": "Female", "occupation_type": "Student", "chronotype": "Night Owl",
  "bedtime_phone_minutes": 120, "primary_bedtime_app": "TikTok / Reels",
  "screen_brightness_pct": 60, "blue_light_filter_active": 0,
  "caffeine_post_5pm_mg": 80, "physical_activity_min": 20,
  "ciudad": "Sevilla", "fecha": "2025-07-15"}'

curl -X POST http://127.0.0.1:8000/chat -H 'Content-Type: application/json' -d '{"mensaje": "¿Cómo duermo mejor?"}'
```

## La API

| Ruta | Qué hace | Errores |
| --- | --- | --- |
| `GET /health` | Comprueba modelo, datos e IA. `ok` (200) o `degraded` (503) | — |
| `POST /predict` | Hábitos (y, si quieres, ciudad + día) → predicción, confianza, probabilidades y explicación. Con ciudad y día usa el clima real de ese día y el modelo con clima; sin ellos, el modelo solo con hábitos | 400 si faltan campos, son incorrectos o mandas ciudad sin día (o al revés). Si falla la IA, la predicción llega igual con un `aviso` |
| `POST /chat` | Chatbot sobre el sueño con memoria de la conversación | 400 mensaje vacío · 503 si la IA no responde |
| `GET /metrics` | Peticiones, errores, predicciones por categoría, latencia de la IA y métricas del modelo | — |
| `GET /logs` | Últimas 50 líneas de log | — |
| `GET /opciones` | Valores válidos de los desplegables (salen de los datos) | — |

Cada petición lleva un `request_id` que aparece en la respuesta y en los logs, junto con la latencia de la IA (`latency_ms`).

## La web

- **🔮 Predicción** (línea de producto): formulario en tres tarjetas → predicción, confianza, gráfico de probabilidades, explicación del modelo de lenguaje y la respuesta JSON completa de la API (evidencia de que la web usa el backend real). El clima es **opcional**: con el interruptor "Añadir el clima de un día concreto" aparecen la ciudad y el día; si no, se predice solo con los hábitos.
- Al abrirla, la web **despierta la API** si estaba dormida (plan gratuito de Render) y espera a que conteste antes de enseñar el formulario.
- **💬 Chatbot**: conversación con Nemotron sobre hábitos de sueño (sin diagnósticos médicos).
- **🩺 Monitorización** (línea de operación): estado de `/health`, métricas del servicio y del modelo y últimos logs.

## Datos

- **Sueño:** [Sleep Debt and Screen Time: Late Night Phone Habits](https://www.kaggle.com/datasets/samartalwar/sleep-debt-and-screen-time-late-night-phone-habits) (Kaggle, samartalwar), licencia CC BY-SA 4.0. 8.500 personas, 18 columnas.
- **Clima:** API histórica de [Open-Meteo](https://open-meteo.com/) (gratis, sin clave), clima diario de 2025 en Madrid, Barcelona, Sevilla, Las Palmas de Gran Canaria y Santa Cruz de Tenerife.
- **Aviso:** el dataset no dice dónde ni cuándo se midió a cada persona, así que la ciudad y la fecha se asignan al azar (con semilla fija). El clima es real, pero la unión es sintética: **no se puede sacar ninguna conclusión sobre si el clima afecta al sueño**. Por eso en la web el clima es opcional: si el usuario no lo pide, se usa el modelo solo con hábitos.

## Modelo de scikit-learn

- Predice `sleep_debt_category`: Optimal Recovery, Mild Deficit, Moderate Debt o Severe Sleep Debt.
- Usa 10 hábitos de antes de dormir + 9 variables de clima. Las horas dormidas se dejan fuera porque la categoría se calcula con ellas (fuga de información).
- Random Forest dentro de un `Pipeline` (one-hot para las columnas de texto). Reparto 70 % train, 15 % validación y 15 % test, estratificado.
- En test: **accuracy 68,4 %** y **F1 macro 0,57**, frente al 52,5 % de decir siempre la categoría más común. El clima no mejora la predicción, como se esperaba al ser una unión sintética.
- **Modelo sin clima** (`models/modelo_sin_clima.joblib`): el mismo Random Forest solo con los 10 hábitos. En test: **accuracy 69,8 %** y **F1 macro 0,61**. Es el que usa la web cuando no se elige ciudad ni día.
- `scikit-learn` va fijado a la versión 1.9.1 en `requirements.txt`, que es con la que se guardaron los modelos.

## Modelo de lenguaje

- **Proveedor:** NVIDIA build (https://build.nvidia.com), cuenta gratuita de desarrollador.
- **Modelo:** `nvidia/nemotron-3.5-super-vl-120b-a12b`, sin modo "thinking" (respuestas cortas).
- **Usos:** explicar en 3 frases la predicción con un consejo, y responder en el chatbot.
- **Por qué no Hugging Face:** la cuenta gratuita no tiene créditos y la API devuelve 402. El profesor recomendó NVIDIA. El código de Hugging Face sigue comentado en `cliente_ia.py`.

## Tests e integración continua

```bash
pytest -q          # 29 passed, sin red ni claves (la IA va en mock)
```

- 17 tests del Proyecto II (ingesta, modelo, cliente IA, pipeline) + 12 de la API: camino feliz con y sin clima, errores 400, IA caída (503 en el chat y predicción sin explicación en `/predict`), health degradado y métricas.
- GitHub Actions (`.github/workflows/ci.yml`) los ejecuta en cada push y en cada pull request.

## Despliegue (Render)

El despliegue está descrito como código en `render.yaml` (raíz del repo): dos servicios gratuitos, `dsia-sueno-api-reydelafe` (API) y `dsia-sueno-web-reydelafe` (web).

1. **Build.** Render instala `requirements.txt` y reentrena el modelo (`python entrenamiento.py`, unos segundos) para que coincida con su versión de scikit-learn. Python 3.12 (`PYTHON_VERSION`).
2. **Variables de entorno.** API: `AI_PROVIDER=nvidia`, `LOG_LEVEL=INFO` y `NVIDIA_API_KEY` (secreto, se introduce en el panel de Render y nunca en el repo). Web: `API_URL` con la URL pública de la API.
3. **Start.** API: `gunicorn api:app --bind 0.0.0.0:$PORT --workers 1 --timeout 120` · Web: `streamlit run web.py --server.port $PORT --server.address 0.0.0.0 --server.headless true`.
4. **Health check y smoke.** Render vigila `/health`. Tras cada despliegue: `bash scripts/smoke_test.sh https://dsia-sueno-api-reydelafe.onrender.com` → `OK`.
5. **Rollback.** En el panel de Render → *Events* → elegir el despliegue anterior → *Rollback*. O `git revert` del commit en `main` (Render redespliega solo).

Para crearlo desde cero: Render → **New → Blueprint** → elegir este repo → rellenar `NVIDIA_API_KEY` → *Apply*.

## Versión y uso de IA

- Versión final `v1.0.0` (antes, release candidate `v0.9.0-rc1`): ver `RELEASE.md`.
- Uso de IA en el desarrollo y en el producto: ver `AI_USAGE.md`.

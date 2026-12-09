# Uso de IA

En este proyecto la IA aparece de dos formas distintas:

1. **Como herramienta para desarrollar** (asistentes que ayudan a escribir el código).
2. **Como parte del producto** (el modelo de lenguaje que explica la predicción y hace de chatbot).

## 1. IA para desarrollar

### Reparto del trabajo

- **Asistente principal:** Claude (Anthropic), trabajando sobre mi repo en una rama propia (`practica/proyecto-iii`).
- **Qué hizo Claude:** escribió el código (API, web, tests, CI, configuración de despliegue) y la documentación, siempre paso a paso y explicándome antes cada pieza y por qué se hacía así.
- **Qué hice yo:**
  - **Planteamiento y decisiones de diseño:** la arquitectura a partir del esquema del profesor (ingesta → modelo → IA → API → web → despliegue); carpeta propia para el III sin tocar el II; Streamlit para la web (descarté Dash y Flask + HTML); despliegue real en Render en vez de dejarlo solo en local; un entorno virtual propio del proyecto creado con `uv`.
  - **Diseño de la interfaz:** fui revisando la web en mi navegador y pedí los cambios: botón de predecir más grande y centrado, campos agrupados en tarjetas del mismo tamaño y con más espacio, interruptor del filtro de luz azul más visible y nombres más claros en el desplegable de apps (WhatsApp/iMessage, Netflix/HBO, lectura digital), sin cambiar los valores que recibe el modelo.
  - **Comprobación:** ejecuté en mi Mac la API con Nemotron real y la web, probé predicciones y el chatbot y revisé las respuestas.
  - **Control del repositorio:** revisé y aprobé cada commit antes de hacerlo.
  - **Cuentas y claves:** cuenta de NVIDIA y de Render; la clave solo está en `.env` y en el panel de Render, nunca en el repo.

### Registro por tareas

#### 2026-11-29 — API con Flask
- **Herramienta:** Claude · **Objetivo:** convertir el pipeline del Proyecto II en un servicio (`/health`, `/predict`, `/chat`, `/metrics`, `/logs`, `/opciones`).
- **Decisiones:** reutilizar `procesamiento.predecir` y `cliente_ia` sin duplicar lógica; IA en `mock` por defecto (`AI_PROVIDER`); si la IA falla, `/predict` devuelve la predicción con un aviso y `/chat` responde 503; `request_id` y `latency_ms` en los logs.
- **Cambiado tras revisar:** la lectura de las métricas del modelo pasó de `pd.read_json` a `json.load`, más simple.
- **Verificación:** prueba con `curl` de cada ruta y casos de error; `pytest -q` → 27 passed. Commit `926a7c2`.

#### 2026-11-29 — Integración continua
- **Herramienta:** Claude · **Objetivo:** que GitHub Actions ejecute también los tests del Proyecto III (hasta ahora solo E3 y Proyecto I).
- **Verificación:** paso nuevo en `ci.yml` con `AI_PROVIDER=mock`. Commit `b9af694`.

#### 2026-11-30 — Interfaz web con Streamlit
- **Herramienta:** Claude · **Objetivo:** web con tres pestañas (Predicción, Chatbot, Monitorización) que solo habla con la API.
- **Iteraciones pedidas por mí:** cuatro rondas de ajustes de diseño (ver arriba).
- **Verificación:** pruebas automáticas con `streamlit.testing` contra la API y prueba manual en mi navegador con Nemotron real. Commit `1286a8e`.

#### 2026-11-30 — Contexto para agentes y entorno open source (E6)
- **Herramienta:** Claude · **Objetivo:** `AGENTS.md` (plantilla del profesor), `opencode.json` y `.qwen/settings.json` para usar agentes open source con Nemotron.
- **Corregido al revisar:** `AGENTS.md` mencionaba el prefijo de las claves de NVIDIA como ejemplo; se quitó para que la comprobación de claves del profesor (un `git grep` de ese prefijo) salga limpia.
- **Prueba con OpenCode + Nemotron (la hice yo en mi Mac):** con la pregunta del E6 ("Lee AGENTS.md. Dime en 5 líneas qué hace este repo, cómo se ejecutan los tests y qué ficheros no debes tocar. No edites nada.") respondió en 3,6 s citando ficheros reales (`pytest -q` en `proyecto_iii/`, `api.py`, `web.py`, `.env`, `data/`, `models/`) y no editó nada. Elegí OpenCode, el recomendado en clase. Qwen Code y Aider quedan configurados como alternativas.
- **Incidencia de instalación:** `npm i -g opencode-ai` falló porque no tengo Node.js; lo instalé con el instalador oficial (`curl -fsSL https://opencode.ai/install | bash`), que no lo necesita.

#### 2026-11-30 — Preparación para producción
- **Herramienta:** Claude · **Objetivo:** `render.yaml` con los dos servicios, `scripts/smoke_test.sh`, `.env.example` completo, `.python-version` y README con instrucciones de despliegue y rollback.
- **Decisión:** el modelo se reentrena en el build de Render para que coincida con su versión de scikit-learn (el `.joblib` guardado se hizo con la 1.9.1).
- **Verificación:** smoke test → `OK` contra la API en local.

#### 2026-12-09 — Versión final (v1.0.0)
- **Herramienta:** Claude · **Objetivo:** dejar el proyecto listo para la entrega.
- **Lo que pedí yo:** tras la exposición vi dos cosas que quería cambiar. La primera, que la web fallaba si la API de Render estaba dormida (me pasó a mí probándola). La segunda, que obligar a meter ciudad y fecha no tenía sentido para alguien que quiere su predicción de verdad, porque el clima es sintético y no ayuda.
- **Cambios:** la web espera a que la API despierte y ya no se queda guardado el error; el clima pasa a ser opcional (si no se elige, se usa un modelo solo con hábitos, que además acierta algo más: 69,8 % frente a 68,4 % en test); `scikit-learn` fijado a 1.9.1 para que los modelos guardados se carguen igual en todas partes.
- **Verificación:** `pytest -q` → 29 passed; prueba de la web con y sin clima y con la API apagada y encendida.

## 2. IA dentro del producto

- **Proveedor:** NVIDIA build (https://build.nvidia.com), cuenta gratuita de desarrollador.
- **Modelo:** `nvidia/nemotron-3.5-super-vl-120b-a12b` (sin modo *thinking*).
- **Para qué:**
  - explicar en tres frases la predicción del modelo de scikit-learn con un consejo práctico;
  - responder en el chatbot dudas sobre hábitos de sueño, sin diagnósticos médicos.
- **Qué acepto de su respuesta:** se muestra tal cual al usuario. No cambia la predicción ni toma ninguna decisión.
- **En los tests y en el CI:** siempre `mock`, sin internet ni clave.
- **Hugging Face:** fue la primera opción en el Proyecto II, pero la cuenta gratuita no tiene créditos (error 402). Por recomendación del profesor se usa NVIDIA. El código queda comentado en `cliente_ia.py`.

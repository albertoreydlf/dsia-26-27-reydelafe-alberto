# Release v1.0.0 (versión final)

**Fecha:** 9 de diciembre de 2026 · **Rama:** `main` · **Proyecto:** `proyecto_iii/`

## Qué incluye

- API Flask (`/health`, `/predict`, `/chat`, `/metrics`, `/logs`, `/opciones`) con validación, errores claros y `request_id`.
- Web Streamlit con predicción, chatbot (Nemotron) y monitorización.
- 29 tests con pytest y CI en GitHub Actions.
- Despliegue en Render con `render.yaml` (API + web) y smoke test.

## Cambios desde v0.9.0-rc1

- **Clima opcional.** Si no se eligen ciudad y día, la API usa un modelo solo con hábitos (`modelo_sin_clima.joblib`), que en test acierta un 69,8 % (F1 0,61) frente al 68,4 % del modelo con clima.
- **La web despierta la API.** Al abrirla espera a que la API de Render conteste, y un fallo de conexión ya no se queda guardado en la caché.
- `scikit-learn` fijado a 1.9.1, la versión con la que se guardaron los modelos.
- 2 tests nuevos (predicción sin clima y ciudad sin fecha) y un paso más en el smoke test.

## Problemas conocidos

- **Arranque en frío:** en el plan gratuito de Render los servicios se duermen; la primera visita puede tardar alrededor de un minuto (la web lo avisa).
- **Métricas y logs en memoria:** se reinician al reiniciar la API. No hay base de datos.
- **Unión sintética del clima:** la ciudad y la fecha de cada persona son inventadas, así que el clima no aporta poder predictivo.
- **Cuenta de prueba de NVIDIA:** tiene límite de uso. Si se agota, `/predict` sigue funcionando sin explicación y `/chat` devuelve 503.
- **El modelo falla más con los casos graves** (Severe Sleep Debt), que a menudo confunde con Moderate Debt.

## Mejoras pendientes

- Pasar la API de Flask a FastAPI.
- Guardar métricas y logs en una base de datos.
- Mejorar la detección de la deuda severa.

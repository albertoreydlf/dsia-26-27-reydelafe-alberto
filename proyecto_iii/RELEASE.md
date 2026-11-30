# Release v0.9.0-rc1 (release candidate)

**Fecha:** 30 de noviembre de 2026 · **Rama:** `main` · **Proyecto:** `proyecto_iii/`

## Qué incluye

- API Flask (`/health`, `/predict`, `/chat`, `/metrics`, `/logs`, `/opciones`) con validación, errores claros y `request_id`.
- Web Streamlit con predicción, chatbot (Nemotron) y monitorización.
- 27 tests con pytest y CI en GitHub Actions.
- Despliegue en Render con `render.yaml` (API + web) y smoke test.

## Problemas conocidos

- **Arranque en frío:** en el plan gratuito de Render los servicios se duermen; la primera petición puede tardar ~1 minuto.
- **Métricas y logs en memoria:** se reinician al reiniciar la API. No hay base de datos (suficiente para monitorizar una demo).
- **Unión sintética del clima:** la ciudad y la fecha de cada persona del dataset son inventadas, así que el clima no aporta poder predictivo.
- **Cuenta de prueba de NVIDIA:** tiene límite de uso. Si se agota, `/predict` sigue funcionando sin explicación y `/chat` devuelve 503.
- **El modelo falla más con los casos graves** (Severe Sleep Debt), que a menudo confunde con Moderate Debt.

## Guion de la demo (5-7 minutos)

1. **Problema (30 s):** lo que hacemos antes de dormir afecta a cómo descansamos.
2. **Solución (30 s):** web que predice tu deuda de sueño y te lo explica.
3. **Arquitectura (1,5 min):** el pipeline de capas (datos → modelo → IA → API → web → Render).
4. **Demo (2,5 min):**
   - Predicción: rellenar el formulario → resultado + explicación de Nemotron → abrir el JSON de la API.
   - Chatbot: una pregunta y otra que dependa de la primera (memoria).
   - Monitorización: `/health` en verde, métricas que han subido con la demo y logs con el `request_id`.
5. **Calidad (1 min):** tests, CI en verde, mock, errores controlados.
6. **Uso de IA (30 s):** Claude para programar, OpenCode + Nemotron como entorno open source, Nemotron dentro del producto.

# AGENTS.md — contexto para asistentes de IA

Proyecto III de DSIA: predice la deuda de sueño de una persona (Random Forest de scikit-learn)
a partir de sus hábitos antes de dormir y del clima del día, y un modelo de lenguaje
(Nemotron en build.nvidia.com) explica la predicción y hace de chatbot.

## Stack
- Python 3.12 · pandas · scikit-learn · Flask + gunicorn (API) · Streamlit (web) · pytest
- Modelo de lenguaje: `nvidia/nemotron-3.5-super-vl-120b-a12b` vía `https://integrate.api.nvidia.com/v1`

## Capas (cada fichero una responsabilidad)
- `ingesta.py`: lee el CSV del sueño, descarga el clima de Open-Meteo y los une.
- `entrenamiento.py`: entrena, evalúa y guarda el modelo (`models/modelo.joblib`).
- `procesamiento.py`: carga el modelo y predice (funciones puras, sin red).
- `cliente_ia.py`: borde IA. Modo `mock` (por defecto) o `nvidia`.
- `api.py`: API Flask (`/health`, `/predict`, `/chat`, `/metrics`, `/logs`, `/opciones`).
- `web.py`: interfaz Streamlit. Solo habla con la API por HTTP.
- `pipeline.py`: ejecuta ingesta → entrenamiento → inferencia → explicación.

## Cómo se ejecuta
- Tests: `pytest -q` (dentro de `proyecto_iii/`, sin red ni claves: la IA va en mock).
- API: `python api.py` (puerto 8000) · Web: `streamlit run web.py`.

## Reglas
- Nunca leer, mostrar ni escribir `.env` ni ninguna clave de API.
- No cambiar el contrato de `/predict` ni de `/chat` sin avisar.
- No añadir dependencias sin preguntar.
- No tocar `data/` ni `models/` salvo que se pida.
- Cambios pequeños y con tests; código sencillo, comentarios cortos sin tildes.

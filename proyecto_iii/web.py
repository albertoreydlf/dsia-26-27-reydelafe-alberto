"""Interfaz web del Proyecto III (Streamlit). No toca el modelo: todo se lo pide a la API por HTTP."""

import os
from datetime import date

import pandas as pd
import requests
import streamlit as st

# donde esta la API. En local es la de por defecto, en Render se cambia con la variable API_URL
API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")
# en Render la API puede estar "dormida" y tardar en despertar, por eso damos margen
TIMEOUT = 90

# nombres en castellano para ensenar las categorias del dataset
CATEGORIAS = {
    "Optimal Recovery": "Descanso óptimo",
    "Mild Deficit": "Déficit leve",
    "Moderate Debt": "Deuda moderada",
    "Severe Sleep Debt": "Deuda severa",
}

# textos mas claros para el desplegable de apps. OJO: solo cambia lo que se ve,
# a la API se le sigue mandando el valor original del dataset, que es el que conoce el modelo
NOMBRES_APPS = {
    "Messaging / Chat": "Messaging / Chat (WhatsApp, iMessage...)",
    "News / Reading": "News / Reading (prensa y lectura digital)",
    "Streaming (Netflix/Hulu)": "Streaming (Netflix, HBO...)",
}


def llamar_api(metodo, ruta, json=None):
    """Hace la peticion a la API y devuelve (codigo, cuerpo). Si no hay conexion devuelve (None, mensaje)."""
    try:
        respuesta = requests.request(metodo, f"{API_URL}{ruta}", json=json, timeout=TIMEOUT)
        return respuesta.status_code, respuesta.json()
    except requests.RequestException as error:
        return None, {"error": f"No se puede conectar con la API en {API_URL} ({error})"}


@st.cache_data(ttl=600)
def obtener_opciones():
    """Los valores de los desplegables se los pedimos a la API (salen de los datos reales)."""
    codigo, cuerpo = llamar_api("GET", "/opciones")
    return cuerpo if codigo == 200 else None


st.set_page_config(page_title="Sueño y hábitos nocturnos", page_icon="🌙", layout="wide")
st.title("🌙 Sueño y hábitos nocturnos")

# un poco de CSS para que el boton de predecir sea mas alto y con la letra mas grande
st.markdown(
    """
    <style>
    div[data-testid="stFormSubmitButton"] button { height: 3.5rem; }
    div[data-testid="stFormSubmitButton"] button p { font-size: 1.3rem; font-weight: 600; }
    div[data-testid="stForm"] div[data-testid="stVerticalBlock"] { gap: 1.3rem; }
    div[data-testid="stForm"] div[data-testid="stCheckbox"] { margin-top: 0.4rem; }
    div[data-testid="stForm"] div[data-testid="stCheckbox"] label { transform: scale(1.25); transform-origin: left center; }
    </style>
    """,
    unsafe_allow_html=True,
)
st.caption(
    "Predice tu deuda de sueño a partir de tus hábitos antes de dormir y del clima del día, "
    "y te lo explica un modelo de lenguaje. Proyecto III · DSIA"
)

pestana_prediccion, pestana_chat, pestana_monitor = st.tabs(
    ["🔮 Predicción", "💬 Chatbot", "🩺 Monitorización"]
)

# ---------------------------------------------------------------------------
# Pestana 1: prediccion (linea "producto")
# ---------------------------------------------------------------------------
with pestana_prediccion:
    opciones = obtener_opciones()
    if opciones is None:
        st.error(f"No se puede conectar con la API en {API_URL}. ¿Está arrancada?")
    else:
        st.subheader("Tus hábitos antes de dormir")
        # el formulario sin borde y dentro tres "tarjetas" con borde, una por tema
        with st.form("formulario", border=False):
            col1, col2, col3 = st.columns(3, gap="large")
            with col1.container(border=True, height="stretch"):
                st.markdown("##### 👤 Sobre ti")
                edad = st.number_input("Edad", min_value=10, max_value=100, value=29)
                genero = st.selectbox("Género", opciones["gender"])
                ocupacion = st.selectbox("Ocupación", opciones["occupation_type"])
                cronotipo = st.selectbox("Cronotipo", opciones["chronotype"],
                                         help="Si eres más de mañanas, de noches o intermedio")
            with col2.container(border=True, height="stretch"):
                st.markdown("##### 📱 La pantalla en la cama")
                minutos_movil = st.slider("Minutos de móvil en la cama", 0, 300, 90)
                app_principal = st.selectbox(
                    "App que más usas en la cama", opciones["primary_bedtime_app"],
                    format_func=lambda valor: NOMBRES_APPS.get(valor, valor),
                )
                brillo = st.slider("Brillo de la pantalla (%)", 0, 100, 60)
                filtro_azul = st.toggle("Filtro de luz azul activado")
            with col3.container(border=True, height="stretch"):
                st.markdown("##### ☕ Tu día")
                cafeina = st.slider("Cafeína después de las 17:00 (mg)", 0, 400, 50,
                                    help="Un café normal tiene unos 80 mg")
                ejercicio = st.slider("Minutos de ejercicio al día", 0, 180, 30)
                ciudad = st.selectbox("Ciudad", opciones["ciudad"])
                fecha = st.date_input(
                    "Día (2025)", value=date(2025, 6, 15),
                    min_value=date(2025, 1, 1), max_value=date(2025, 12, 31),
                    help="Se usa el clima real de ese día en esa ciudad",
                )

            st.write("")  # un poco de aire antes del boton
            # el boton va centrado: tres columnas y el boton en la del medio, a todo su ancho
            _, centro, _ = st.columns([1, 1, 1])
            with centro:
                enviado = st.form_submit_button("🔮 Predecir", type="primary", width="stretch")

        if enviado:
            persona = {
                "age": int(edad),
                "gender": genero,
                "occupation_type": ocupacion,
                "chronotype": cronotipo,
                "bedtime_phone_minutes": minutos_movil,
                "primary_bedtime_app": app_principal,
                "screen_brightness_pct": brillo,
                "blue_light_filter_active": int(filtro_azul),
                "caffeine_post_5pm_mg": cafeina,
                "physical_activity_min": ejercicio,
                "ciudad": ciudad,
                "fecha": fecha.isoformat(),
            }
            with st.spinner("Preguntando a la API..."):
                codigo, cuerpo = llamar_api("POST", "/predict", json=persona)

            if codigo != 200:
                st.error(cuerpo.get("error", "Error desconocido"))
            else:
                prediccion = cuerpo["prediccion"]
                col_a, col_b = st.columns([1, 2])
                with col_a:
                    st.metric("Predicción", CATEGORIAS.get(prediccion, prediccion))
                    st.metric("Confianza del modelo", f"{cuerpo['confianza']:.0%}")
                with col_b:
                    probabilidades = pd.Series(cuerpo["probabilidades"])
                    probabilidades.index = [CATEGORIAS.get(c, c) for c in probabilidades.index]
                    st.bar_chart(probabilidades, horizontal=True)

                st.subheader("Explicación")
                if cuerpo["explicacion"]:
                    st.info(cuerpo["explicacion"])
                    st.caption(f"Generada por: {cuerpo['proveedor']} · modelo: {cuerpo['modelo_ia']}")
                else:
                    st.warning(cuerpo["aviso"])

                with st.expander("Clima usado (dato real de Open-Meteo)"):
                    st.json(cuerpo["clima_usado"])
                with st.expander("Respuesta completa de la API (JSON)"):
                    st.caption(f"POST {API_URL}/predict · request_id {cuerpo['request_id']}")
                    st.json(cuerpo)

# ---------------------------------------------------------------------------
# Pestana 2: chatbot
# ---------------------------------------------------------------------------
with pestana_chat:
    st.subheader("Pregunta lo que quieras sobre el sueño")
    st.caption("El chatbot usa el modelo de lenguaje a través de la API. No da diagnósticos médicos.")

    # la conversacion se guarda en la sesion del navegador para que no se borre al recargar
    if "historial" not in st.session_state:
        st.session_state.historial = []

    for mensaje in st.session_state.historial:
        with st.chat_message(mensaje["role"]):
            st.write(mensaje["content"])

    pregunta = st.chat_input("Escribe tu pregunta...")
    if pregunta:
        with st.chat_message("user"):
            st.write(pregunta)
        with st.spinner("Pensando..."):
            codigo, cuerpo = llamar_api(
                "POST", "/chat", json={"mensaje": pregunta, "historial": st.session_state.historial}
            )
        if codigo == 200:
            with st.chat_message("assistant"):
                st.write(cuerpo["respuesta"])
            # guardamos los dos mensajes para que el modelo recuerde la conversacion
            st.session_state.historial.append({"role": "user", "content": pregunta})
            st.session_state.historial.append({"role": "assistant", "content": cuerpo["respuesta"]})
        else:
            st.error(cuerpo.get("error", "Error desconocido"))

    if st.session_state.historial and st.button("Borrar conversación"):
        st.session_state.historial = []
        st.rerun()

# ---------------------------------------------------------------------------
# Pestana 3: monitorizacion (linea "operacion")
# ---------------------------------------------------------------------------
with pestana_monitor:
    st.subheader("Estado del servicio")
    st.caption(f"API: {API_URL}")
    st.button("Actualizar")  # cualquier clic en Streamlit vuelve a ejecutar la pagina

    codigo, salud = llamar_api("GET", "/health")
    if codigo is None:
        st.error(salud["error"])
    else:
        if salud["status"] == "ok":
            st.success("La API está sana (status: ok)")
        else:
            st.error("La API tiene problemas (status: degraded)")
        columnas = st.columns(len(salud["checks"]))
        for columna, (nombre, valor) in zip(columnas, salud["checks"].items()):
            columna.metric(nombre, "✅" if valor.startswith("ok") else "❌", valor, delta_color="off")

        _, metricas = llamar_api("GET", "/metrics")
        st.subheader("Métricas")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Peticiones", sum(metricas["peticiones_por_ruta"].values()))
        c2.metric("Errores", metricas["errores"])
        latencia = metricas["latencia_media_ia_ms"]
        c3.metric("Latencia media IA", f"{latencia} ms" if latencia is not None else "—")
        c4.metric("Proveedor IA", metricas["proveedor_ia"])

        test = metricas["modelo_sklearn"]["test"] or {}
        c5, c6, c7 = st.columns(3)
        c5.metric("Accuracy del modelo (test)", f"{test.get('accuracy', 0):.1%}")
        c6.metric("F1 macro (test)", f"{test.get('f1_macro', 0):.3f}")
        base = metricas["modelo_sklearn"]["acierto_diciendo_siempre_la_mas_comun"] or 0
        c7.metric("Acierto sin modelo (siempre la más común)", f"{base:.1%}")

        if metricas["predicciones_por_categoria"]:
            st.write("Predicciones hechas desde que arrancó la API:")
            st.bar_chart(pd.Series(metricas["predicciones_por_categoria"]))
        st.caption(f"Peticiones por ruta: {metricas['peticiones_por_ruta']} · arrancada en {metricas['arrancada_en']}")

        _, logs = llamar_api("GET", "/logs")
        st.subheader("Últimos logs")
        st.code("\n".join(logs["lineas"][-20:]) or "Todavía no hay logs", language="text")

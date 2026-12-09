"""API del Proyecto III: la ventanilla por la que la web (o cualquiera) pide predicciones y habla con el chatbot."""

import json
import logging
import os
import time
import uuid
from collections import deque
from datetime import datetime, timezone

import pandas as pd
from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from cliente_ia import ErrorClienteIA, explicar_prediccion, responder_chat
from entrenamiento import (
    COLUMNAS_CON_CLIMA,
    COLUMNAS_NUMERICAS,
    COLUMNAS_SIN_CLIMA,
    COLUMNAS_TEXTO,
    RUTA_METRICAS,
    RUTA_MODELO,
    RUTA_MODELO_SIN_CLIMA,
)
from ingesta import CIUDADES, RUTA_SALIDA, VARIABLES_CLIMA
from procesamiento import cargar_modelo, predecir

# ---------------------------------------------------------------------------
# Logs: salen por la terminal y ademas guardamos las ultimas 50 lineas
# en memoria para poder verlas desde la web (pestana de monitorizacion)
# ---------------------------------------------------------------------------

FORMATO_LOG = "%(asctime)s %(levelname)s %(message)s"
LOGS_RECIENTES = deque(maxlen=50)


class GuardarLogs(logging.Handler):
    """Guarda cada linea de log en LOGS_RECIENTES."""

    def emit(self, record):
        LOGS_RECIENTES.append(self.format(record))


logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format=FORMATO_LOG)
guardar_logs = GuardarLogs()
guardar_logs.setFormatter(logging.Formatter(FORMATO_LOG))
logging.getLogger().addHandler(guardar_logs)

logger = logging.getLogger("api")

app = Flask(__name__)

# ---------------------------------------------------------------------------
# Metricas basicas del servicio (se pierden al reiniciar, es solo para monitorizar)
# ---------------------------------------------------------------------------

ARRANCADA_EN = datetime.now(timezone.utc).isoformat(timespec="seconds")
METRICAS = {
    "peticiones_por_ruta": {},
    "errores": 0,
    "predicciones_por_categoria": {},
}
LATENCIAS_IA_MS = deque(maxlen=100)  # las ultimas 100 latencias del modelo de lenguaje

# aqui guardamos el modelo y los datos la primera vez que se usan, para no leerlos en cada peticion
_cache = {}


def proveedor_ia():
    """Quien explica y contesta: mock (por defecto) o nvidia. Se elige con la variable AI_PROVIDER."""
    return os.getenv("AI_PROVIDER", "mock")


def obtener_modelo(con_clima=True):
    """Carga una sola vez el modelo de scikit-learn: el de con clima o el de solo habitos."""
    clave = "modelo" if con_clima else "modelo_sin_clima"
    if clave not in _cache:
        _cache[clave] = cargar_modelo(RUTA_MODELO if con_clima else RUTA_MODELO_SIN_CLIMA)
    return _cache[clave]


def obtener_datos():
    """Lee una sola vez la tabla del sueno con clima que dejo la ingesta."""
    if "datos" not in _cache:
        _cache["datos"] = pd.read_csv(RUTA_SALIDA)
    return _cache["datos"]


def buscar_clima(ciudad, fecha):
    """Devuelve el clima real de esa ciudad ese dia. Si ese dia no esta en la tabla, usa el mas cercano."""
    datos = obtener_datos()
    de_la_ciudad = datos[datos["ciudad"] == ciudad].drop_duplicates("fecha")
    distancia = (pd.to_datetime(de_la_ciudad["fecha"]) - pd.Timestamp(fecha)).abs()
    fila = de_la_ciudad.loc[distancia.idxmin()]
    clima = {variable: float(fila[variable]) for variable in VARIABLES_CLIMA}
    return clima, fila["fecha"]


def validar_persona(datos):
    """Comprueba que llegan todos los campos con el tipo correcto. Devuelve la lista de errores."""
    errores = []
    for campo in COLUMNAS_NUMERICAS:
        valor = datos.get(campo)
        # ojo: en Python True/False tambien cuentan como numeros, por eso los quitamos aparte
        if isinstance(valor, bool) or not isinstance(valor, (int, float)):
            errores.append(f"'{campo}' tiene que ser un numero")
        elif valor < 0:
            errores.append(f"'{campo}' no puede ser negativo")
    for campo in COLUMNAS_TEXTO:
        valor = datos.get(campo)
        if not isinstance(valor, str) or not valor.strip():
            errores.append(f"'{campo}' tiene que ser un texto")
    # la ciudad y la fecha son opcionales, pero van juntas: o las dos o ninguna
    if not usa_clima(datos):
        if datos.get("ciudad") or datos.get("fecha"):
            errores.append("'ciudad' y 'fecha' van juntas: manda las dos o ninguna")
        return errores
    if datos.get("ciudad") not in CIUDADES:
        errores.append(f"'ciudad' tiene que ser una de estas: {list(CIUDADES)}")
    try:
        if pd.Timestamp(datos.get("fecha")).year != 2025:
            errores.append("'fecha' tiene que ser de 2025 (solo hay clima de ese ano)")
    except (ValueError, TypeError):
        errores.append("'fecha' tiene que tener el formato AAAA-MM-DD")
    return errores


def usa_clima(datos):
    """True si la peticion trae ciudad y fecha (entonces se usa el modelo con clima)."""
    return bool(datos.get("ciudad")) and bool(datos.get("fecha"))


def respuesta_error(mensaje, codigo, request_id):
    """Todas las respuestas de error tienen la misma forma."""
    return jsonify({"error": mensaje, "request_id": request_id}), codigo


# ---------------------------------------------------------------------------
# Rutas
# ---------------------------------------------------------------------------


@app.get("/health")
def health():
    """Dice si el servicio esta sano. Si algo falla devuelve 'degraded' y codigo 503."""
    checks = {}

    try:
        obtener_modelo(con_clima=True)
        obtener_modelo(con_clima=False)
        checks["modelo"] = "ok"
    except Exception as error:  # cualquier fallo al cargar los modelos cuenta como no sano
        checks["modelo"] = f"error: {error}"

    checks["datos"] = "ok" if RUTA_SALIDA.exists() else "error: falta la tabla del sueno con clima"

    proveedor = proveedor_ia()
    if proveedor == "nvidia" and not os.getenv("NVIDIA_API_KEY"):
        checks["ia"] = "error: AI_PROVIDER=nvidia pero falta NVIDIA_API_KEY"
    else:
        checks["ia"] = f"ok ({proveedor})"

    sano = all(valor.startswith("ok") for valor in checks.values())
    cuerpo = {
        "status": "ok" if sano else "degraded",
        "checks": checks,
        "arrancada_en": ARRANCADA_EN,
        "hora": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    return jsonify(cuerpo), 200 if sano else 503


@app.get("/opciones")
def opciones():
    """Valores posibles de los desplegables de la web, sacados de los propios datos."""
    datos = obtener_datos()
    valores = {campo: sorted(datos[campo].dropna().unique().tolist()) for campo in COLUMNAS_TEXTO}
    valores["ciudad"] = list(CIUDADES)
    return jsonify(valores)


@app.post("/predict")
def predict():
    """Recibe los habitos de una persona (y si quiere ciudad y fecha), predice y pide la explicacion."""
    request_id = str(uuid.uuid4())[:8]  # un id corto para seguir esta peticion en los logs
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        logger.warning("predict_rechazada request_id=%s motivo=cuerpo_no_json", request_id)
        return respuesta_error("El cuerpo tiene que ser un JSON", 400, request_id)

    errores = validar_persona(datos)
    if errores:
        logger.warning("predict_rechazada request_id=%s errores=%s", request_id, errores)
        return respuesta_error("; ".join(errores), 400, request_id)

    habitos = {campo: datos[campo] for campo in COLUMNAS_SIN_CLIMA}
    con_clima = usa_clima(datos)

    # 1. si hay ciudad y fecha, el clima real de ese dia; si no, solo los habitos
    if con_clima:
        clima, fecha_clima = buscar_clima(datos["ciudad"], datos["fecha"])
        fila = pd.DataFrame([{**habitos, **clima}])
        columnas = COLUMNAS_CON_CLIMA
        clima_usado = {"ciudad": datos["ciudad"], "fecha": fecha_clima, **clima}
    else:
        fila = pd.DataFrame([habitos])
        columnas = COLUMNAS_SIN_CLIMA
        clima_usado = None

    # 2. prediccion con el modelo de scikit-learn que toque
    modelo = obtener_modelo(con_clima)
    resultado = predecir(modelo, fila, columnas).iloc[0]
    probabilidades = modelo.predict_proba(fila[columnas])[0]
    prediccion = str(resultado["prediccion"])
    confianza = float(resultado["confianza"])

    contador = METRICAS["predicciones_por_categoria"]
    contador[prediccion] = contador.get(prediccion, 0) + 1

    # 3. explicacion con el modelo de lenguaje. Si falla, la prediccion sigue valiendo
    proveedor = proveedor_ia()
    explicacion, modelo_ia, aviso = None, None, None
    inicio = time.perf_counter()
    try:
        respuesta_ia = explicar_prediccion(habitos, prediccion, confianza, proveedor=proveedor)
        explicacion, modelo_ia = respuesta_ia.texto, respuesta_ia.modelo
    except ErrorClienteIA as error:
        aviso = "No se pudo generar la explicacion ahora mismo, pero la prediccion es valida"
        logger.error("explicacion_fallida request_id=%s error=%s", request_id, error)
    latencia_ms = round((time.perf_counter() - inicio) * 1000)
    LATENCIAS_IA_MS.append(latencia_ms)

    logger.info(
        "predict_ok request_id=%s modelo=%s prediccion=%s confianza=%.2f proveedor=%s latency_ms=%d",
        request_id, "con_clima" if con_clima else "sin_clima", prediccion, confianza, proveedor, latencia_ms,
    )
    return jsonify({
        "request_id": request_id,
        "prediccion": prediccion,
        "confianza": confianza,
        "probabilidades": {
            str(clase): round(float(p), 3) for clase, p in zip(modelo.classes_, probabilidades)
        },
        "modelo_sklearn": "con clima" if con_clima else "sin clima",
        "clima_usado": clima_usado,
        "explicacion": explicacion,
        "proveedor": proveedor,
        "modelo_ia": modelo_ia,
        "aviso": aviso,
    })


@app.post("/chat")
def chat():
    """Chatbot sobre habitos de sueno. Recibe el mensaje nuevo y la conversacion anterior."""
    request_id = str(uuid.uuid4())[:8]
    datos = request.get_json(silent=True) or {}
    mensaje = datos.get("mensaje")
    if not isinstance(mensaje, str) or not mensaje.strip():
        logger.warning("chat_rechazado request_id=%s motivo=mensaje_vacio", request_id)
        return respuesta_error("El campo 'mensaje' es obligatorio y no puede estar vacio", 400, request_id)
    if len(mensaje) > 1000:
        return respuesta_error("El mensaje es demasiado largo (maximo 1000 caracteres)", 400, request_id)

    # del historial solo nos quedamos con mensajes bien formados de usuario o asistente
    historial = [
        {"role": m["role"], "content": m["content"]}
        for m in datos.get("historial") or []
        if isinstance(m, dict) and m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str)
    ]

    proveedor = proveedor_ia()
    inicio = time.perf_counter()
    try:
        respuesta_ia = responder_chat(mensaje.strip(), historial, proveedor=proveedor)
    except ErrorClienteIA as error:
        logger.error("chat_fallido request_id=%s error=%s", request_id, error)
        return respuesta_error("El modelo de lenguaje no esta disponible ahora mismo", 503, request_id)
    latencia_ms = round((time.perf_counter() - inicio) * 1000)
    LATENCIAS_IA_MS.append(latencia_ms)

    logger.info("chat_ok request_id=%s proveedor=%s latency_ms=%d", request_id, proveedor, latencia_ms)
    return jsonify({
        "request_id": request_id,
        "respuesta": respuesta_ia.texto,
        "proveedor": respuesta_ia.proveedor,
        "modelo_ia": respuesta_ia.modelo,
    })


@app.get("/metrics")
def metrics():
    """Numeros basicos del servicio y del modelo, para la pestana de monitorizacion."""
    metricas_modelo = {}
    if RUTA_METRICAS.exists():
        with open(RUTA_METRICAS) as fichero:
            metricas_modelo = json.load(fichero)
    latencia_media = round(sum(LATENCIAS_IA_MS) / len(LATENCIAS_IA_MS)) if LATENCIAS_IA_MS else None
    return jsonify({
        "arrancada_en": ARRANCADA_EN,
        "peticiones_por_ruta": METRICAS["peticiones_por_ruta"],
        "errores": METRICAS["errores"],
        "predicciones_por_categoria": METRICAS["predicciones_por_categoria"],
        "latencia_media_ia_ms": latencia_media,
        "proveedor_ia": proveedor_ia(),
        "modelo_sklearn": {
            "test": metricas_modelo.get("test_modelo_final"),
            "test_sin_clima": metricas_modelo.get("test_modelo_sin_clima"),
            "acierto_diciendo_siempre_la_mas_comun": metricas_modelo.get("acierto_diciendo_siempre_la_mas_comun"),
        },
    })


@app.get("/logs")
def logs():
    """Las ultimas lineas de log (las mas nuevas al final)."""
    return jsonify({"lineas": list(LOGS_RECIENTES)})


# ---------------------------------------------------------------------------
# Cosas que pasan en todas las peticiones
# ---------------------------------------------------------------------------


@app.after_request
def contar_peticion(respuesta):
    """Despues de cada peticion apuntamos la ruta y si ha sido un error."""
    ruta = request.path
    METRICAS["peticiones_por_ruta"][ruta] = METRICAS["peticiones_por_ruta"].get(ruta, 0) + 1
    if respuesta.status_code >= 400:
        METRICAS["errores"] += 1
    return respuesta


@app.errorhandler(HTTPException)
def error_http(error):
    """Errores normales de HTTP (404 ruta que no existe, 405 metodo no permitido...) en JSON."""
    return jsonify({"error": error.description}), error.code


@app.errorhandler(Exception)
def error_inesperado(error):
    """Si algo revienta, el cliente recibe un mensaje limpio y el detalle queda en los logs."""
    logger.exception("error_inesperado: %s", error)
    return jsonify({"error": "Error interno del servidor"}), 500


if __name__ == "__main__":
    # en local: python api.py  ·  en produccion se arranca con gunicorn (ver README)
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8000")))

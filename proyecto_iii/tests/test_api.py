"""Tests de la API. Usan el cliente de pruebas de Flask: no hace falta arrancar el servidor."""

import pytest

import api
from cliente_ia import ErrorClienteIA

PERSONA = {
    "age": 29,
    "gender": "Female",
    "occupation_type": "Student",
    "chronotype": "Night Owl",
    "bedtime_phone_minutes": 120,
    "primary_bedtime_app": "TikTok / Reels",
    "screen_brightness_pct": 60,
    "blue_light_filter_active": 0,
    "caffeine_post_5pm_mg": 80,
    "physical_activity_min": 20,
    "ciudad": "Sevilla",
    "fecha": "2025-07-15",
}


@pytest.fixture
def cliente(monkeypatch):
    """Cliente de pruebas de la API, siempre con el modelo de lenguaje en modo mock."""
    monkeypatch.setenv("AI_PROVIDER", "mock")
    return api.app.test_client()


def test_health_ok(cliente):
    respuesta = cliente.get("/health")

    assert respuesta.status_code == 200
    assert respuesta.get_json()["status"] == "ok"


def test_health_degradado_si_falta_la_clave_de_nvidia(cliente, monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "nvidia")
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)

    respuesta = cliente.get("/health")

    assert respuesta.status_code == 503
    assert respuesta.get_json()["status"] == "degraded"


def test_predict_camino_feliz(cliente):
    respuesta = cliente.post("/predict", json=PERSONA)
    cuerpo = respuesta.get_json()

    assert respuesta.status_code == 200
    assert cuerpo["prediccion"] in cuerpo["probabilidades"]
    assert 0 <= cuerpo["confianza"] <= 1
    assert cuerpo["proveedor"] == "mock"
    assert cuerpo["modelo_sklearn"] == "con clima"
    assert cuerpo["clima_usado"]["ciudad"] == "Sevilla"
    assert cuerpo["request_id"]


def test_predict_sin_campos_da_400(cliente):
    respuesta = cliente.post("/predict", json={"age": 29})

    assert respuesta.status_code == 400
    assert "gender" in respuesta.get_json()["error"]


def test_predict_ciudad_que_no_existe_da_400(cliente):
    persona = {**PERSONA, "ciudad": "Paris"}

    respuesta = cliente.post("/predict", json=persona)

    assert respuesta.status_code == 400
    assert "ciudad" in respuesta.get_json()["error"]


def test_predict_sin_ciudad_ni_fecha_usa_el_modelo_sin_clima(cliente):
    persona = {campo: valor for campo, valor in PERSONA.items() if campo not in ("ciudad", "fecha")}

    respuesta = cliente.post("/predict", json=persona)
    cuerpo = respuesta.get_json()

    assert respuesta.status_code == 200
    assert cuerpo["modelo_sklearn"] == "sin clima"
    assert cuerpo["clima_usado"] is None
    assert cuerpo["prediccion"] in cuerpo["probabilidades"]


def test_predict_ciudad_sin_fecha_da_400(cliente):
    persona = {**PERSONA, "fecha": None}

    respuesta = cliente.post("/predict", json=persona)

    assert respuesta.status_code == 400
    assert "van juntas" in respuesta.get_json()["error"]


def test_predict_si_falla_la_ia_sigue_dando_la_prediccion(cliente, monkeypatch):
    def explicar_que_falla(*args, **kwargs):
        raise ErrorClienteIA("API caida")

    monkeypatch.setattr(api, "explicar_prediccion", explicar_que_falla)

    respuesta = cliente.post("/predict", json=PERSONA)
    cuerpo = respuesta.get_json()

    assert respuesta.status_code == 200
    assert cuerpo["prediccion"]
    assert cuerpo["explicacion"] is None
    assert cuerpo["aviso"]


def test_chat_con_mock(cliente):
    respuesta = cliente.post("/chat", json={"mensaje": "Como duermo mejor?"})

    assert respuesta.status_code == 200
    assert respuesta.get_json()["proveedor"] == "mock"


def test_chat_vacio_da_400(cliente):
    respuesta = cliente.post("/chat", json={"mensaje": "   "})

    assert respuesta.status_code == 400


def test_chat_si_falla_la_ia_da_503(cliente, monkeypatch):
    def chat_que_falla(*args, **kwargs):
        raise ErrorClienteIA("API caida")

    monkeypatch.setattr(api, "responder_chat", chat_que_falla)

    respuesta = cliente.post("/chat", json={"mensaje": "Hola"})

    assert respuesta.status_code == 503
    assert "request_id" in respuesta.get_json()


def test_metrics_cuenta_las_peticiones(cliente):
    cliente.get("/health")
    respuesta = cliente.get("/metrics")

    assert respuesta.status_code == 200
    assert respuesta.get_json()["peticiones_por_ruta"]["/health"] >= 1

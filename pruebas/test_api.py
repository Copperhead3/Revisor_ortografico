"""Pruebas de contrato e integración de la API REST del revisor.
Ejecutar desde la raíz: pytest -q
"""
import io
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from app.api import crear_app  # noqa: E402

CLAVE = "clave-test-local"


@pytest.fixture
def png_valido():
    b = io.BytesIO()
    Image.new("RGB", (32, 24), "white").save(b, format="PNG")
    return b.getvalue()


@pytest.fixture
def cliente(monkeypatch):
    class RespuestaModelo:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "decision": "CORREGIR",
                "motivo_decision": "Se detectó una palabra fuera del vocabulario.",
                "resumen": {"palabras_revisadas": 3, "faltas": 1},
                "faltas": [{"palabra": "estudiiantes", "sugerencias": ["estudiantes"],
                            "motivo": "No aparece en el vocabulario", "caja":
                            {"x": 1, "y": 2, "ancho": 10, "alto": 8}}],
                "dudosas": [], "texto_detectado": "estudiiantes"
            }

    def post(*args, **kwargs):
        return RespuestaModelo()

    monkeypatch.setattr("app.api.requests.post", post)
    app = crear_app(CLAVE, "http://modelo-falso:8080", limite_por_minuto=60)
    return TestClient(app)


def subir(cliente, datos, clave=CLAVE, tipo="image/png", nome="afiche.png"):
    headers = {"X-API-Key": clave} if clave is not None else {}
    return cliente.post("/v1/revisiones", headers=headers,
                        files={"archivo": (nome, datos, tipo)})


def test_salud_publica(cliente):
    r = cliente.get("/salud")
    assert r.status_code == 200 and r.json()["estado"] == "ok"


def test_swagger_openapi_disponible(cliente):
    assert cliente.get("/docs").status_code == 200
    assert cliente.get("/openapi.json").status_code == 200


def test_imagen_con_falta_devuelve_corregir(cliente, png_valido):
    r = subir(cliente, png_valido)
    assert r.status_code == 200
    assert r.json()["decision"] == "CORREGIR"
    assert r.json()["faltas"][0]["sugerencias"] == ["estudiantes"]


def test_respuesta_incluye_identificador_y_latencia(cliente, png_valido):
    body = subir(cliente, png_valido).json()
    assert body["id"] and isinstance(body["latencia_ms"], (int, float))


def test_sin_clave_retorna_401(cliente, png_valido):
    assert subir(cliente, png_valido, clave=None).status_code == 401


def test_clave_incorrecta_retorna_401(cliente, png_valido):
    assert subir(cliente, png_valido, clave="incorrecta").status_code == 401


def test_tipo_no_permitido_retorna_415(cliente, png_valido):
    assert subir(cliente, png_valido, tipo="application/pdf").status_code == 415


def test_archivo_no_es_imagen_retorna_400(cliente):
    assert subir(cliente, b"esto no es una imagen").status_code == 400


def test_imagen_mayor_a_5mb_retorna_413(cliente):
    datos = b"0" * (5 * 1024 * 1024 + 1)
    assert subir(cliente, datos).status_code == 413


def test_sin_archivo_retorna_422(cliente):
    r = cliente.post("/v1/revisiones", headers={"X-API-Key": CLAVE})
    assert r.status_code == 422


def test_historial_registra_revision(cliente, png_valido):
    assert subir(cliente, png_valido).status_code == 200
    r = cliente.get("/v1/revisiones", headers={"X-API-Key": CLAVE})
    assert r.status_code == 200 and len(r.json()) == 1
    assert r.json()[0]["decision"] == "CORREGIR"


def test_metricas_incluyen_percentiles(cliente, png_valido):
    subir(cliente, png_valido)
    r = cliente.get("/v1/metricas", headers={"X-API-Key": CLAVE})
    assert r.status_code == 200
    assert set(r.json()["latencia_ms"]) == {"p50", "p95", "p99"}


def test_limite_de_solicitudes_retorna_429(monkeypatch, png_valido):
    class RespuestaModelo:
        def raise_for_status(self): pass
        def json(self): return {"decision": "APROBAR", "faltas": [], "resumen": {}}
    monkeypatch.setattr("app.api.requests.post", lambda *a, **k: RespuestaModelo())
    c = TestClient(crear_app(CLAVE, "http://modelo-falso:8080", limite_por_minuto=1))
    assert subir(c, png_valido).status_code == 200
    assert subir(c, png_valido).status_code == 429

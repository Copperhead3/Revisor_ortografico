"""
API REST del revisor ortografico (hito 2, IE7).
Configuracion por variables de entorno:
  API_KEY            clave que el cliente envia en X-API-Key
  LIMITE_POR_MINUTO  solicitudes permitidas por clave y minuto
  MODELO_URL         direccion del contenedor del modelo (http://modelo:8080)
El TLS (https) lo entrega el gateway, no esta API.
"""
import io
import os
import secrets
import threading
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timezone

import requests
from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from PIL import Image, UnidentifiedImageError

MAX_BYTES = 5 * 1024 * 1024
TIPOS_PERMITIDOS = ("image/png", "image/jpeg")


def percentil(valores, p):
    if not valores:
        return 0.0
    v = sorted(valores)
    return round(v[min(len(v) - 1, int(round(p / 100 * (len(v) - 1))))], 1)


def crear_app(api_key: str, modelo_url: str, limite_por_minuto: int = 60) -> FastAPI:
    app = FastAPI(
        title="API del revisor ortografico",
        version="1.0.0",
        description="Recibe una pieza grafica y responde APROBAR, CORREGIR o REVISION_MANUAL.",
    )

    candado = threading.Lock()  # FastAPI atiende en hilos; protege los contadores
    ventanas = defaultdict(deque)  # clave -> marcas de tiempo de sus solicitudes
    historial = deque(maxlen=200)
    latencias = deque(maxlen=2000)
    cuenta = {"ok": 0, "e4": 0, "e5": 0}

    def contar(nombre):
        with candado:
            cuenta[nombre] += 1

    def autenticar(request: Request):
        clave = request.headers.get("x-api-key", "")
        if not secrets.compare_digest(clave.encode(), api_key.encode()):
            contar("e4")
            raise HTTPException(401, "Falta la clave X-API-Key o es incorrecta.")
        ahora = time.time()
        with candado:
            ventana = ventanas[clave]
            while ventana and ahora - ventana[0] > 60:
                ventana.popleft()
            if len(ventana) >= limite_por_minuto:
                cuenta["e4"] += 1
                raise HTTPException(429, "Demasiadas solicitudes por minuto.",
                                    headers={"Retry-After": "60"})
            ventana.append(ahora)

    @app.get("/salud", tags=["operacion"])
    def salud():
        return {"estado": "ok"}

    @app.post("/v1/revisiones", tags=["revisiones"],
              summary="Revisar la ortografia de una pieza grafica",
              dependencies=[Depends(autenticar)])
    def revisar(archivo: UploadFile = File(...)):
        if archivo.content_type not in TIPOS_PERMITIDOS:
            contar("e4")
            raise HTTPException(415, "Solo se aceptan imagenes PNG o JPEG.")

        datos = archivo.file.read(MAX_BYTES + 1)
        if len(datos) > MAX_BYTES:
            contar("e4")
            raise HTTPException(413, "La imagen supera 5 MB.")

        try:
            Image.open(io.BytesIO(datos)).verify()
        except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
            contar("e4")
            raise HTTPException(400, "El archivo no es una imagen PNG o JPEG valida.")

        t0 = time.perf_counter()
        try:
            r = requests.post(
                f"{modelo_url.rstrip('/')}/invocations",
                data=datos,
                headers={"Content-Type": archivo.content_type},
                timeout=30,
            )
            r.raise_for_status()
            resultado = r.json()
        except (requests.RequestException, ValueError):
            contar("e5")
            raise HTTPException(502, "El modelo no respondio correctamente.")
        ms = (time.perf_counter() - t0) * 1000

        identificador = uuid.uuid4().hex[:12]
        fecha = datetime.now(timezone.utc).isoformat(timespec="seconds")
        respuesta = {**resultado, "id": identificador, "fecha": fecha, "latencia_ms": round(ms, 1)}

        with candado:
            cuenta["ok"] += 1
            latencias.append(ms)
            historial.appendleft({
                "id": identificador,
                "fecha": fecha,
                "archivo": archivo.filename,
                "decision": resultado.get("decision"),
            })
        return respuesta

    @app.get("/v1/revisiones", tags=["revisiones"], summary="Historial reciente",
             dependencies=[Depends(autenticar)])
    def listar(limite: int = 20):
        with candado:
            return list(historial)[:max(1, min(limite, 200))]

    @app.get("/v1/metricas", tags=["operacion"], summary="Metricas de operacion",
             dependencies=[Depends(autenticar)])
    def metricas():
        with candado:
            lat = list(latencias)
            ok, e4, e5 = cuenta["ok"], cuenta["e4"], cuenta["e5"]
        total = ok + e4 + e5
        return {
            "solicitudes_ok": ok,
            "errores_4xx": e4,
            "errores_5xx": e5,
            "tasa_error": round((e4 + e5) / total, 4) if total else 0.0,
            "latencia_ms": {
                "p50": percentil(lat, 50),
                "p95": percentil(lat, 95),
                "p99": percentil(lat, 99),
            },
        }

    return app


def crear_app_desde_entorno() -> FastAPI:
    return crear_app(
        api_key=os.environ["API_KEY"],
        modelo_url=os.environ["MODELO_URL"],
        limite_por_minuto=int(os.getenv("LIMITE_POR_MINUTO", "60")),
    )

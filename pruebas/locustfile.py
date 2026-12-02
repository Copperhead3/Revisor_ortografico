"""
Prueba de carga del revisor ortografico (hito 5, IE4 e IE10).

Uso desde la carpeta del proyecto (sin interfaz web):
  locust -f pruebas/locustfile.py --headless -u 20 -r 5 -t 60s \
         --host https://localhost:8443 --csv resultados/carga_r1

Antes de correr la carga, sube el limite de solicitudes para que el
limitador no mida el 429 en vez de la capacidad real:
  LIMITE_POR_MINUTO=100000  (en el entorno, antes de docker compose up)
"""
import os

from locust import HttpUser, between, task

API_KEY = os.getenv("API_KEY", "clave-de-prueba")
CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "datos", "imagenes")


def leer(nombre):
    with open(os.path.join(CARPETA, nombre), "rb") as f:
        return f.read()


IMAGEN_LIMPIA = leer("img_006.png")
IMAGEN_CON_FALTAS = leer("img_003.png")


class UsuarioRevisor(HttpUser):
    wait_time = between(0.5, 1.5)

    def on_start(self):
        self.client.verify = False  # certificado autofirmado del gateway
        self.client.headers.update({"X-API-Key": API_KEY})

    @task(3)
    def revisar_limpia(self):
        self._revisar("img_006.png", IMAGEN_LIMPIA)

    @task(2)
    def revisar_con_faltas(self):
        self._revisar("img_003.png", IMAGEN_CON_FALTAS)

    @task(1)
    def ver_salud(self):
        self.client.get("/salud", name="/salud")

    def _revisar(self, nombre, datos):
        with self.client.post(
            "/v1/revisiones",
            files={"archivo": (nombre, datos, "image/png")},
            name="/v1/revisiones",
            catch_response=True,
        ) as r:
            if r.status_code == 200:
                r.success()
            else:
                r.failure(f"HTTP {r.status_code}")

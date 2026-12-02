# Starter EP3: modelo de revision ortografica
Comando inicial (PowerShell, dentro de esta carpeta): `docker compose up --build`
Instalar solo si lo necesitan en su PC: Docker Desktop, Python 3.11+, Git.

## pruebas y evaluación
Instalar dependencias: `pip install -r requirements.txt` y `pip install -r requirements-api.txt pytest httpx`.
Ejecutar todas las pruebas: `pytest -q`. Las pruebas de API están en `pruebas/test_api.py`.
Recalcular métricas del modelo: `python entrenamiento/evaluar.py --datos datos --modelo modelo --particion test --salida resultados/evaluacion.json`.
Comparar el umbral de confianza OCR: `python entrenamiento/comparar_parametro.py --param conf_ocr_min --valor 60`.

## costos
.

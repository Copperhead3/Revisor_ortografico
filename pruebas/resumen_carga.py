"""
Resume los CSV que genera Locust (resultados/carga_rN_stats.csv) en una linea por corrida.
Uso:  python pruebas/resumen_carga.py resultados/carga_r1_stats.csv resultados/carga_r2_stats.csv
"""
import csv
import sys

for ruta in sys.argv[1:]:
    with open(ruta, newline="", encoding="utf-8") as f:
        for fila in csv.DictReader(f):
            if fila["Name"] != "Aggregated":
                continue
            print(
                f"{ruta}: solicitudes={fila['Request Count']} fallos={fila['Failure Count']} "
                f"req/s={fila['Requests/s']} p50={fila['50%']} ms p95={fila['95%']} ms p99={fila['99%']} ms"
            )

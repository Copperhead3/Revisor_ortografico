"""
Dashboard del revisor ortografico (hito 4, IE2).
Llama a la API, nunca al modelo directo.
Variables de entorno: API_URL (por ejemplo http://api:8000) y API_KEY.
"""
import io
import os

import pandas as pd
import requests
import streamlit as st
from PIL import Image, ImageDraw

API_URL = os.getenv("API_URL", "http://localhost:8000").rstrip("/")
CABECERAS = {"X-API-Key": os.getenv("API_KEY", "clave-de-prueba")}

# Semaforo: texto y tipo de mensaje de Streamlit (success = verde, warning = amarillo, error = rojo)
SEMAFORO = {
    "APROBAR": ("🟢 APROBAR: se puede publicar", "success"),
    "REVISION_MANUAL": ("🟡 REVISION_MANUAL: una persona debe mirar la pieza", "warning"),
    "CORREGIR": ("🔴 CORREGIR: hay faltas de ortografia, no publicar", "error"),
}


def dibujar_caja(dibujo, caja, color):
    x, y = caja["x"], caja["y"]
    dibujo.rectangle([x, y, x + caja["ancho"], y + caja["alto"]], outline=color, width=3)


st.set_page_config(page_title="Revisor ortografico", layout="wide")
st.title("Revisor ortografico de piezas graficas")
st.caption("Sube un afiche o banner (PNG o JPEG). La decision la entrega la API, que consulta al modelo.")

archivo = st.file_uploader("Pieza grafica", type=["png", "jpg", "jpeg"])

if archivo is not None and st.button("Revisar"):
    with st.spinner("Revisando la pieza..."):
        try:
            r = requests.post(
                f"{API_URL}/v1/revisiones",
                files={"archivo": (archivo.name, archivo.getvalue(), archivo.type)},
                headers=CABECERAS,
                timeout=60,
            )
        except requests.RequestException as e:
            st.error(f"No se pudo llamar a la API: {e}")
            st.stop()

    if r.status_code != 200:
        st.error(f"La API respondio {r.status_code}: {r.json().get('detail', r.text)}")
        st.stop()

    j = r.json()
    faltas = j.get("faltas", [])
    dudosas = j.get("dudosas", [])

    texto, tipo = SEMAFORO.get(j["decision"], (j["decision"], "info"))
    getattr(st, tipo)(texto)
    st.write(j["motivo_decision"])

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Palabras leidas", j["resumen"]["palabras_leidas"])
    c2.metric("Faltas", len(faltas))
    c3.metric("Dudosas", len(dudosas))
    c4.metric("Latencia (ms)", j["latencia_ms"])

    # Cajas sobre la imagen: rojo = falta, amarillo = palabra dudosa
    imagen = Image.open(io.BytesIO(archivo.getvalue())).convert("RGB")
    dibujo = ImageDraw.Draw(imagen)
    for f in faltas:
        dibujar_caja(dibujo, f["caja"], "red")
    for d in dudosas:
        dibujar_caja(dibujo, d["caja"], "gold")
    st.image(imagen, caption="Rojo: falta de ortografia. Amarillo: no se leyo con seguridad.")

    st.subheader("Faltas")
    if faltas:
        st.dataframe(
            pd.DataFrame([{
                "Palabra": f["palabra"],
                "Sugerencias": ", ".join(f["sugerencias"]),
                "Tipo": f.get("tipo", ""),
                "Motivo": f["motivo"],
            } for f in faltas]),
            hide_index=True,
        )
    else:
        st.info("No se encontraron faltas.")

    st.subheader("Palabras dudosas")
    if dudosas:
        st.dataframe(
            pd.DataFrame([{
                "Palabra": d["palabra"],
                "Confianza OCR": d.get("confianza_ocr", ""),
                "Motivo": d["motivo"],
            } for d in dudosas]),
            hide_index=True,
        )
    else:
        st.info("Ninguna palabra quedo dudosa.")

    with st.expander("Texto detectado por el OCR"):
        st.write(j.get("texto_detectado", ""))

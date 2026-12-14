from pathlib import Path
from zipfile import BadZipFile

import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Informe de gastos", layout="wide", initial_sidebar_state="expanded")
st.title("Informe de gastos por cuenta contable y centro de costo")

carpeta = Path(__file__).resolve().parent / "data" / "processed"
archivos = sorted(carpeta.glob("Base_gastos_procesada_*.xlsx"), reverse=True)
st.sidebar.header("Base de gastos")
subido = st.sidebar.file_uploader(
    "Cargar Excel procesado", type=["xlsx"],
    help="Selecciona el Excel generado por ajustes_bases.ipynb con la hoja Gastos."
)

# Mantener solo la última base leída en la sesión del usuario.
if subido is not None:
    origen = subido
    clave = ("subido", subido.file_id)
elif archivos:
    origen = st.sidebar.selectbox("Base local", archivos, format_func=lambda p: p.name)
    clave = ("local", str(origen), origen.stat().st_mtime_ns)
else:
    st.session_state.pop("base_gastos", None)
    st.info("Abre el panel lateral y carga el Excel procesado (.xlsx) con la hoja «Gastos».")
    st.stop()

base = st.session_state.get("base_gastos")
if base is None or base[0] != clave:
    try:
        with st.spinner("Leyendo la hoja Gastos…"):
            if subido is not None:
                subido.seek(0)
            with pd.ExcelFile(origen, engine="openpyxl") as libro:
                if "Gastos" not in libro.sheet_names:
                    st.error("Falta la hoja «Gastos». Selecciona el Excel procesado.")
                    st.stop()
                base = (clave, libro.parse("Gastos"))
            st.session_state["base_gastos"] = base
    except (ValueError, OSError, BadZipFile, KeyError):
        st.error("No se pudo leer el Excel. Verifica que sea un .xlsx válido y sin contraseña.")
        st.stop()

df = base[1].copy()
monto = "Gasto real en CLP"
requeridas = {
    "Fecha documento", "Cuenta de mayor", "Nombre cuenta contable",
    "Centro de coste", "Nombre CECO", monto
}
faltantes = requeridas.difference(df.columns)
if faltantes:
    st.error("A esta base le faltan columnas: " + ", ".join(sorted(faltantes)))
    st.stop()

if df.empty:
    st.warning("La hoja Gastos está vacía.")
    st.stop()

fechas = pd.to_datetime(df["Fecha documento"], dayfirst=True, errors="coerce")
df[monto] = pd.to_numeric(df[monto], errors="coerce")
if fechas.isna().any() or df[monto].isna().any():
    st.error(f"Revisa la base antes de calcular los totales. Fechas inválidas: {fechas.isna().sum()}. "
             f"Montos vacíos o no numéricos: {df[monto].isna().sum()}.")
    st.stop()

df["Año"] = fechas.dt.year
df["Mes"] = fechas.dt.month

def etiqueta_gasto(codigo, nombre, ausente):
    cod = df[codigo].astype("string").str.strip().replace("", pd.NA)
    cod = cod.str.replace(r"\.0$", "", regex=True)
    texto = df[nombre].astype("string").str.strip().replace("", pd.NA)
    return cod.str.cat(texto, sep=" · ").fillna(texto).fillna(cod).fillna(ausente)

df["Cuenta"] = etiqueta_gasto("Cuenta de mayor", "Nombre cuenta contable", "Sin cuenta")
df["CECO"] = etiqueta_gasto("Centro de coste", "Nombre CECO", "Sin CECO")
st.sidebar.success(f"Base cargada · {len(df):,} filas".replace(",", "."))
st.caption(f"{origen.name} · Última fecha de documento en la base: {fechas.max():%d/%m/%Y}")

meses = dict(enumerate(
    ["Ene", "Feb", "Mar", "Abr", "May", "Jun",
     "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"], start=1
))

st.sidebar.header("Filtros")
st.sidebar.caption("Deja un filtro vacío para incluir todos sus valores.")
vista = df.copy()
for campo, etiqueta in [
    ("Año", "Año"), ("Mes", "Mes"),
    ("Cuenta", "Cuenta contable"), ("CECO", "Centro de costo")
]:
    opciones = sorted(vista[campo].dropna().unique())
    seleccion = st.sidebar.multiselect(
        etiqueta, opciones, format_func=meses.get if campo == "Mes" else str
    )
    if seleccion:
        vista = vista[vista[campo].isin(seleccion)]

if vista.empty:
    st.info("No hay registros para la selección.")
    st.stop()

st.metric("Gasto total en CLP", f"${vista[monto].sum():,.0f}".replace(",", "."))

mensual = vista.groupby(["Año", "Mes"], as_index=False)[monto].sum()
mensual["Mes"] = mensual["Mes"].map(meses)
mensual["Año"] = mensual["Año"].astype(str)

st.plotly_chart(px.bar(
    mensual, x="Mes", y=monto, color="Año", barmode="group",
    category_orders={"Mes": list(meses.values())},
    title="Gasto mensual por año"
))

for espacio, campo, titulo in zip(
    st.columns(2), ["Cuenta", "CECO"],
    ["10 cuentas con mayor gasto", "10 centros de costo con mayor gasto"]
):
    ranking = (
        vista.groupby(campo, as_index=False)[monto].sum()
        .nlargest(10, monto).sort_values(monto)
    )
    espacio.plotly_chart(px.bar(
        ranking, x=monto, y=campo, orientation="h", title=titulo
    ))

st.subheader("Detalle por cuenta contable y centro de costo")
detalle = (
    vista.groupby(["Cuenta", "CECO"], as_index=False, dropna=False)[monto]
    .sum().sort_values(monto, ascending=False)
)
st.dataframe(detalle, hide_index=True)
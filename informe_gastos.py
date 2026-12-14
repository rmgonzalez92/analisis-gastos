from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Informe de gastos", layout="wide")
st.title("Informe de gastos por cuenta contable y centro de costo")

carpeta = Path(__file__).resolve().parent / "data" / "processed"
archivos = sorted(carpeta.glob("Base_gastos_procesada_*.xlsx"), reverse=True)

if not archivos:
    st.warning(f"No se encontraron bases procesadas en {carpeta}")
    st.stop()

archivo = st.sidebar.selectbox("Base de gastos", archivos, format_func=lambda p: p.name)

@st.cache_data
def cargar_base(ruta, fecha_modificacion):
    return pd.read_excel(ruta, sheet_name="Gastos")

df = cargar_base(archivo, archivo.stat().st_mtime_ns)
monto = "Gasto real en CLP"
requeridas = {
    "Fecha documento", "Cuenta de mayor", "Nombre cuenta contable",
    "Centro de coste", "Nombre CECO", monto
}
faltantes = requeridas.difference(df.columns)
if faltantes:
    st.error("A esta base le faltan columnas: " + ", ".join(sorted(faltantes)))
    st.stop()

fechas = pd.to_datetime(df["Fecha documento"], dayfirst=True, errors="coerce")
df["Año"] = fechas.dt.year.astype("Int64")
df["Mes"] = fechas.dt.month.astype("Int64")

cuenta = df["Cuenta de mayor"].astype("string").str.strip().str.replace(
    r"\.0$", "", regex=True
)
df["Cuenta"] = cuenta.str.cat(df["Nombre cuenta contable"], sep=" · ")
centro = df["Centro de coste"].astype("string").str.strip().replace("", pd.NA)
df["CECO"] = centro.str.cat(df["Nombre CECO"], sep=" · ").fillna(df["Nombre CECO"])

if fechas.notna().any():
    st.caption(f"Última fecha de documento en la base: {fechas.max():%d/%m/%Y}")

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

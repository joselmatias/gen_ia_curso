import streamlit as st
import pandas as pd
import altair as alt

st.set_page_config(
    page_title="Directorio de Compañías",
    page_icon="🏢",
    layout="wide",
)

st.title("Directorio de Compañías – Superintendencia de Compañías, Valores y Seguros")

# ---------------------------------------------------------------------------
# Carga de datos
# ---------------------------------------------------------------------------

@st.cache_data(show_spinner="Cargando archivo Excel…")
def load_data():
    try:
        df = pd.read_excel(
            "filtrado_directorio_companias.xlsx",
            header=4,
            dtype=str,
        )
        df.dropna(how="all", inplace=True)
        df.reset_index(drop=True, inplace=True)
        # Normalizar espacios en nombres de columnas
        df.columns = df.columns.str.strip()
        return df
    except FileNotFoundError:
        return None
    except Exception as e:
        st.error(f"Error al leer el archivo: {e}")
        st.stop()

df = load_data()

if df is None:
    st.error("No se encontró el archivo `filtrado_directorio_companias.xlsx` en el directorio de trabajo.")
    st.info("Asegúrate de que el archivo esté junto a `app.py` y reinicia la app.")
    st.stop()

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def col(name):
    """Devuelve el nombre real de la columna (case-insensitive) o None."""
    for c in df.columns:
        if c.upper() == name.upper():
            return c
    return None

def safe_unique(frame, column_name):
    c = col(column_name)
    if c and c in frame.columns:
        return sorted(frame[c].dropna().unique().tolist())
    return []

def apply_filter(frame, column_name, selection):
    c = col(column_name)
    if selection and c and c in frame.columns:
        return frame[frame[c].isin(selection)]
    return frame

def apply_text_filter(frame, text):
    if not text:
        return frame
    cols_to_search = [col("NOMBRE"), col("RUC"), col("REPRESENTANTE")]
    cols_to_search = [c for c in cols_to_search if c]
    if not cols_to_search:
        return frame
    mask = pd.Series(False, index=frame.index)
    for c in cols_to_search:
        mask |= frame[c].str.contains(text, case=False, na=False)
    return frame[mask]

# ---------------------------------------------------------------------------
# Sidebar – Filtros
# ---------------------------------------------------------------------------

st.sidebar.header("Filtros")

texto_nombre = st.sidebar.text_input("Buscar por Nombre / RUC / Representante")

def sidebar_multiselect(label, column_name, frame=None):
    src = frame if frame is not None else df
    opciones = safe_unique(src, column_name)
    if not opciones:
        return []
    return st.sidebar.multiselect(label, opciones)

sel_situacion = sidebar_multiselect("Situación Legal",  "SITUACIÓN LEGAL")
sel_tipo      = sidebar_multiselect("Tipo de Compañía", "TIPO")
sel_pais      = sidebar_multiselect("País",             "PAÍS")
sel_region    = sidebar_multiselect("Región",           "REGIÓN")

# Provincia depende de la región seleccionada
df_for_provincia = apply_filter(df, "REGIÓN", sel_region)
sel_provincia = sidebar_multiselect("Provincia", "PROVINCIA", df_for_provincia)

# Cantón depende de la provincia seleccionada
df_for_canton = apply_filter(df_for_provincia, "PROVINCIA", sel_provincia)
sel_canton = sidebar_multiselect("Cantón", "CANTÓN", df_for_canton)

sel_ciiu1   = sidebar_multiselect("CIIU Nivel 1",   "CIIU NIVEL 1")
sel_balance = sidebar_multiselect("Último Balance", "ÚLTIMO BALANCE")

if st.sidebar.button("Limpiar filtros", use_container_width=True):
    st.rerun()

# ---------------------------------------------------------------------------
# Aplicar filtros
# ---------------------------------------------------------------------------

filtered = df.copy()
filtered = apply_text_filter(filtered, texto_nombre)
filtered = apply_filter(filtered, "SITUACIÓN LEGAL",  sel_situacion)
filtered = apply_filter(filtered, "TIPO",             sel_tipo)
filtered = apply_filter(filtered, "PAÍS",             sel_pais)
filtered = apply_filter(filtered, "REGIÓN",           sel_region)
filtered = apply_filter(filtered, "PROVINCIA",        sel_provincia)
filtered = apply_filter(filtered, "CANTÓN",           sel_canton)
filtered = apply_filter(filtered, "CIIU NIVEL 1",     sel_ciiu1)
filtered = apply_filter(filtered, "ÚLTIMO BALANCE",   sel_balance)

n_total    = len(df)
n_filtered = len(filtered)

# ---------------------------------------------------------------------------
# Tabs principales
# ---------------------------------------------------------------------------

tab_resumen, tab_graficos, tab_datos = st.tabs(["Resumen", "Gráficos", "Datos"])

# ══════════════════════════════════════════════════════
# TAB 1 – RESUMEN / MÉTRICAS
# ══════════════════════════════════════════════════════

with tab_resumen:
    if n_filtered == 0:
        st.warning("Ningún registro coincide con los filtros aplicados.")
    else:
        col_sit = col("SITUACIÓN LEGAL")
        col_prov = col("PROVINCIA")
        col_tipo_c = col("TIPO")

        activas   = int((filtered[col_sit].str.upper() == "ACTIVA").sum())   if col_sit  else 0
        inactivas = n_filtered - activas
        provincias_unicas = filtered[col_prov].nunique()                      if col_prov else 0
        tipos_unicos      = filtered[col_tipo_c].nunique()                    if col_tipo_c else 0

        m1, m2, m3, m4, m5 = st.columns(5)
        m1.metric("Registros filtrados", f"{n_filtered:,}",
                  delta=f"{n_filtered - n_total:,} vs total" if n_filtered != n_total else None)
        m2.metric("Activas",   f"{activas:,}")
        m3.metric("Inactivas / Otras", f"{inactivas:,}")
        m4.metric("Provincias",  f"{provincias_unicas:,}")
        m5.metric("Tipos de compañía", f"{tipos_unicos:,}")

        st.divider()

        # Gráfico rápido de situación legal en resumen
        if col_sit:
            resumen_sit = (
                filtered[col_sit]
                .fillna("Sin dato")
                .value_counts()
                .reset_index()
                .rename(columns={col_sit: "Situación", "count": "Cantidad"})
            )
            chart_sit = (
                alt.Chart(resumen_sit)
                .mark_bar()
                .encode(
                    x=alt.X("Cantidad:Q", title="Cantidad"),
                    y=alt.Y("Situación:N", sort="-x", title=""),
                    color=alt.Color("Situación:N", legend=None),
                    tooltip=["Situación", "Cantidad"],
                )
                .properties(title="Distribución por Situación Legal", height=250)
            )
            st.altair_chart(chart_sit, width="stretch")

# ══════════════════════════════════════════════════════
# TAB 2 – GRÁFICOS
# ══════════════════════════════════════════════════════

with tab_graficos:
    if n_filtered == 0:
        st.warning("Sin datos para graficar. Ajusta los filtros.")
    else:
        TOP_N = st.slider("Mostrar top N en cada gráfico", 5, 30, 10)

        col_g1, col_g2 = st.columns(2)
        col_g3, col_g4 = st.columns(2)

        def bar_chart(frame, column_name, title, color="#4C78A8"):
            c = col(column_name)
            if not c:
                return None
            data = (
                frame[c]
                .fillna("Sin dato")
                .value_counts()
                .head(TOP_N)
                .reset_index()
                .rename(columns={c: "Categoría", "count": "Cantidad"})
            )
            return (
                alt.Chart(data)
                .mark_bar(color=color)
                .encode(
                    x=alt.X("Cantidad:Q", title=""),
                    y=alt.Y("Categoría:N", sort="-x", title=""),
                    tooltip=["Categoría", "Cantidad"],
                )
                .properties(title=title, height=max(200, TOP_N * 22))
            )

        with col_g1:
            ch = bar_chart(filtered, "PROVINCIA", f"Top {TOP_N} Provincias", "#4C78A8")
            if ch:
                st.altair_chart(ch, width="stretch")
            else:
                st.info("Columna PROVINCIA no disponible.")

        with col_g2:
            ch = bar_chart(filtered, "TIPO", f"Top {TOP_N} Tipos de Compañía", "#F58518")
            if ch:
                st.altair_chart(ch, width="stretch")
            else:
                st.info("Columna TIPO no disponible.")

        with col_g3:
            ch = bar_chart(filtered, "CIIU NIVEL 1", f"Top {TOP_N} CIIU Nivel 1", "#54A24B")
            if ch:
                st.altair_chart(ch, width="stretch")
            else:
                st.info("Columna CIIU NIVEL 1 no disponible.")

        with col_g4:
            ch = bar_chart(filtered, "ÚLTIMO BALANCE", f"Top {TOP_N} Último Balance", "#B279A2")
            if ch:
                st.altair_chart(ch, width="stretch")
            else:
                st.info("Columna ÚLTIMO BALANCE no disponible.")

# ══════════════════════════════════════════════════════
# TAB 3 – DATOS
# ══════════════════════════════════════════════════════

with tab_datos:
    st.caption(f"Mostrando {n_filtered:,} de {n_total:,} registros totales.")

    if n_filtered == 0:
        st.warning("Ningún registro coincide con los filtros aplicados.")
    else:
        PAGE_SIZE = 500
        total_pages = max(1, (n_filtered - 1) // PAGE_SIZE + 1)

        if total_pages > 1:
            page = st.number_input(
                f"Página (1 – {total_pages})",
                min_value=1, max_value=total_pages, value=1, step=1,
            )
        else:
            page = 1

        start = (page - 1) * PAGE_SIZE
        end   = start + PAGE_SIZE

        st.dataframe(
            filtered.iloc[start:end].reset_index(drop=True),
            use_container_width=True,
            height=550,
        )

        @st.cache_data(show_spinner=False)
        def to_csv(frame: pd.DataFrame) -> bytes:
            return frame.to_csv(index=False).encode("utf-8-sig")

        st.download_button(
            label="Descargar resultados filtrados (.csv)",
            data=to_csv(filtered),
            file_name="resultados_filtrados.csv",
            mime="text/csv",
            use_container_width=True,
        )

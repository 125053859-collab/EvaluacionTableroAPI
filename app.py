import json
import os
import matplotlib.pyplot as plt
import pandas as pd
import requests
import streamlit as st

# ---------------------------------------------------------
# CONFIGURACIÓN DE PÁGINA
# ---------------------------------------------------------
st.set_page_config(
    page_title="Dashboard de Películas TMDB",
    page_icon="🎬",
    layout="wide",
)

# ---------------------------------------------------------
# CONFIGURACIÓN DEL TOKEN
# ---------------------------------------------------------
# El token se obtiene desde secrets.toml localmente
# o desde Secrets de Streamlit Cloud.
TOKEN = st.secrets["mi_token"]

JSON_CACHE_FILE = "respuesta.json"

# ---------------------------------------------------------
# CONFIGURACIÓN DE GÉNEROS
# ---------------------------------------------------------
GENRE_MAP = {
    28: "Acción",
    12: "Aventura",
    16: "Animación",
    35: "Comedia",
    80: "Crimen",
    99: "Documental",
    18: "Drama",
    10751: "Familia",
    14: "Fantasía",
    36: "Historia",
    27: "Terror",
    10402: "Música",
    9648: "Misterio",
    10749: "Romance",
    878: "Ciencia Ficción",
    10770: "Película de TV",
    53: "Suspense",
    10752: "Bélica",
    37: "Oeste",
}

COLOR_GREY = "#B9C3D1"
COLOR_BLUE = "#1C4C9A"

plt.rcParams["font.sans-serif"] = "DejaVu Sans"
plt.rcParams["axes.edgecolor"] = COLOR_GREY


# ---------------------------------------------------------
# CARGA Y LIMPIEZA DE DATOS
# ---------------------------------------------------------
@st.cache_data
def cargar_y_limpiar_datos():

    # Si no existe el JSON, consulta la API de TMDB.
    if not os.path.exists(JSON_CACHE_FILE):

        api_key = TOKEN

        if not api_key:
            st.error("No se encontró el token de TMDB en Secrets.")
            st.stop()

        all_movies = []

        barra = st.progress(
            0,
            text="Consultando la API de TMDB..."
        )

        for page in range(1, 13):

            url = (
                "https://api.themoviedb.org/3/discover/movie"
                f"?api_key={api_key}"
                f"&sort_by=vote_count.desc&page={page}"
            )

            respuesta = requests.get(url, timeout=30)

            if respuesta.status_code != 200:
                st.error(
                    f"Error HTTP {respuesta.status_code} "
                    "al consultar TMDB."
                )
                st.stop()

            if "json" not in (
                respuesta.headers.get("Content-Type") or ""
            ):
                st.error("La respuesta no tiene formato JSON.")
                st.stop()

            data = respuesta.json()

            all_movies.extend(data.get("results", []))

            barra.progress(
                page / 12,
                text=f"Descargando página {page} de 12..."
            )

        barra.empty()

        # Guardar los resultados en JSON.
        with open(
            JSON_CACHE_FILE,
            "w",
            encoding="utf-8"
        ) as f:
            json.dump(
                all_movies,
                f,
                ensure_ascii=False,
                indent=2
            )

    else:

        # Si ya existe el JSON, utilizar los datos guardados.
        with open(
            JSON_CACHE_FILE,
            "r",
            encoding="utf-8"
        ) as f:
            all_movies = json.load(f)

    # -----------------------------------------------------
    # ESTRUCTURAR DATAFRAME
    # -----------------------------------------------------
    raw_data = []

    for movie in all_movies:

        genre_ids = movie.get("genre_ids", [])

        genre_id = genre_ids[0] if genre_ids else None

        genre_name = GENRE_MAP.get(
            genre_id,
            "Otro"
        )

        raw_data.append({
            "title": movie.get("title"),
            "release_date": movie.get("release_date"),
            "vote_average": movie.get("vote_average"),
            "vote_count": movie.get("vote_count"),
            "popularity": movie.get("popularity"),
            "genre": genre_name,
        })

    df = pd.DataFrame(raw_data)

    registros_originales = len(df)

    nulos_iniciales = df.isnull().sum()

    # -----------------------------------------------------
    # LIMPIEZA DE DATOS
    # -----------------------------------------------------
    df_clean = df.copy()

    df_clean["vote_average"] = pd.to_numeric(
        df_clean["vote_average"],
        errors="coerce"
    )

    df_clean["vote_count"] = pd.to_numeric(
        df_clean["vote_count"],
        errors="coerce"
    )

    df_clean["popularity"] = pd.to_numeric(
        df_clean["popularity"],
        errors="coerce"
    )

    df_clean["release_date"] = pd.to_datetime(
        df_clean["release_date"],
        errors="coerce"
    )

    df_clean["year"] = df_clean["release_date"].dt.year

    df_clean = df_clean.dropna(
        subset=[
            "vote_average",
            "vote_count",
            "genre",
            "year"
        ]
    )

    df_clean["year"] = df_clean["year"].astype(int)

    stats_limpieza = {
        "originales": registros_originales,
        "finales": len(df_clean),
        "eliminados": registros_originales - len(df_clean),
        "nulos": nulos_iniciales,
    }

    return df_clean, stats_limpieza


# Ejecutar carga de datos
df_clean, stats = cargar_y_limpiar_datos()


# ---------------------------------------------------------
# BARRA LATERAL: FILTROS INTERACTIVOS
# ---------------------------------------------------------
st.sidebar.header("Filtros del Dashboard")

generos_disponibles = sorted(
    df_clean["genre"].unique()
)

generos_seleccionados = st.sidebar.multiselect(
    "Filtrar por género:",
    options=generos_disponibles,
    default=generos_disponibles,
)

anio_min = int(df_clean["year"].min())
anio_max = int(df_clean["year"].max())

rango_anios = st.sidebar.slider(
    "Rango de años de estreno:",
    min_value=anio_min,
    max_value=anio_max,
    value=(max(1995, anio_min), anio_max),
)


# ---------------------------------------------------------
# APLICAR FILTROS
# ---------------------------------------------------------
df_filtrado = df_clean[
    (df_clean["genre"].isin(generos_seleccionados))
    & (
        df_clean["year"].between(
            rango_anios[0],
            rango_anios[1]
        )
    )
]


# ---------------------------------------------------------
# ENCABEZADO Y MÉTRICAS PRINCIPALES
# ---------------------------------------------------------
st.title("🎬 Análisis de Películas Más Votadas (TMDB)")

st.markdown(
    "Dashboard interactivo basado en las películas "
    "con mayor cantidad de votos en The Movie Database."
)

if df_filtrado.empty:
    st.warning(
        "No hay películas que coincidan con los filtros seleccionados."
    )
    st.stop()


col_kpi1, col_kpi2, col_kpi3, col_kpi4 = st.columns(4)

col_kpi1.metric(
    "Películas mostradas",
    f"{len(df_filtrado)}"
)

col_kpi2.metric(
    "Calificación promedio",
    f"{df_filtrado['vote_average'].mean():.2f} / 10"
)

col_kpi3.metric(
    "Promedio de votos",
    f"{int(df_filtrado['vote_count'].mean()):,}"
)

genero_top = (
    df_filtrado.groupby("genre")["vote_average"]
    .mean()
    .idxmax()
)

col_kpi4.metric(
    "Género mejor calificado",
    genero_top
)

st.divider()


# ---------------------------------------------------------
# CUADRÍCULA DE GRÁFICAS (2x2)
# ---------------------------------------------------------
fila1_col1, fila1_col2 = st.columns(2)


# ---------------------------------------------------------
# GRÁFICA 1: DISTRIBUCIÓN
# ---------------------------------------------------------
with fila1_col1:

    st.subheader("1. Distribución de Calificaciones")

    fig1, ax1 = plt.subplots(figsize=(8, 5))

    ax1.hist(
        df_filtrado["vote_average"],
        bins=15,
        color=COLOR_BLUE,
        edgecolor="white",
        alpha=0.9,
    )

    ax1.set_title(
        "La mayoría de las películas se concentran "
        "entre 7.0 y 8.3 de calificación",
        fontsize=10,
        pad=12,
        fontweight="bold",
    )

    ax1.set_xlabel(
        "Calificación promedio de usuarios (0 - 10 puntos)"
    )

    ax1.set_ylabel("Cantidad de películas")

    ax1.grid(
        axis="y",
        linestyle="--",
        alpha=0.5
    )

    st.pyplot(fig1)

    plt.close(fig1)


# ---------------------------------------------------------
# GRÁFICA 2: COMPARACIÓN POR GÉNERO
# ---------------------------------------------------------
with fila1_col2:

    st.subheader("2. Comparación por Género (Top 6)")

    top_genres = (
        df_filtrado["genre"]
        .value_counts()
        .head(6)
        .index
    )

    df_genres = (
        df_filtrado[
            df_filtrado["genre"].isin(top_genres)
        ]
        .groupby("genre")["vote_average"]
        .mean()
        .reset_index()
        .sort_values(
            by="vote_average",
            ascending=True
        )
    )

    colors = [
        COLOR_BLUE
        if g == df_genres.iloc[-1]["genre"]
        else COLOR_GREY
        for g in df_genres["genre"]
    ]

    fig2, ax2 = plt.subplots(figsize=(8, 5))

    bars = ax2.barh(
        df_genres["genre"],
        df_genres["vote_average"],
        color=colors,
        height=0.65
    )

    ax2.set_title(
        f"El género {df_genres.iloc[-1]['genre']} "
        "alcanza la mayor satisfacción promedio",
        fontsize=10,
        pad=12,
        fontweight="bold",
    )

    ax2.set_xlabel(
        "Calificación promedio (0 - 10 puntos)"
    )

    ax2.set_ylabel("Género cinematográfico")

    ax2.set_xlim(0, 10)

    for bar in bars:

        ax2.text(
            bar.get_width() + 0.1,
            bar.get_y() + bar.get_height() / 2,
            f"{bar.get_width():.2f}",
            va="center",
            fontsize=9,
        )

    st.pyplot(fig2)

    plt.close(fig2)


fila2_col1, fila2_col2 = st.columns(2)


# ---------------------------------------------------------
# GRÁFICA 3: RELACIÓN VOTOS VS. CALIFICACIÓN
# ---------------------------------------------------------
with fila2_col1:

    st.subheader("3. Relación Votos vs. Calificación")

    fig3, ax3 = plt.subplots(figsize=(8, 5))

    ax3.scatter(
        df_filtrado["vote_count"],
        df_filtrado["vote_average"],
        color=COLOR_BLUE,
        alpha=0.6,
        edgecolors="none",
    )

    ax3.set_title(
        "Gran cantidad de votos no asegura "
        "una calificación superior a 8 puntos",
        fontsize=10,
        pad=12,
        fontweight="bold",
    )

    ax3.set_xlabel(
        "Total de votos recibidos (Número de personas)"
    )

    ax3.set_ylabel(
        "Calificación promedio (0 - 10 puntos)"
    )

    ax3.grid(
        True,
        linestyle="--",
        alpha=0.5
    )

    st.pyplot(fig3)

    plt.close(fig3)


# ---------------------------------------------------------
# GRÁFICA 4: EVOLUCIÓN HISTÓRICA
# ---------------------------------------------------------
with fila2_col2:

    st.subheader("4. Evolución Histórica de Calificaciones")

    df_year = (
        df_filtrado.groupby("year")["vote_average"]
        .mean()
        .reset_index()
    )

    fig4, ax4 = plt.subplots(figsize=(8, 5))

    ax4.plot(
        df_year["year"],
        df_year["vote_average"],
        marker="o",
        color=COLOR_BLUE,
        linewidth=2.5,
        markersize=5,
    )

    ax4.set_title(
        "La calificación promedio de los estrenos "
        "se mantiene cercana a 7.5 puntos",
        fontsize=10,
        pad=12,
        fontweight="bold",
    )

    ax4.set_xlabel("Año de estreno")

    ax4.set_ylabel(
        "Calificación promedio (0 - 10 puntos)"
    )

    ax4.grid(
        True,
        linestyle="--",
        alpha=0.5
    )

    st.pyplot(fig4)

    plt.close(fig4)


st.divider()


# ---------------------------------------------------------
# DOCUMENTACIÓN DE LIMPIEZA Y EXPLORACIÓN
# ---------------------------------------------------------
with st.expander("📋 Ver Documentación de Limpieza de Datos"):

    st.write(
        f"- **Registros originales cargados:** "
        f"{stats['originales']}"
    )

    st.write(
        f"- **Filas eliminadas por datos faltantes:** "
        f"{stats['eliminados']}"
    )

    st.write(
        f"- **Registros finales utilizables:** "
        f"{stats['finales']}"
    )

    st.write(
        "**Conteo de valores nulos iniciales por columna:**"
    )

    st.dataframe(
        stats["nulos"].rename("Valores nulos")
    )


with st.expander("🔍 Explorar Dataset Filtrado"):

    st.dataframe(
        df_filtrado[
            [
                "title",
                "genre",
                "year",
                "vote_average",
                "vote_count",
                "popularity"
            ]
        ].sort_values(
            by="vote_count",
            ascending=False
        ),
        use_container_width=True,
    )

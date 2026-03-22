"""Dashboard interactivo de Competitive Intelligence para Rappi.

Uso:
    streamlit run dashboard.py
"""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from analysis.data import load_data as _load_data_core

PLATFORM_COLORS = {
    "rappi": "#FF441F",
    "uber_eats": "#06C167",
    "didi_food": "#FF8C00",
}


@st.cache_data
def load_data() -> pd.DataFrame:
    return _load_data_core()


st.set_page_config(
    page_title="Rappi Competitive Intelligence",
    page_icon="📊",
    layout="wide",
)

df = load_data()

if df.empty:
    st.error("No se encontraron datos en output/competitor_data.csv. Ejecuta el scraper primero.")
    st.stop()

df_ok = df[df["available"] == True].copy()

st.title("📊 Dashboard de Inteligencia Competitiva")
st.markdown("**Rappi vs Competencia** — Analisis de precios, tiempos de entrega y promociones en Mexico")

col1, col2, col3, col4 = st.columns(4)
col1.metric("Registros totales", len(df))
col2.metric("Plataformas", df["platform"].nunique())
col3.metric("Ciudades", df["ciudad"].nunique())
col4.metric("Tasa de exito", f"{len(df_ok)/len(df)*100:.0f}%")

st.divider()

st.header("1. Posicionamiento de Precios")

if not df_ok.empty and "item_price" in df_ok.columns:
    col_a, col_b = st.columns(2)

    with col_a:
        price_avg = df_ok.groupby("platform")["item_price"].mean().reset_index()
        price_avg.columns = ["Plataforma", "Precio Promedio (MXN)"]
        fig = px.bar(
            price_avg,
            x="Plataforma", y="Precio Promedio (MXN)",
            color="Plataforma",
            color_discrete_map=PLATFORM_COLORS,
            title="Precio promedio del articulo por plataforma",
        )
        st.plotly_chart(fig, width="stretch")

    with col_b:
        group_col = "restaurant_query" if "restaurant_query" in df_ok.columns else "restaurant_name"
        price_rest = df_ok.groupby([group_col, "platform"])["item_price"].mean().reset_index()
        price_rest.columns = ["Restaurante", "Plataforma", "Precio (MXN)"]
        fig2 = px.bar(
            price_rest,
            x="Restaurante", y="Precio (MXN)",
            color="Plataforma", barmode="group",
            color_discrete_map=PLATFORM_COLORS,
            title="Precio por restaurante y plataforma",
        )
        st.plotly_chart(fig2, width="stretch")

    rappi_avg = df_ok[df_ok["platform"] == "rappi"]["item_price"].mean()
    others_avg = df_ok[df_ok["platform"] != "rappi"]["item_price"].mean()
    if pd.notna(rappi_avg) and pd.notna(others_avg) and others_avg > 0:
        diff_pct = ((rappi_avg - others_avg) / others_avg) * 100
        if diff_pct > 0:
            st.warning(f"⚠️ Rappi es **{diff_pct:.1f}% mas caro** que la competencia en promedio")
        else:
            st.success(f"✅ Rappi es **{abs(diff_pct):.1f}% mas barato** que la competencia en promedio")

st.divider()

st.header("2. Ventaja Operacional — Tiempos de Entrega")

if not df_ok.empty and "eta_minutes" in df_ok.columns:
    col_a, col_b = st.columns(2)

    with col_a:
        eta_data = df_ok.dropna(subset=["eta_minutes"])
        if not eta_data.empty:
            fig3 = px.box(
                eta_data,
                x="platform", y="eta_minutes",
                color="platform",
                color_discrete_map=PLATFORM_COLORS,
                title="Distribucion de tiempos de entrega (min)",
                labels={"platform": "Plataforma", "eta_minutes": "ETA (min)"},
            )
            st.plotly_chart(fig3, width="stretch")

    with col_b:
        eta_avg = eta_data.groupby("platform")["eta_minutes"].agg(["mean", "min", "max"]).round(1)
        eta_avg.columns = ["Promedio (min)", "Minimo", "Maximo"]
        st.markdown("**Resumen de ETA por plataforma**")
        st.dataframe(eta_avg, width="stretch")

    rappi_eta = df_ok[df_ok["platform"] == "rappi"]["eta_minutes"].mean()
    others_eta = df_ok[df_ok["platform"] != "rappi"]["eta_minutes"].mean()
    if pd.notna(rappi_eta) and pd.notna(others_eta):
        diff = rappi_eta - others_eta
        if diff > 0:
            st.warning(f"⚠️ Rappi tarda **{diff:.0f} minutos mas** que la competencia en promedio")
        else:
            st.success(f"✅ Rappi es **{abs(diff):.0f} minutos mas rapido** que la competencia")

st.divider()

st.header("3. Estructura de Fees")

if not df_ok.empty:
    fee_data = df_ok.groupby("platform").agg(
        delivery_fee_avg=("delivery_fee", "mean"),
        service_fee_avg=("service_fee", "mean"),
    ).round(2).reset_index()

    fig4 = go.Figure()
    fig4.add_trace(go.Bar(
        name="Costo de Envio",
        x=fee_data["platform"],
        y=fee_data["delivery_fee_avg"],
        marker_color="#4ECDC4",
    ))
    fig4.add_trace(go.Bar(
        name="Comision de Servicio",
        x=fee_data["platform"],
        y=fee_data["service_fee_avg"],
        marker_color="#FF6B6B",
    ))
    fig4.update_layout(
        barmode="stack",
        title="Fees promedio por plataforma (MXN)",
        xaxis_title="Plataforma",
        yaxis_title="Fee (MXN)",
    )
    st.plotly_chart(fig4, width="stretch")

st.divider()

st.header("4. Estrategia Promocional")

if "promotions" in df_ok.columns:
    promo_df = df_ok[df_ok["promotions"].notna() & (df_ok["promotions"].str.strip() != "")]

    col_a, col_b = st.columns(2)
    with col_a:
        promo_count = promo_df.groupby("platform").size().reset_index(name="Promociones Activas")
        promo_count.columns = ["Plataforma", "Promociones Activas"]
        fig5 = px.pie(
            promo_count,
            values="Promociones Activas",
            names="Plataforma",
            color="Plataforma",
            color_discrete_map=PLATFORM_COLORS,
            title="Distribucion de promociones por plataforma",
        )
        st.plotly_chart(fig5, width="stretch")

    with col_b:
        st.markdown("**Ejemplos de promociones por plataforma**")
        for platform in promo_df["platform"].unique():
            plat_promos = promo_df[promo_df["platform"] == platform]["promotions"].unique()
            with st.expander(f"📣 {platform} ({len(plat_promos)} variantes)"):
                for p in plat_promos[:5]:
                    st.markdown(f"- {p[:150]}")

st.divider()

st.header("5. Variabilidad Geografica")

if not df_ok.empty and df_ok["ciudad"].nunique() > 1:
    price_geo = df_ok.groupby(["ciudad", "platform"])["item_price"].mean().reset_index()
    price_geo.columns = ["Ciudad", "Plataforma", "Precio Promedio"]

    fig6 = px.bar(
        price_geo,
        x="Ciudad", y="Precio Promedio",
        color="Plataforma", barmode="group",
        color_discrete_map=PLATFORM_COLORS,
        title="Precio promedio por ciudad y plataforma",
    )
    st.plotly_chart(fig6, width="stretch")
else:
    st.info("Se necesitan datos de multiples ciudades para este analisis. Ejecuta el scraper con mas ubicaciones (--locations 20).")

st.divider()

st.header("🎯 Top 5 Insights Accionables")


def insight_card(number: int, hallazgo: str, impacto: str, recomendacion: str) -> None:
    st.markdown(f"""
### Insight #{number}
**🔍 Hallazgo:** {hallazgo}

**💥 Impacto:** {impacto}

**✅ Recomendacion:** {recomendacion}
---
""")


insights = []

if pd.notna(rappi_avg) and pd.notna(others_avg) and others_avg > 0:
    diff_pct = ((rappi_avg - others_avg) / others_avg) * 100
    if diff_pct > 0:
        insights.append((
            f"Rappi es {diff_pct:.0f}% mas caro que la competencia en promedio (${rappi_avg:.0f} vs ${others_avg:.0f} MXN)",
            "Usuarios sensibles al precio podrian migrar a plataformas mas baratas, especialmente en pedidos frecuentes",
            "Revisar pricing de items populares y considerar ajustes en los restaurantes con mayor diferencial",
        ))
    else:
        insights.append((
            f"Rappi es {abs(diff_pct):.0f}% mas barato que la competencia (${rappi_avg:.0f} vs ${others_avg:.0f} MXN)",
            "Ventaja competitiva en precio que se puede usar como diferenciador en marketing",
            "Comunicar ventaja de precio en campanas de adquisicion de usuarios",
        ))

if pd.notna(rappi_eta) and pd.notna(others_eta):
    diff = rappi_eta - others_eta
    if abs(diff) > 1:
        if diff > 0:
            insights.append((
                f"Los tiempos de entrega de Rappi son {diff:.0f} minutos mas lentos ({rappi_eta:.0f} vs {others_eta:.0f} min)",
                "El tiempo de entrega es uno de los factores principales en la decision del usuario",
                "Optimizar asignacion de repartidores y rutas en zonas con mayor diferencial de ETA",
            ))
        else:
            insights.append((
                f"Rappi entrega {abs(diff):.0f} minutos mas rapido que la competencia ({rappi_eta:.0f} vs {others_eta:.0f} min)",
                "Ventaja operacional que mejora la experiencia de usuario y la retencion",
                "Destacar velocidad de entrega en la comunicacion al usuario dentro de la app",
            ))

rappi_fee = df_ok[df_ok["platform"] == "rappi"]["delivery_fee"].mean()
others_fee = df_ok[df_ok["platform"] != "rappi"]["delivery_fee"].mean()
if pd.notna(rappi_fee) and pd.notna(others_fee):
    if rappi_fee == 0 and others_fee == 0:
        insights.append((
            "Todas las plataformas ofrecen envio gratis en las zonas analizadas",
            "El delivery fee no es un diferenciador actual — la competencia es en otros ejes (precio, ETA, promos)",
            "Monitorear si la competencia empieza a cobrar envio para ajustar estrategia",
        ))
    elif rappi_fee > others_fee:
        insights.append((
            f"Rappi cobra ${rappi_fee:.0f} de envio vs ${others_fee:.0f} de la competencia",
            "El fee de envio es visible al usuario y afecta directamente la conversion",
            "Considerar subsidiar delivery fee en zonas con mayor abandono de carrito",
        ))

rappi_promos = len(promo_df[promo_df["platform"] == "rappi"]) if "promotions" in df_ok.columns else 0
others_promos = len(promo_df[promo_df["platform"] != "rappi"]) if "promotions" in df_ok.columns else 0
if rappi_promos > 0 or others_promos > 0:
    insights.append((
        f"Rappi tiene {rappi_promos} promociones activas vs {others_promos} de la competencia",
        "Las promociones son un driver clave de conversion y frecuencia de uso",
        "Analizar tipos de promo de la competencia (2x1, envio gratis, descuentos %) y replicar las mas efectivas",
    ))

rappi_total = df_ok[df_ok["platform"] == "rappi"]["total_price"].mean()
others_total = df_ok[df_ok["platform"] != "rappi"]["total_price"].mean()
if pd.notna(rappi_total) and pd.notna(others_total) and others_total > 0:
    diff_total = ((rappi_total - others_total) / others_total) * 100
    insights.append((
        f"El precio total (producto + fees) de Rappi es ${rappi_total:.0f} vs ${others_total:.0f} de la competencia ({diff_total:+.0f}%)",
        "El precio final es lo que realmente paga el usuario — es la metrica mas importante para la decision de compra",
        "Optimizar la estructura de precios total (no solo item price) para ser competitivos en el costo final al usuario",
    ))

for i, (hallazgo, impacto, rec) in enumerate(insights[:5], 1):
    insight_card(i, hallazgo, impacto, rec)

st.header("📋 Tabla de Datos Completa")
st.dataframe(
    df.style.format({"item_price": "${:.2f}", "delivery_fee": "${:.2f}", "total_price": "${:.2f}"},
                     na_rep="-"),
    width="stretch",
    height=400,
)

st.divider()
st.caption(f"Datos: {len(df)} registros | Fuente: Scraping automatizado de Rappi, Uber Eats | output/competitor_data.csv")

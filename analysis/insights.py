"""
Competitive analysis module — Business insights.

Generates insights from the scraped data and prints a formatted report.

Usage:
    python -m analysis.insights
"""

import pandas as pd

from analysis.data import load_data, export_summary

# ---------------------------------------------------------------------------
# Insight functions
# ---------------------------------------------------------------------------

def price_by_platform(df: pd.DataFrame) -> pd.DataFrame:
    """a. Average item price by platform."""
    if df.empty or "item_price" not in df.columns:
        return pd.DataFrame()
    result = (
        df.groupby("platform")["item_price"]
        .agg(["mean", "median", "count"])
        .rename(columns={"mean": "precio_promedio", "median": "precio_mediana", "count": "registros"})
        .round(2)
    )
    return result


def delivery_fee_by_platform(df: pd.DataFrame) -> pd.DataFrame:
    """b. Average delivery fee by platform."""
    if df.empty or "delivery_fee" not in df.columns:
        return pd.DataFrame()
    result = (
        df.groupby("platform")["delivery_fee"]
        .agg(["mean", "min", "max"])
        .rename(columns={"mean": "envio_promedio", "min": "envio_min", "max": "envio_max"})
        .round(2)
    )
    return result


def eta_by_platform(df: pd.DataFrame) -> pd.DataFrame:
    """c. Average estimated delivery time by platform."""
    if df.empty or "eta_minutes" not in df.columns:
        return pd.DataFrame()
    result = (
        df.groupby("platform")["eta_minutes"]
        .agg(["mean", "min", "max"])
        .rename(columns={"mean": "eta_promedio_min", "min": "eta_min", "max": "eta_max"})
        .round(1)
    )
    return result


def price_by_zone(df: pd.DataFrame) -> pd.DataFrame:
    """d. Average price by city and platform."""
    if df.empty or "item_price" not in df.columns:
        return pd.DataFrame()
    result = (
        df.groupby(["ciudad", "platform"])["item_price"]
        .mean()
        .round(2)
        .unstack(fill_value=0)
    )
    return result


def availability_rate(df: pd.DataFrame) -> pd.DataFrame:
    """e. Availability rate by platform."""
    if df.empty or "available" not in df.columns:
        return pd.DataFrame()
    result = (
        df.groupby("platform")["available"]
        .agg(
            total="count",
            disponibles="sum",
        )
    )
    result["tasa_disponibilidad_%"] = (result["disponibles"] / result["total"] * 100).round(1)
    return result


def promotions_summary(df: pd.DataFrame) -> pd.DataFrame:
    """f. Active promotions summary by platform."""
    if df.empty or "promotions" not in df.columns:
        return pd.DataFrame()

    promo_df = df[df["promotions"].notna() & (df["promotions"].astype(str).str.strip() != "")]
    if promo_df.empty:
        return pd.DataFrame(columns=["plataforma", "num_promociones", "ejemplos"])

    result = (
        promo_df.groupby("platform")["promotions"]
        .agg(
            num_promociones="count",
            ejemplos=lambda x: " | ".join(x.unique()[:5]),
        )
        .reset_index()
        .rename(columns={"platform": "plataforma"})
    )
    return result


def total_price_by_platform(df: pd.DataFrame) -> pd.DataFrame:
    """g. Average total price (item + delivery + service) by platform."""
    if df.empty or "total_price" not in df.columns:
        return pd.DataFrame()
    result = (
        df.groupby("platform")["total_price"]
        .agg(["mean", "median", "min", "max"])
        .rename(columns={
            "mean": "total_promedio",
            "median": "total_mediana",
            "min": "total_min",
            "max": "total_max",
        })
        .round(2)
    )
    return result


# ---------------------------------------------------------------------------
# Formatted report
# ---------------------------------------------------------------------------

def _section(title: str) -> None:
    print(f"\n{'=' * 60}")
    print(f"  {title}")
    print(f"{'=' * 60}")


def print_insights(df: pd.DataFrame) -> None:
    """Print a formatted insights report to the console."""

    if df.empty:
        print("\n[!] No hay datos suficientes para generar insights.\n")
        return

    total_rows = len(df)
    platforms = df["platform"].nunique()
    cities = df["ciudad"].nunique()
    print(f"\nDatos cargados: {total_rows} registros, {platforms} plataformas, {cities} ciudades.")

    # a) Price by platform
    _section("a) Precio del articulo por plataforma")
    pp = price_by_platform(df)
    if not pp.empty:
        print(pp.to_string())
    else:
        print("  Sin datos de precios.")

    # b) Delivery fee by platform
    _section("b) Tarifa de envio por plataforma")
    dl = delivery_fee_by_platform(df)
    if not dl.empty:
        print(dl.to_string())
    else:
        print("  Sin datos de envio.")

    # c) ETA by platform
    _section("c) Tiempo de entrega (ETA) por plataforma")
    et = eta_by_platform(df)
    if not et.empty:
        print(et.to_string())
    else:
        print("  Sin datos de ETA.")

    # d) Price by zone
    _section("d) Precio promedio por zona y plataforma")
    pz = price_by_zone(df)
    if not pz.empty:
        print(pz.to_string())
    else:
        print("  Sin datos por zona.")

    # e) Availability
    _section("e) Tasa de disponibilidad por plataforma")
    av = availability_rate(df)
    if not av.empty:
        print(av.to_string())
    else:
        print("  Sin datos de disponibilidad.")

    # f) Promotions
    _section("f) Promociones activas por plataforma")
    pr = promotions_summary(df)
    if not pr.empty:
        print(pr.to_string(index=False))
    else:
        print("  No se detectaron promociones.")

    # g) Total price
    _section("g) Precio total (articulo + envio + servicio) por plataforma")
    tp = total_price_by_platform(df)
    if not tp.empty:
        print(tp.to_string())
    else:
        print("  Sin datos de precio total.")

    print(f"\n{'=' * 60}")
    print("  Fin del reporte")
    print(f"{'=' * 60}\n")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    print("=" * 60)
    print("  ANALISIS COMPETITIVO - Insights de Datos Scrapeados")
    print("=" * 60)

    df = load_data()
    print_insights(df)
    export_summary(df)


if __name__ == "__main__":
    main()

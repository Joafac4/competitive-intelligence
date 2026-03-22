"""
Data utilities for competitive analysis.

Handles loading the scraped CSV, detecting cities from addresses,
cleaning data types, and exporting summary CSVs.

Usage:
    from analysis.data import load_data, export_summary
"""

from pathlib import Path

import pandas as pd

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_CSV = BASE_DIR / "output" / "competitor_data.csv"
OUTPUT_CSV = BASE_DIR / "output" / "insights_summary.csv"

# ---------------------------------------------------------------------------
# City detection mapping
# ---------------------------------------------------------------------------
CITY_KEYWORDS: dict[str, str] = {
    "CDMX": "CDMX",
    "Ciudad de Mexico": "CDMX",
    "Ciudad de México": "CDMX",
    "Monterrey": "Monterrey",
    "San Pedro Garza": "Monterrey",
    "Guadalajara": "Guadalajara",
    "Zapopan": "Guadalajara",
    "Puebla": "Puebla",
    "Tijuana": "Tijuana",
    "Merida": "Merida",
    "Mérida": "Merida",
    "Cancun": "Cancun",
    "Cancún": "Cancun",
    "Querétaro": "Queretaro",
    "Queretaro": "Queretaro",
    "León": "Leon",
    "Leon": "Leon",
}


def detect_city(address: str) -> str:
    """Detect the city from a search address string."""
    if not isinstance(address, str):
        return "Desconocida"
    for keyword, city in CITY_KEYWORDS.items():
        if keyword.lower() in address.lower():
            return city
    return "Otra"


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

def load_data() -> pd.DataFrame:
    """Read the consolidated CSV and add a city column."""
    if not INPUT_CSV.exists():
        print(f"[!] No se encontro el archivo: {INPUT_CSV}")
        return pd.DataFrame()

    df = pd.read_csv(INPUT_CSV, encoding="utf-8-sig")

    if df.empty:
        print("[!] El archivo CSV esta vacio.")
        return df

    # Ensure numeric types
    numeric_cols = ["item_price", "delivery_fee", "service_fee", "total_price", "eta_minutes"]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # Boolean column
    if "available" in df.columns:
        df["available"] = df["available"].astype(str).str.strip().str.lower().map(
            {"true": True, "false": False, "1": True, "0": False}
        )

    # Detect city
    if "address_query" in df.columns:
        df["ciudad"] = df["address_query"].apply(detect_city)
    else:
        df["ciudad"] = "Desconocida"

    return df


# ---------------------------------------------------------------------------
# Summary building and export
# ---------------------------------------------------------------------------

def build_summary_df(df: pd.DataFrame) -> pd.DataFrame:
    """Build a consolidated summary DataFrame for export."""
    if df.empty:
        return pd.DataFrame()

    rows: list[dict] = []

    # Per platform: price, delivery fee, eta, availability, total price
    for platform, grp in df.groupby("platform"):
        row: dict = {"plataforma": platform}

        row["precio_articulo_promedio"] = grp["item_price"].mean() if "item_price" in grp.columns else None
        row["precio_articulo_mediana"] = grp["item_price"].median() if "item_price" in grp.columns else None
        row["envio_promedio"] = grp["delivery_fee"].mean() if "delivery_fee" in grp.columns else None
        row["servicio_promedio"] = grp["service_fee"].mean() if "service_fee" in grp.columns else None
        row["total_promedio"] = grp["total_price"].mean() if "total_price" in grp.columns else None
        row["eta_promedio_min"] = grp["eta_minutes"].mean() if "eta_minutes" in grp.columns else None

        if "available" in grp.columns:
            total = len(grp)
            disponibles = grp["available"].sum() if grp["available"].dtype == bool else 0
            row["tasa_disponibilidad_%"] = round(disponibles / total * 100, 1) if total > 0 else 0
        else:
            row["tasa_disponibilidad_%"] = None

        if "promotions" in grp.columns:
            promos = grp["promotions"].dropna()
            promos = promos[promos.astype(str).str.strip() != ""]
            row["num_promociones"] = len(promos)
            row["ejemplo_promocion"] = promos.iloc[0] if len(promos) > 0 else ""
        else:
            row["num_promociones"] = 0
            row["ejemplo_promocion"] = ""

        row["registros"] = len(grp)
        rows.append(row)

    summary = pd.DataFrame(rows)

    # Round numeric columns
    num_cols = [
        "precio_articulo_promedio", "precio_articulo_mediana",
        "envio_promedio", "servicio_promedio", "total_promedio", "eta_promedio_min",
    ]
    for col in num_cols:
        if col in summary.columns:
            summary[col] = summary[col].round(2)

    return summary


def export_summary(df: pd.DataFrame) -> None:
    """Export the summary to CSV."""
    summary = build_summary_df(df)
    if summary.empty:
        print("[!] No hay datos para exportar.")
        return

    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    summary.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")
    print(f"[OK] Resumen exportado a: {OUTPUT_CSV}")

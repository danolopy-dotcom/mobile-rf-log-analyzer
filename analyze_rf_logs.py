import pandas as pd
import numpy as np
from scipy import stats
import folium

# Seuils d'ingénierie RF (Critères PASS / FAIL pour la qualité de couverture LTE/4G)
RF_THRESHOLDS = {
    "Level_min_dBm": -110.0,  # RSRP < -110 dBm : zone de faible couverture (dead zone)
    "Qual_min_dB": -15.0,     # RSRQ < -15 dB : forte interférence sur le canal
    "SNR_min_dB": 0.0,        # SNR < 0 dB : bruit supérieur au signal utile
}

def load_gnettrack_log(filepath: str) -> pd.DataFrame:
    """Charge et nettoie un journal terrain G-NetTrack (.txt tabulé à 200+ colonnes)."""
    df = pd.read_csv(filepath, sep="\t", low_memory=False)

    # Sélection des colonnes RF et GPS pertinentes parmi les 200+ colonnes brutes
    useful_cols = [
        "Timestamp", "Longitude", "Latitude", "Speed", "Operatorname",
        "CellID", "PSC", "NetworkMode", "Level", "Qual", "SNR",
        "DL_bitrate", "UL_bitrate", "EVENT"
    ]
    available_cols = [c for c in useful_cols if c in df.columns]
    df = df[available_cols].copy()

    # Conversion des mesures radiofréquences en valeurs numériques (les '-' deviennent NaN)
    numeric_cols = ["Longitude", "Latitude", "Speed", "Level", "Qual", "SNR", "DL_bitrate", "UL_bitrate"]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    return df.dropna(subset=["Longitude", "Latitude", "Level"]).reset_index(drop=True)

def evaluate_rf_quality(df: pd.DataFrame) -> pd.DataFrame:
    """Évalue les critères PASS/FAIL et détecte les changements de cellule (handovers)."""
    df = df.copy()

    # Détection des basculements d'antenne (changement de CellID ou PSC)
    df["Handover_Event"] = (df["CellID"] != df["CellID"].shift(1)) & (df.index > 0)

    # Vérification automatique des seuils RF
    fail_cond = (
        (df["Level"] < RF_THRESHOLDS["Level_min_dBm"])
        | (df["Qual"] < RF_THRESHOLDS["Qual_min_dB"])
        | (df["SNR"] < RF_THRESHOLDS["SNR_min_dB"])
    )
    df["RF_Status"] = np.where(fail_cond, "FAIL", "PASS")

    # Génération du diagnostic précis pour chaque ligne en échec
    def get_diagnostic(row):
        issues = []
        if pd.notna(row["Level"]) and row["Level"] < RF_THRESHOLDS["Level_min_dBm"]:
            issues.append(f"Low Signal Level ({row['Level']} dBm)")
        if pd.notna(row["Qual"]) and row["Qual"] < RF_THRESHOLDS["Qual_min_dB"]:
            issues.append(f"Poor Signal Quality ({row['Qual']} dB)")
        if pd.notna(row["SNR"]) and row["SNR"] < RF_THRESHOLDS["SNR_min_dB"]:
            issues.append(f"Low SNR ({row['SNR']} dB)")
        return "; ".join(issues) if issues else "Nominal"

    df["Diagnostic"] = df.apply(get_diagnostic, axis=1)
    return df

def compute_rf_statistics(df: pd.DataFrame) -> pd.DataFrame:
    """Calcule les indicateurs statistiques RF (moyenne, médiane, écart-type, Z-score)."""
    metrics = ["Level", "Qual", "SNR", "DL_bitrate", "UL_bitrate"]
    stats_rows = []

    for m in metrics:
        if m not in df.columns:
            continue
        series = df[m].dropna()
        if len(series) < 2:
            continue
        arr = series.to_numpy()
        z_scores = np.abs(stats.zscore(arr)) if np.std(arr) > 0 else np.zeros_like(arr)

        stats_rows.append({
            "RF_Metric": m,
            "Sample_Count": len(arr),
            "Mean": round(float(np.mean(arr)), 2),
            "Median": round(float(np.median(arr)), 2),
            "Std_Dev": round(float(np.std(arr, ddof=1)), 2),
            "Min": round(float(np.min(arr)), 2),
            "Max": round(float(np.max(arr)), 2),
            "Anomalies_Z_gt_2_5": int(np.sum(z_scores > 2.5)),
        })

    return pd.DataFrame(stats_rows)

def generate_coverage_map(df: pd.DataFrame, output_html: str = "rf_coverage_map.html"):
    """Crée une carte GPS interactive colorée selon le statut PASS (vert) ou FAIL (rouge)."""
    center_lat = df["Latitude"].mean()
    center_lon = df["Longitude"].mean()
    m = folium.Map(location=[center_lat, center_lon], zoom_start=15)

    for _, row in df.iterrows():
        color = "green" if row["RF_Status"] == "PASS" else "red"
        popup_html = (
            f"<b>Time:</b> {row['Timestamp']}<br>"
            f"<b>Tech:</b> {row.get('NetworkMode', 'N/A')} | <b>CellID:</b> {row['CellID']}<br>"
            f"<b>Level (RSRP):</b> {row['Level']} dBm<br>"
            f"<b>Qual (RSRQ):</b> {row['Qual']} dB | <b>SNR:</b> {row['SNR']} dB<br>"
            f"<b>Status:</b> {row['RF_Status']} ({row['Diagnostic']})"
        )
        folium.CircleMarker(
            location=[row["Latitude"], row["Longitude"]],
            radius=6,
            color=color,
            fill=True,
            fill_opacity=0.8,
            popup=folium.Popup(popup_html, max_width=260),
        ).add_to(m)

    m.save(output_html)

def main():
    input_file = "sample_gnettrack_log.txt"
    print(f"Chargement du journal terrain : {input_file}...")

    df_clean = load_gnettrack_log(input_file)
    df_analyzed = evaluate_rf_quality(df_clean)
    df_stats = compute_rf_statistics(df_analyzed)

    # Exportation au format haute performance Apache Parquet + Rapport Excel multi-onglets
    df_analyzed.to_parquet("rf_analyzed_data.parquet", index=False)
    with pd.ExcelWriter("rf_drive_test_report.xlsx", engine="openpyxl") as writer:
        df_analyzed.to_excel(writer, sheet_name="Drive_Test_Results", index=False)
        df_stats.to_excel(writer, sheet_name="Statistical_Summary", index=False)

    generate_coverage_map(df_analyzed)

    pass_rate = (df_analyzed["RF_Status"] == "PASS").mean() * 100
    handovers = int(df_analyzed["Handover_Event"].sum())
    print(f"Traitement terminé : {len(df_analyzed)} points de mesure analysés.")
    print(f"Taux de conformité RF (PASS) : {pass_rate:.1f}% | Handovers détectés : {handovers}")
    print("Fichiers générés : rf_analyzed_data.parquet, rf_drive_test_report.xlsx, rf_coverage_map.html")

if __name__ == "__main__":
    main()

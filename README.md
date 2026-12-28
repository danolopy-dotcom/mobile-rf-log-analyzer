# Mobile RF Drive-Test Log Analyzer (G-NetTrack / Nemo Handy)

Automated Python post-processing pipeline built to parse, validate, and visualize cellular radio-frequency (RF) drive-test logs exported from **G-NetTrack** and **Nemo Handy**.

## Overview
Field measurement tools like G-NetTrack generate raw tab-separated logs containing over 200 parameters. This tool automates the post-processing workflow by cleaning raw measurements, enforcing engineering link-budget thresholds, and generating standardized diagnostic reports.

## Key Features
* **Raw Log Ingestion & Cleaning:** Parses 200+ column tab-separated G-NetTrack (`.txt`) logs using `pandas`, extracting key RF metrics (`Level`/RSRP, `Qual`/RSRQ, `SNR`, `CellID`, `PSC`) and handling missing values.
* **Automated Pass/Fail Verification:** Evaluates signal power, channel quality, and signal-to-noise ratio against RF engineering thresholds, generating per-sample diagnostics.
* **Handover & Outlier Detection:** Tracks cellular handover events (`CellID` transitions) and uses `scipy` Z-score statistics to isolate signal anomalies.
* **Multi-Format Reporting:** Exports compressed **Apache Parquet** datasets, multi-tab **Excel** engineering reports (`openpyxl`), and an interactive **Folium** GPS coverage map (`rf_coverage_map.html`).

## Project Structure
* `analyze_rf_logs.py` — Main Python data-processing and validation pipeline.
* `sample_gnettrack_log.txt` — Official G-NetTrack field measurement log sample.
* `requirements.txt` — Python dependencies (`pandas`, `scipy`, `pyarrow`, `openpyxl`, `folium`).

## Quick Start
```bash
pip install -r requirements.txt
python analyze_rf_logs.py


# Global Supply Chain Late Delivery Risk

Unified Mentor internship project using the APL Logistics scenario. The unit of prediction is an order. At scoring time the shipping mode and scheduled duration must already be known. The intended use is to rank orders for review before dispatch.

The supplied APL_Logistics.csv is the modeling input. It matches the public [DataCo v5 benchmark](https://data.mendeley.com/datasets/8gx2fvg2k6/5) after row alignment and numeric normalization. The reference restores missing order IDs and timestamps. The benchmark results do not establish performance on APL Logistics shipments.

See [PROJECT_LOG.md](PROJECT_LOG.md) for the build history and editing guide.


## Run locally

Use Python 3.11 or newer. Open PowerShell in this repository.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
New-Item -ItemType Directory -Force data | Out-Null
```

Download **DataCoSupplyChainDataset.csv** from [Mendeley Data](https://data.mendeley.com/datasets/8gx2fvg2k6/5) or this [DataCo mirror](https://raw.githubusercontent.com/McGill-MMA-EnterpriseAnalytics/DataCo_Supply_Chain/main/data/raw/DataCoSupplyChainDataset.csv) and save it under data/. Place the supplied **APL_Logistics.csv** in the repository root. The mirror file used in this run has SHA-256 `994b3c8d24049cc46bf20e8161fedece9a9b95376cc0dc929921d76cf6b9bc0d`.

```powershell
.\.venv\Scripts\python.exe -m risk.train --data APL_Logistics.csv --reference data/DataCoSupplyChainDataset.csv
.\.venv\Scripts\python.exe -m streamlit run app.py
```

For a public-data-only rerun, omit both input arguments. Training generates artifacts/evaluation.json, artifacts/model.joblib, and artifacts/holdout.csv. Load only model artifacts generated in your environment. In the dashboard, use **Historical holdout** to replay evaluation orders or **Upload pending orders** to score fresh CSV lines. The sidebar template lists the required headers. Supply one row per line with a unique order ID shared across its lines and an ISO timestamp such as 2026-12-05T14:30:00.

## Submission files

- [Research paper](docs/RESEARCH_PAPER.md)
- [Executive summary for government stakeholders](docs/EXECUTIVE_SUMMARY.md)
- [Project log and editing guide](PROJECT_LOG.md)

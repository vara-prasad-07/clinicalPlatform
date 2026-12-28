# CohortLens

CohortLens lets researchers count patients who meet clinical criteria without exposing individual records. The React dashboard sends filters to FastAPI over HTTP. DuckDB processes the four synthetic CSVs locally.

[46-second demo](docs/CohortLens-demo.mp4) · [Design and AI log](docs/CohortLens.pdf) · [Dumroo Hackathon 2026](https://dumroo.ai/hackathon/) · Problem 3

## Study result

**66 of 215 eligible adults (30.7%)** had an HbA1c above 5.7% after starting metformin. An independent scan of the original CSVs confirmed the result.

| Cumulative filter | Distinct patients |
| --- | ---: |
| All patients | 3,539 |
| Type 2 diabetes at any time (SNOMED 44054006) | 382 |
| Metformin prescribed | 215 |
| Age 18 or older at first prescription | 215 |
| HbA1c (LOINC 4548-4) above 5.7% on a later calendar day | **66** |

Same-day tests and values of exactly 5.7% do not qualify. Open **Query builder** to change the criteria and rerun the count.

## Run locally

Use Python 3.11 and Node.js 22.12+ from the repository root. Extract the ZIP from the Problem 3 brief outside the repository. The data folder must directly contain `patients.csv`, `conditions.csv`, `medications.csv` and `observations.csv`.

**1. Install dependencies and build the dashboard**

Create an environment with `python -m venv .venv`. Activate it with `.\.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` in Bash.

~~~sh
python -m pip install -r backend/requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
~~~

**2. Build the database and start FastAPI**

Replace the example path with your extracted folder.

~~~sh
python -m backend.pipeline --data "/path/to/coherent-clinical-data-csv"
python -m uvicorn backend.api:app --host 127.0.0.1 --port 8013 --no-access-log
~~~

Open the [dashboard](http://127.0.0.1:8013/) or [interactive API docs](http://127.0.0.1:8013/docs). Stop FastAPI before rebuilding the database.

## Verify the results

~~~sh
python -m pytest backend/tests -q
~~~

Nine tests use synthetic fixtures. To run the tenth, set `COHERENT_DIR` to the official CSV folder after building the database and rerun pytest. It independently checks the study count and reconciles all four files.

In **Safety checks → Run checks**, a temporary database tests a wrong unit, an impossible date, an unknown patient, a duplicate lab and a query matching fewer than 10 patients.

## Query the API

Send this JSON to `POST /api/count` to reproduce the study.

~~~json
{
  "diagnosis": "44054006",
  "drug": "metformin",
  "age": 18,
  "lab": "4548-4",
  "op": "gt",
  "threshold": 5.7,
  "later": true
}
~~~

`GET /api/overview` lists available filters and quality summaries. `POST /api/checks` runs the safety scenarios.

## Data quality

| Source | Rows read | Rows kept | Exclusions |
| --- | ---: | ---: | --- |
| Patients | 3,539 | 3,539 | None |
| Conditions | 35,874 | 35,874 | None |
| Medications | 371,210 | 371,074 | 66 duplicates, 70 invalid stop dates |
| Observations | 1,480,409 | 1,356,212 | 1,249 duplicates, 14,640 incompatible units, 108,308 text results |

The pipeline logs each excluded row by file, row number and reason. Missing stop dates remain open. The [study vocabulary](backend/vocabulary.json) maps medications to generic names and defines one unit per numeric lab. **Data quality** shows how many rows each rule affected.

## Privacy and limits

- A local key generates stable patient pseudonyms. The pipeline removes direct identifiers and shifts all dates for each patient by the same offset. It calculates age before shifting to preserve birthday boundaries.
- Keep the CSVs, `data/clinical.duckdb` and `data/clinical.key` private. Retain the key across rebuilds to preserve pseudonyms and date offsets.
- Counts below 10, including zero, return HTTP 403. Subtracting overlapping counts could still reveal an individual. A multi-user version would need shared query history and checks that block small differences across results.

Use only synthetic data. Dumroo supplied the MITRE Coherent Data Set under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Source CSVs are excluded.

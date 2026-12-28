# CohortLens

CohortLens lets researchers count patients who meet clinical criteria without exposing individual records. The React dashboard sends filters to FastAPI over HTTP. DuckDB processes the four synthetic CSVs locally.

[**Live demo · 480 generated patients**](https://cohortlens.vercel.app/) · [72-second video](docs/CohortLens-demo.mp4) · [Design and AI log](docs/CohortLens.pdf) · [Dumroo Hackathon 2026](https://dumroo.ai/hackathon/) · Problem 3

## Study result

**66 of 215 eligible adults (30.7%)** had an HbA1c above 5.7% after starting metformin. An independent scan of the original CSVs confirmed the result.

| Cumulative filter | Distinct patients |
| --- | ---: |
| All patients | 3,539 |
| Type 2 diabetes at any time (SNOMED 44054006) | 382 |
| Metformin prescribed | 215 |
| Age 18 or older at first prescription | 215 |
| HbA1c (LOINC 4548-4) above 5.7% on a later calendar day | **66** |

Same-day tests and values of exactly 5.7% do not qualify. In **Query builder**, pin the study as cohort A, change the minimum age to 40 and compare. Cohort B contains 36 patients.

## Host the generated demo

In [Vercel](https://vercel.com/new), import this GitHub repository from `main`. Keep **Root Directory** at `./` and choose **Other** as the framework. Leave build overrides off. The repository config builds React and routes `/api` to FastAPI. No environment variables, uploads or external database are needed.

The first request builds a temporary DuckDB store per worker from 480 generated patients. Check for **Generated demo** and 131 matches, or 88 with minimum age 40. The official result of 66 comes from the local pipeline below. The deployed entry point never reads the competition files or local key.

## Run locally

Use Python 3.11 and Node.js 22.12+ from the repository root. Extract the ZIP from the Problem 3 brief outside the repository. The data folder must directly contain `patients.csv`, `conditions.csv`, `medications.csv` and `observations.csv`.

### Windows quick start

With Python and npm on PATH, extract the project and run one command in PowerShell from the project root. Replace the path with the folder containing the four CSVs.

~~~powershell
.\run.bat "C:\datasets\coherent-clinical-data-csv"
~~~

The launcher installs dependencies, builds React, rebuilds the local database and starts [CohortLens on port 8014](http://127.0.0.1:8014/). Internet access is needed for installation. Stop the server with Ctrl+C before rebuilding. To try the generated demo without the CSVs, run `.\run.bat` alone. This leaves the study database untouched.

### Manual setup (all platforms)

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

[GitHub Actions](https://github.com/vara-prasad-07/clinicalPlatform/actions) runs 31 synthetic tests, builds React and checks the full pipeline. To include the 32nd test locally, set `COHERENT_DIR` to the official CSV folder after building the database and rerun pytest. It independently checks the study count and reconciles all four files.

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

`GET /api/overview` lists available filters and quality summaries. `POST /api/checks` runs the safety scenarios. `POST /api/compare` accepts two filter objects named `left` and `right`.

## Data quality

| Source | Rows read | Rows kept | Exclusions |
| --- | ---: | ---: | --- |
| Patients | 3,539 | 3,539 | None |
| Conditions | 35,874 | 35,874 | None |
| Medications | 371,210 | 371,144 | 66 duplicates |
| Observations | 1,480,409 | 1,356,212 | 1,249 duplicates, 14,640 incompatible units, 108,308 text results |

**Data quality** traces 1,891,032 rows to 1,766,769 retained records. Each exclusion has a source file, row position and reason.

- Blank stops remain open. The pipeline logged and cleared 70 invalid prescription stops to preserve valid starts.
- Duplicate checks use patient, encounter, code, original timestamps and lab details. Distinct events that look identical after normalization retain separate occurrence numbers.
- The [vocabulary](backend/vocabulary.json) defines generic ingredients and lab units. Recognized ingredients can recover missing drug codes from descriptions. Unknown drugs and incompatible units are logged and excluded.

## Privacy and limits

- A local key generates stable patient pseudonyms. The pipeline removes direct identifiers and shifts all dates for each patient by the same offset. It calculates age before shifting to preserve birthday boundaries.
- Keep the CSVs, `data/clinical.duckdb` and `data/clinical.key` private. Retain the key across rebuilds to preserve pseudonyms and date offsets.
- Counts below 10, including zero, return HTTP 403. Comparisons also block small overlaps and differences. Separate queries can still reveal an individual by subtraction. Multi-user deployment would require shared query history and suppression across requests.

Use only synthetic data. Dumroo supplied the MITRE Coherent Data Set under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Source CSVs are excluded.

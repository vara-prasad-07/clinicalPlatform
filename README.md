# CohortLens

A local React and FastAPI research dashboard for Dumroo Hackathon 2026, problem 3. It runs against the supplied synthetic Coherent CSVs. DuckDB stores only selected clinical fields, keyed pseudonyms and audit information.

**Study result on the official data — 66 distinct patients.** An independent Python CSV scan reproduced the result after the pipeline shifted dates. The application calculates every count from the selected folder.

[Watch the captioned walkthrough](docs/CohortLens-demo.mp4) · [Design, limitations and AI log](docs/CohortLens.pdf)

## Run locally

Tested with Python 3.11 and Node 26. Use Node 22.12+ or a newer supported release. Run commands from the repository root. Download the ZIP from the official problem 3 brief and extract it outside this repository. Point the command at the folder containing patients.csv, conditions.csv, medications.csv and observations.csv directly.

~~~sh
python -m venv .venv
~~~

Activate with `.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` in Bash. On Windows you can also replace python in the following commands with `.venv\Scripts\python.exe` without activation.

~~~sh
python -m pip install -r backend/requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
~~~

**One-command pipeline** after installing dependencies

~~~sh
python -m backend.pipeline --data "/path/to/coherent-clinical-data-csv"
~~~

Start the dashboard and HTTP API together.

~~~sh
python -m uvicorn backend.api:app --host 127.0.0.1 --port 8013 --no-access-log
~~~

Open [CohortLens](http://127.0.0.1:8013/) or [interactive API docs](http://127.0.0.1:8013/docs). During development, run `npm --prefix frontend run dev` in a second terminal. Vite proxies /api to port 8013. Rebuild and restart FastAPI after changing the production UI.

Stop the server before rebuilding the database. A successful build atomically replaces data/clinical.duckdb. Keep data/clinical.key private and retain it locally to preserve pseudonyms and date offsets. A missing key creates a fresh identity namespace. Never commit either file or any source data.

## Verify

~~~sh
python -m pytest backend/tests -q
~~~

Nine tests run on tiny synthetic fixtures. To include the tenth, build the official folder first, set `$env:COHERENT_DIR = 'C:\path\to\coherent-clinical-data-csv'` in PowerShell or `export COHERENT_DIR=/path/to/coherent-clinical-data-csv` in Bash, then repeat pytest. The independent check uses Python's CSV reader and medication descriptions, without the pipeline's SQL or drug lookup. It assumes the official file format and valid study values.

In **Safety checks**, click **Run checks**. A temporary database exercises the real pipeline with an HbA1c in mg, February 30, an unlinked diagnosis and a repeated lab. A fifth check verifies small-count suppression. The study store stays unchanged.

## Study and API

The study starts with 3,539 patients. Of these, 382 had SNOMED 44054006 at any time, 215 also had a metformin prescription, and all 215 were adults on their earliest start date. Of those, 66 had a LOINC 4548-4 result strictly above 5.7% on a later calendar day. A same-day timestamp or exactly 5.7 does not qualify. Each patient contributes at most once.

| HTTP route | Purpose |
| --- | --- |
| GET /api/overview | Protected study stages, recognized drug and lab options, changes and rejection summaries |
| POST /api/count | Count distinct patients matching all supplied filters |
| POST /api/checks | Run five isolated validation scenarios |

Example POST /api/count request

~~~json
{"diagnosis":"44054006","drug":"metformin","age":18,"lab":"4548-4","op":"gt","threshold":5.7,"later":true}
~~~

Omit filters for broader questions. For example, `{"drug":"metformin"}` counts users at any age. Age requires a drug. A lab requires a threshold in the displayed unit. Operators are gt, gte, lt, lte and eq. The later flag requires both lab and drug. The API uses parameterized values, fixed operators and validated fields. Unknown fields return 422. Results below 10 including zero return 403 without a count. The overview masks small cells.

## Accounting and normalization

| Source | Read | Kept | Removed and reason |
| --- | ---: | ---: | --- |
| Patients | 3,539 | 3,539 | None |
| Conditions | 35,874 | 35,874 | None |
| Medications | 371,210 | 371,074 | 66 repeats and 70 invalid stop dates |
| Observations | 1,480,409 | 1,356,212 | 1,249 repeats, 14,640 incompatible units and 108,308 text observations |

- Every removed logical CSV record gets a file, one-based data row number and first rejection reason in the private rejections table. The changes table tracks overlapping rules on kept rows. Structurally unreadable CSVs abort the whole build to preserve the previous store.
- Keep the first valid patient per key. Reject unknown references, missing required keys or codes, impossible dates, events before birth and reversed intervals. Missing death or stop dates remain open. Repeats share patient, encounter, code and original timestamps, plus value, units and type for labs. Cost and payer differences do not define clinical events.
- Keep the written calendar day without timezone conversion. Derive completed age before shifting so birthday boundaries survive. The same deterministic, nonzero offset of up to 180 days applies to all dates for each patient across all files.
- The local vocabulary maps the supplied RxNorm codes to generic names. A metformin description fallback handles unfamiliar codes. Other unknown products need curation. The vocabulary is scoped to this exercise.
- Numeric labs require a finite value and a recognized unit. For 10834-0, multiply g/dL by 10 to obtain g/L. For 1742-6, 1920-8 and 6768-6, standardize [iU]/L to U/L. In total 40 units were standardized. For 33914-3, exclude mL/min values because the supplied indexed unit requires extra information. Text observations fall outside numeric queries and are logged. **Data quality** reports rule counts by file.

## Privacy and limits

HMAC-SHA256 with a local random key produces stable 128-bit patient pseudonyms. Names, addresses, source IDs, encounter IDs, payer details and free text are discarded before persistence. The API exposes no patient rows or arbitrary SQL. The database, audit row positions and key must remain private. Use only the provided synthetic data and synthetic test cases.

Two allowed queries for overlapping groups could reveal a single member by subtraction. Before multi-user deployment, authenticate researchers, track query histories across accounts, compare cohort membership server-side, block small differences and complementary totals, and limit repeated queries with a shared privacy budget. These controls are design proposals. The current service is a local, single-user prototype. No real clinical use.

## Attribution

Synthetic Coherent Data Set, MITRE, supplied by Dumroo under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The vocabulary standardizes labels and units from that sample. The source files are excluded. The cohort funnel was inspired by the risk of silently losing people at a join. It makes each filtering step visible without showing individual records.


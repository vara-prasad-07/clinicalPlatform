"""Local aggregate-only research API."""

from pathlib import Path
from fastapi.staticfiles import StaticFiles
from typing import Literal
import duckdb
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .pipeline import DB, FILES, VOCAB, DRUG_OPTIONS

MINIMUM = 10
OPS = {"gt": ">", "lt": "<", "gte": ">=", "lte": "<=", "eq": "="}


class Query(BaseModel):
    model_config = ConfigDict(
        extra="forbid", allow_inf_nan=False, str_strip_whitespace=True
    )
    diagnosis: str | None = Field(None, pattern=r"^\d{1,18}$")
    drug: str | None = Field(None, max_length=120)
    age: int | None = Field(None, ge=0, le=120)
    lab: str | None = None
    op: Literal["gt", "lt", "gte", "lte", "eq"] = "gt"
    threshold: float | None = None
    later: bool = False

    @model_validator(mode="after")
    def validate_filters(self):
        if self.drug is not None and self.drug not in DRUG_OPTIONS:
            raise ValueError("Unknown drug")
        if self.lab is not None and self.lab not in VOCAB["units"]:
            raise ValueError("Unknown lab")
        if self.age is not None and not self.drug:
            raise ValueError("Age needs drug")
        if self.later and not (self.drug and self.lab):
            raise ValueError("Missing sequence")
        if (self.lab is None) != (self.threshold is None):
            raise ValueError("Incomplete lab filter")
        return self


STUDY = Query(
    diagnosis="44054006",
    drug="metformin",
    age=18,
    lab="4548-4",
    threshold=5.7,
    later=True,
)


def cohort_sql(q):
    # Each relation contributes at most one match per patient.
    sql = "select p.pid from patients p "
    args = []
    if q.drug:
        sql += """join (select pid,min(event_day) as first_day,min(age_at_start) as yrs
        from medications where list_contains(string_split(drug,' / '),?) or drug=? group by pid) m using(pid) """
        args.extend([q.drug, q.drug])
    sql += "where true "
    if q.diagnosis:
        sql += "and exists(select 1 from conditions d where d.pid=p.pid and d.code=?) "
        args.append(q.diagnosis)
    if q.age is not None:
        sql += "and m.yrs>=? "
        args.append(q.age)
    if q.lab:
        sql += f"and exists(select 1 from observations o where o.pid=p.pid and o.code=? and o.result {OPS[q.op]} ? "
        if q.later:
            sql += "and o.event_day>m.first_day"
        sql += ")"
        args.extend([q.lab, q.threshold])
    return sql, args


def count(c, q):
    sql, args = cohort_sql(q)
    return c.execute(f"select count(*) from ({sql})", args).fetchone()[0]


class Comparison(BaseModel):
    model_config = ConfigDict(extra="forbid")
    left: Query
    right: Query


def compare_counts(c, pair):
    # Membership stays inside DuckDB. Release both totals together or neither.
    left, a = cohort_sql(pair.left)
    right, b = cohort_sql(pair.right)
    only_a, shared, only_b = c.execute(
        f"""
        with a as ({left}), b as ({right})
        select count(*) filter(where b.pid is null),
               count(*) filter(where a.pid is not null and b.pid is not null),
               count(*) filter(where a.pid is null)
        from a full outer join b on a.pid=b.pid
    """,
        a + b,
    ).fetchone()
    totals = (only_a + shared, only_b + shared)
    parts = (only_a, shared, only_b, abs(only_a - only_b))
    if min(totals) < MINIMUM or any(0 < n < MINIMUM for n in parts):
        raise HTTPException(403, "Comparison withheld by the small-group rule")
    return dict(left=totals[0], right=totals[1])


def protect(n):
    return n if n >= MINIMUM else None


def create_app(db=DB, *, demo_provider=None):
    app = FastAPI(title="CohortLens", version="1.0")

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc):
        return JSONResponse(
            status_code=422, content={"detail": "Invalid research filters"}
        )

    def connect():
        path = demo_provider() if demo_provider else db
        if not path.is_file():
            raise HTTPException(503, "Run the data pipeline first")
        return duckdb.connect(str(path), read_only=True)

    @app.post("/api/count")
    def research(query: Query):
        with connect() as c:
            n = count(c, query)
        if protect(n) is None:
            raise HTTPException(403, "Count suppressed by the 10-patient minimum")
        return {"count": n}

    @app.post("/api/compare")
    def compare(pair: Comparison):
        with connect() as c:
            return compare_counts(c, pair)

    @app.get("/api/overview")
    def overview():
        fields = ("diagnosis", "drug", "age", "lab", "threshold", "later")
        with connect() as c:
            stages = [
                protect(count(c, Query(**{k: getattr(STUDY, k) for k in fields[:i]})))
                for i in (0, 1, 2, 3, 6)
            ]
            quality = []
            for table in FILES:
                kept = c.execute(f"select count(*) from {table}").fetchone()[0]
                rejected = c.execute(
                    "select reason,count(*) from rejections where source_file=? group by reason order by reason",
                    [table],
                ).fetchall()
                changes = c.execute(
                    "select rule,affected from changes where source_file=? order by rule",
                    [table],
                ).fetchall()
                quality.append(
                    dict(
                        name=table,
                        kept=protect(kept),
                        total=protect(kept + sum(n for _, n in rejected)),
                        rejected={k: protect(n) for k, n in rejected},
                        changes={k: protect(n) for k, n in changes if n},
                    )
                )
        return dict(
            demo=demo_provider is not None,
            stages=stages,
            quality=quality,
            minimum=MINIMUM,
            study=STUDY,
            drugs=(
                DRUG_OPTIONS
                if demo_provider is None
                else [
                    d
                    for d in DRUG_OPTIONS
                    if d
                    in {
                        "metformin",
                        "valsartan",
                        "sacubitril",
                        "sacubitril / valsartan",
                        "aspirin",
                    }
                ]
            ),
            labs=(
                VOCAB["units"]
                if demo_provider is None
                else {k: VOCAB["units"][k] for k in ("4548-4", "10834-0")}
            ),
        )

    @app.post("/api/checks")
    def checks():
        from tempfile import TemporaryDirectory
        from .scenarios import write_examples
        from .pipeline import build

        with TemporaryDirectory() as folder:
            path = Path(folder)
            write_examples(path)
            test_db = path / "test.duckdb"
            build(path, test_db)
            with duckdb.connect(str(test_db), read_only=True) as c:
                reasons = dict(
                    c.execute(
                        "select reason,count(*) from rejections group by reason"
                    ).fetchall()
                )
                return {
                    "Incompatible unit": reasons.get("Incompatible unit") == 1,
                    "Invalid event date": reasons.get("Invalid event date") == 1,
                    "Unknown patient": reasons.get("Unknown patient") == 1,
                    "Duplicate event": reasons.get("Duplicate event") == 1,
                    "Small cohort": protect(count(c, Query(lab="4548-4", threshold=7)))
                    is None,
                }

    return app


app = create_app()

# A production build shares the API origin. Vite proxies /api during development.

dist = Path(__file__).resolve().parents[1] / "frontend" / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="dashboard")

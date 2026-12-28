"""Build a fresh private store. Raw columns live only in the staging connection."""

import argparse
import csv
import hashlib
import hmac
import json
import os
import re
from pathlib import Path
import secrets
import tempfile
import duckdb

DB = Path("data/clinical.duckdb")
VOCAB = json.loads(Path(__file__).with_name("vocabulary.json").read_text())
FILES = ("patients", "conditions", "medications", "observations")


PRODUCTS = set(VOCAB["drugs"].values())
INGREDIENTS = {
    ingredient for product in PRODUCTS for ingredient in product.split(" / ")
}
DRUG_OPTIONS = sorted(PRODUCTS | INGREDIENTS)
# Only emit vocabulary entries, never copy a description into the store.
DRUG_PATTERN = re.compile(
    r"\b(?:"
    + "|".join(map(re.escape, sorted(INGREDIENTS, key=len, reverse=True)))
    + r")\b"
)


def known_ingredients(description: str) -> str | None:
    found = DRUG_PATTERN.findall(" ".join(description.lower().split()))
    return " / ".join(dict.fromkeys(found)) or None


def identity(key, raw):
    digest = hmac.new(key, raw.encode(), hashlib.sha256).digest()
    offset = int.from_bytes(digest[16:20], "big") % 360
    return digest[:16].hex(), offset - 180 if offset < 180 else offset - 179


def day(column):
    # Validate the timestamp but never convert its timezone.
    return f"""case when regexp_full_match({column},
    '[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}([T ][0-9]{{2}}:[0-9]{{2}}(:[0-9]{{2}}([.][0-9]+)?)?(Z|[+-][0-9]{{2}}:[0-9]{{2}})?)?')
    and try_cast({column} as timestamp) is not null
    then try_cast(left({column},10) as date) end"""


def stage(c, folder, name):
    path = folder / (name + ".csv")
    # Select only required clinical fields. Trim before joins, conversion and deduplication.
    required = {
        "patients": {"ID", "BIRTHDATE"},
        "conditions": {"PATIENT", "START", "CODE"},
        "medications": {"PATIENT", "START", "CODE"},
        "observations": {"PATIENT", "DATE", "CODE", "VALUE", "UNITS"},
    }[name]
    optional = {"STOP", "DEATHDATE", "ENCOUNTER", "TYPE", "DESCRIPTION"}
    if path.is_file():
        with path.open(encoding="utf-8-sig", newline="") as stream:
            header = [col.upper() for col in next(csv.reader(stream), [])]
        if not required.issubset(header) or len(set(header)) != len(header):
            raise ValueError(f"{name}.csv has missing or duplicate headers")
    else:
        raise duckdb.IOException(f"Missing {name}.csv")
    fields = []
    for col in sorted(required | optional):
        if col in header:
            fields.append(
                f"""nullif(trim("{col}",chr(9)||chr(10)||chr(13)||' '),'') as "{col}" """
            )
        else:
            fields.append(f'null::varchar as "{col}"')
    c.execute(
        f"""create or replace temp table raw as
        select row_number() over () as source_row,{','.join(fields)}
        from read_csv(?, header=true,all_varchar=true, parallel=false,
        strict_mode=true,delim=',',quote='"',escape='"')""",
        [str(path)],
    )
    timestamp = (
        "BIRTHDATE"
        if name == "patients"
        else "DATE" if name == "observations" else "START"
    )
    end = "DEATHDATE" if name == "patients" else "STOP"
    person = "Id" if name == "patients" else "PATIENT"
    c.execute(f"""create or replace temp view base as select *,
        nullif(trim({person}),'') as ref, {day(timestamp)} as dt,
        {day(end)} as until_dt, nullif(trim({end}),'') is not null as has_end,
        length({timestamp})>10 as has_time
        from raw""")


def classify(c, name):
    if name == "patients":
        c.execute("""create or replace temp table checked as select *,
        case when ref is null then 'Missing patient key'
        when dt is null then 'Invalid birth date'
        when has_end and (until_dt is null or until_dt<dt) then 'Invalid death date'
        when row_number() over(partition by ref order by dt is null,
        (has_end and (until_dt is null or until_dt<dt)),source_row)>1 then 'Duplicate patient'
        end as reason from base""")
        return
    lab = name == "observations"
    med = name == "medications"
    extra = joins = checks = ""
    keys = "b.start,b.stop"
    stop_check = (
        ""
        if med
        else "when has_end and (until_dt is null or until_dt<dt) then 'Invalid stop date'"
    )
    if lab:
        keys = "b.date,b.value,b.units,b.type"
        joins = "left join canonical u on trim(b.code)=u.loinc"
        extra = """, try_cast(b.value as double) as reading,u.unit,
        case when b.code='10834-0' and trim(b.units)='g/dL' then 10 else 1 end as scale_by"""
        checks = """when lower(b.type)='text' then 'Non-numeric observation'
        when not coalesce(isfinite(try_cast(b.value as double)),false) then 'Invalid numeric value'
        when u.unit is null then 'Unknown lab code'
        when nullif(trim(b.units),'') is null then 'Missing unit'
        when trim(b.units)<>u.unit and not
          ((b.code='10834-0' and trim(b.units)='g/dL') or
           (b.code in ('1742-6','1920-8','6768-6') and trim(b.units)='[iU]/L'))
          then 'Incompatible unit'"""
    elif med:
        # Parse only distinct descriptions whose code is missing from the vocabulary.
        c.execute("create temp table fallback(label varchar,ingredients varchar)")
        unknown = c.execute(
            """select distinct description from base
            anti join drugs on trim(code)=rx where description is not null"""
        ).fetchall()
        if unknown:
            c.executemany(
                "insert into fallback values (?,?)",
                [(label, known_ingredients(label)) for (label,) in unknown],
            )
        joins = """left join drugs d on trim(b.code)=d.rx
                   left join fallback f on b.description=f.label"""
        extra = """,coalesce(d.generic,f.ingredients) as drug,
                     d.generic is null as inferred"""
        checks = "when d.generic is null and f.ingredients is null then 'Unknown drug'"
        keys += ",coalesce(d.generic,f.ingredients)"
    missing_code = "" if med else "when b.code is null then 'Missing code'"
    c.execute(f"""create or replace temp table checked as
        select b.*,p.pid,p.delta,p.birth {extra},
        case when p.pid is null then 'Unknown patient'
        when dt is null or dt<p.birth then 'Invalid event date'
        {stop_check}
        {missing_code}
        {checks}
        when row_number() over(partition by ref,b.encounter,b.code,{keys}
        order by source_row)>1 then 'Duplicate event'
        end as reason from base b left join people p on b.ref=p.raw_id {joins}""")


def save(c, name, key, shift):
    c.execute(
        f"insert into clean.rejections select '{name}',source_row,reason from checked where reason is not null"
    )
    c.execute(
        "create or replace temp view valid as select * from checked where reason is null"
    )
    rules = {"Timestamp to date": "has_time", "Open end": "not has_end"}
    if name == "patients":
        c.execute(
            "create temp table people(raw_id varchar,pid varchar,delta integer,birth date,death date)"
        )
        rows = []
        for raw, birth, death in c.execute(
            "select ref,dt,until_dt from valid"
        ).fetchall():
            pid, delta = identity(key, raw)
            rows.append((raw, pid, delta if shift else 0, birth, death))
        if rows:
            c.executemany("insert into people values (?,?,?,?,?)", rows)
        query = "select pid,birth+delta as born,death+delta as died from people"
        rules["Identifiers replaced"] = "true"
    else:
        common = "source_row,pid,trim(code) as code,dt+delta as event_day"
        if name == "observations":
            query = f"select {common},reading*scale_by as result,unit from valid"
            rules = {
                "Timestamp to date": "has_time",
                "Unit standardized": "units<>unit",
            }
        else:
            end = "until_dt"
            extra = ""
            if name == "medications":
                # A bad optional stop cannot invalidate a known prescription start.
                invalid = "has_end and (until_dt is null or until_dt<dt)"
                end = f"case when {invalid} then null else until_dt end"
                rules["Invalid stop cleared"] = invalid
                c.execute(f"""insert into clean.corrections
                    select 'medications',source_row,'Invalid stop cleared'
                    from valid where {invalid}""")
                # Preserve age before shifting to avoid calendar birthday drift.
                extra = ",drug,date_diff('year',birth,dt)-cast(strftime(dt,'%m%d')<strftime(birth,'%m%d') as int) as age_at_start"
                rules["Matched from description"] = "inferred"
                # Unverified source codes are not carried into the private store.
                common = "source_row,pid,case when not inferred then code end as code,dt+delta as event_day"
                rules["Generic drug mapped"] = "true"
            query = f"select {common},({end})+delta as end_day {extra} from valid"
    if name == "patients":
        c.execute(f"create table clean.{name} as {query}")
    else:
        # Preserve separate encounters and times even if reduced fields look identical.
        normalized_fields = {
            "conditions": "pid,code,event_day,end_day",
            "medications": "pid,code,event_day,end_day,drug,age_at_start",
            "observations": "pid,code,event_day,result,unit",
        }
        c.execute(f"""create table clean.{name} as
            select * exclude(source_row),row_number() over (
                partition by {normalized_fields[name]}
                order by source_row
            ) as occurrence
            from ({query})""")
        c.execute(
            f"""insert into clean.changes select ?,'Separate events retained',
            count(*) from clean.{name} where occurrence>1""",
            [name],
        )
    if shift:
        rules["Dates shifted"] = "true"
    for rule, predicate in rules.items():
        c.execute(
            f"insert into clean.changes select ?,?,count(*) from valid where {predicate}",
            [name, rule],
        )
    c.execute("drop view valid; drop table checked; drop view base; drop table raw")


def build(folder, db=DB, shift=True):
    db.parent.mkdir(parents=True, exist_ok=True)
    keyfile = db.with_suffix(".key")
    if not keyfile.exists():
        with keyfile.open("xb") as f:
            f.write(secrets.token_bytes(32))
    key = keyfile.read_bytes()
    if len(key) != 32:
        raise ValueError("Invalid local key")
    with tempfile.TemporaryDirectory(dir=db.parent) as tmp:
        target = Path(tmp) / "fresh.duckdb"
        with duckdb.connect(config={"threads": 4}) as c:
            c.execute("attach '" + str(target).replace("'", "''") + "' as clean")
            c.execute(
                """create table clean.rejections(source_file varchar,source_row bigint,reason varchar);
            create table clean.corrections(source_file varchar,source_row bigint,reason varchar);
            create table clean.changes(source_file varchar,rule varchar,affected bigint);
            create temp table drugs(rx varchar,generic varchar);
            create temp table canonical(loinc varchar,unit varchar)"""
            )
            c.executemany(
                "insert into drugs values (?,?)", list(VOCAB["drugs"].items())
            )
            c.executemany(
                "insert into canonical values (?,?)", list(VOCAB["units"].items())
            )
            for name in FILES:
                stage(c, folder, name)
                classify(c, name)
                save(c, name, key, shift)
                print(name, "processed", flush=True)
            c.execute("detach clean")
        os.replace(target, db)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--db", type=Path, default=DB)
    args = parser.parse_args()
    try:
        build(args.data, args.db)
    except ValueError:
        raise SystemExit(
            "Check the four CSV headers and local key. Previous store unchanged."
        ) from None
    except Exception as exc:
        raise SystemExit(
            f"Build failed ({type(exc).__name__}). Check CSV schemas and stop the API before replacing the store."
        ) from None

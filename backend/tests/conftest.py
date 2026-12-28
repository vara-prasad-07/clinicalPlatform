import pytest
from backend.pipeline import build


@pytest.fixture
def source(tmp_path):
    def write(name, header, rows):
        (tmp_path / f"{name}.csv").write_text(header + "\n" + "\n".join(rows) + "\n")

    ids = [f"fake{i}" for i in range(14)]
    write(
        "patients",
        "Id,BIRTHDATE,FIRST",
        [f"{i},2000-01-01,TestName" for i in ids]
        + ["fake0,2000-01-01,TestName", "bad,2020-02-31,TestName"],
    )
    write(
        "conditions",
        "PATIENT,START,CODE",
        [f"{i},2023-01-01,44054006" for i in ids] + ["unlinked,2018-01-01,44054006"],
    )
    write(
        "medications",
        "PATIENT,START,CODE,DESCRIPTION",
        [f"{i},2018-01-01T23:50:00-05:00,860975,Metformin" for i in ids]
        + ["fake0,2017-12-31,860975,Metformin"],
    )
    write(
        "observations",
        "PATIENT,DATE,CODE,VALUE,UNITS,TYPE",
        [f"{i},2018-01-02,4548-4,6,%,numeric" for i in ids[:11]]
        + [
            "fake1,2018-01-02,4548-4,6,%,numeric",
            "fake11,2018-01-01,4548-4,8,%,numeric",
            "fake12,2018-01-02,4548-4,5.7,%,numeric",
            "fake13,2018-01-02,4548-4,7,mg,numeric",
            "fake13,2018-02-30,4548-4,7,%,numeric",
            "fake13,2018-02-01,4548-4,NaN,%,numeric",
            "fake13,2018-02-01,10834-0,2,g/dL,numeric",
        ],
    )
    return tmp_path


@pytest.fixture
def db(source):
    target = source / "store.duckdb"
    build(source, target)
    return target

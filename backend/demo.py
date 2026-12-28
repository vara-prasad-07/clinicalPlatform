"""Generated examples for the public sandbox. Never reads the local study store."""

import csv
import random
from pathlib import Path
from tempfile import TemporaryDirectory

from .pipeline import build


def write_demo(folder: Path):
    """Make reproducible fictitious records, including boundary cases and bad inputs."""
    rng = random.Random(20261228)
    patients, diagnoses, prescriptions, labs = [], [], [], []
    for index in range(480):
        person = f"example-{index}"
        age = rng.randint(12, 82)
        patients.append((person, f"{2020-age}-01-10"))
        if rng.random() < 0.7:
            diagnoses.append((person, "2021-01-01", "44054006"))
        if rng.random() < 0.64:
            stop = "2019-12-01" if index % 10 == 0 else ""
            prescriptions.append((person, "2020-03-01", stop, "860975"))
            prescriptions.append((person, "2021-04-01", "", "860975"))
        if index % 3 == 0:
            prescriptions.append((person, "2020-02-01", "", "1656354"))
        if index % 4 == 0:
            prescriptions.append((person, "2020-02-01", "", "243670"))
        labs.append((person, "2020-03-01", "4548-4", 7, "%"))
        labs.append((person, "2020-04-01", "4548-4", rng.randint(43, 85) / 10, "%"))
        labs.append((person, "2020-06-01", "10834-0", rng.randint(20, 40) / 10, "g/dL"))
        if index % 16 == 0:
            labs.extend(
                [
                    labs[-1],
                    (person, "2020-02-30", "4548-4", 6, "%"),
                    (person, "2020-04-02", "4548-4", 6, "mg"),
                ]
            )
            diagnoses.append((f"missing-{index}", "2020-01-01", "44054006"))

    for table, header, rows in [
        ("patients", "Id,BIRTHDATE", patients),
        ("conditions", "PATIENT,START,CODE", diagnoses),
        ("medications", "PATIENT,START,STOP,CODE", prescriptions),
        ("observations", "PATIENT,DATE,CODE,VALUE,UNITS", labs),
    ]:
        with (folder / f"{table}.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(header.split(","))
            writer.writerows(rows)


def build_demo():
    """Build once per worker in a private temporary directory."""
    workspace = TemporaryDirectory(prefix="cohortlens-")
    db = Path(workspace.name) / "example.duckdb"
    with TemporaryDirectory(dir=workspace.name) as folder:
        write_demo(Path(folder))
        build(Path(folder), db)
    return workspace, db

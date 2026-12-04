"""Preview MEP 2026 center reconciliation using a downloaded official workbook."""

import argparse
import asyncio
import hashlib
import json
import re
import sys
import uuid
from collections import defaultdict
from pathlib import Path
from typing import NamedTuple
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.database import create_session_factory
from app.tenancy.models import (
    EducationalCircuit,
    GoverningOrganization,
    Institution,
    InstitutionCircuitAssignment,
    RegionalEducationDirectorate,
)
from app.tenancy.territorial_policy import effective_assignment
from scripts.seed_mep_territorial_demo import ORG

SOURCE = "https://www.mep.go.cr/sites/default/files/2026-06/NominaCE2026.xlsx"
NS = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


class Entry(NamedTuple):
    saber: str
    budget: str
    name: str
    region: str
    circuit: str


def read_catalog(path: Path) -> tuple[set[Entry], int]:
    entries = set()
    incomplete = 0
    with ZipFile(path) as book:
        shared = [
            "".join(node.text or "" for node in item.findall(".//s:t", NS))
            for item in ET.fromstring(book.read("xl/sharedStrings.xml"))
        ]
        # Verify the column titles before interpreting this official edition.
        sheet = ET.fromstring(book.read("xl/worksheets/sheet4.xml"))
        rows = iter(sheet.findall("./s:sheetData/s:row", NS))

        def values(row):
            data = {}
            for cell in row.findall("s:c", NS):
                value = cell.findtext("s:v", namespaces=NS)
                if value is None:
                    continue
                column = re.sub(r"\d+", "", cell.attrib["r"])
                data[column] = (
                    shared[int(value)] if cell.get("t") == "s" else value
                ).strip()
            return data

        header = next((values(row) for row in rows if row.get("r") == "10"), {})
        if [header.get(key) for key in ("A", "B", "C", "M", "N")] != [
            "CODSABER",
            "CODPRES",
            "NOMBRE",
            "DIRECCIÓN REGIONAL",
            "CIRCUITO",
        ]:
            raise ValueError("Unexpected MEP 2026 workbook columns")
        for row in rows:
            data = values(row)
            if not data.get("C"):
                continue
            entry = Entry(*(data.get(key, "") for key in ("A", "B", "C", "M", "N")))
            if not all((entry.saber, entry.name, entry.region, entry.circuit)):
                incomplete += 1
                continue
            entries.add(entry)
    if not entries:
        raise ValueError("Empty official catalog")
    return entries, incomplete


def index_codes(entries: set[Entry]) -> dict[str, set[Entry]]:
    index: dict[str, set[Entry]] = defaultdict(set)
    for entry in entries:
        index[entry.saber].add(entry)
        if entry.budget and entry.budget != "0":
            index[entry.budget].add(entry)
    return index


async def reconcile(path: Path, organization_id: uuid.UUID) -> dict:
    entries, incomplete = read_catalog(path)
    index = index_codes(entries)
    factory = create_session_factory()
    async with factory() as session, session.begin():
        await session.execute(text("SET TRANSACTION READ ONLY"))
        org = await session.get(GoverningOrganization, organization_id)
        if org is None or org.organization_type != "MEP":
            raise RuntimeError("The designated MEP organization was not found")
        rows = (
            await session.execute(
                select(
                    Institution,
                    RegionalEducationDirectorate.name,
                    EducationalCircuit.code,
                )
                .outerjoin(
                    InstitutionCircuitAssignment,
                    (InstitutionCircuitAssignment.institution_id == Institution.id)
                    & effective_assignment(),
                )
                .outerjoin(
                    EducationalCircuit,
                    EducationalCircuit.id == InstitutionCircuitAssignment.circuit_id,
                )
                .outerjoin(
                    RegionalEducationDirectorate,
                    RegionalEducationDirectorate.id
                    == EducationalCircuit.regional_directorate_id,
                )
                .where(Institution.governing_organization_id == organization_id)
                .order_by(Institution.name, Institution.id)
            )
        ).all()
    comparisons = []
    for center, current_region, current_circuit in rows:
        code = (center.official_code or "").strip()
        demo = center.name.upper().startswith("DEMO ") or code.upper().startswith(
            "DEMO-"
        )
        candidates = [] if demo else sorted(index.get(code, ()))
        status = (
            "demo_excluded"
            if demo
            else "missing_code"
            if not code
            else "not_found"
            if not candidates
            else "ambiguous"
            if len(candidates) > 1
            else "candidate_for_review"
        )
        comparisons.append(
            {
                "id": str(center.id),
                "name": center.name,
                "code": code,
                "status": status,
                "current_region": current_region,
                "current_circuit": current_circuit,
                "official_candidates": [entry._asdict() for entry in candidates],
            }
        )
    return {
        "organization_id": str(organization_id),
        "source": SOURCE,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "official_regions": len({entry.region for entry in entries}),
        "official_region_circuits": len(
            {(entry.region, entry.circuit) for entry in entries}
        ),
        "official_distinct_saber_codes": len({entry.saber for entry in entries}),
        "incomplete_source_rows": incomplete,
        "institutions": comparisons,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("--organization", type=uuid.UUID, default=ORG)
    args = parser.parse_args()
    try:
        result = asyncio.run(
            reconcile(args.workbook, args.organization),
            loop_factory=asyncio.SelectorEventLoop if sys.platform == "win32" else None,
        )
    except (
        BadZipFile,
        ET.ParseError,
        KeyError,
        OSError,
        RuntimeError,
        SQLAlchemyError,
        ValueError,
    ) as error:
        raise SystemExit(f"Reconciliation failed ({type(error).__name__})") from None
    print(json.dumps(result, indent=2, ensure_ascii=True))


if __name__ == "__main__":
    main()

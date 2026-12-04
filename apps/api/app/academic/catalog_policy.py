from typing import Final

from fastapi import HTTPException

CATALOG_PERMISSION = "academic_catalog:manage"

# Catalog defaults for regular primary and secondary education.
# A center still decides which grades it actually offers.
CYCLES_BY_ORGANIZATION_TYPE: Final[dict[str, dict[str, tuple[int, ...]]]] = {
    "MEP": {
        "mep_cycle_1": (1, 2, 3),
        "mep_cycle_2": (4, 5, 6),
        "mep_cycle_3": (7, 8, 9),
        "mep_diversified": (10, 11, 12),
    },
}


def cycles_for(organization_type: str) -> dict[str, tuple[int, ...]]:
    return CYCLES_BY_ORGANIZATION_TYPE.get(organization_type, {})


def item_grades(
    organization_type: str, cycle_code: str | None, grade_position: int | None
) -> tuple[int, ...]:
    if grade_position is not None:
        return (grade_position,)
    return cycles_for(organization_type).get(cycle_code or "", ())


def validate_item_scope(
    organization_type: str, cycle_code: str | None, grade_position: int | None
) -> None:
    if cycle_code is None:
        if grade_position is not None:
            raise HTTPException(422, "A catalog grade requires an educational cycle")
        return
    grades = cycles_for(organization_type).get(cycle_code)
    if grades is None or (grade_position is not None and grade_position not in grades):
        raise HTTPException(
            422, "Invalid educational cycle or grade for this organization"
        )


def compatible_grade(grades: tuple[int, ...], position: int | None) -> bool:
    return not grades or (position is not None and position in grades)


def publication_positions(grades: tuple[int, ...], position: int) -> tuple[int, ...]:
    if position != 0 and (not grades or (len(grades) > 1 and position in grades)):
        return position, 0
    return (position,)


def validate_document_scope(grades: tuple[int, ...], position: int) -> None:
    if not grades or position in grades or (position == 0 and len(grades) > 1):
        return
    raise HTTPException(422, "Document scope is outside the catalog cycle or grade")

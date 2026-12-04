from decimal import Decimal
from hashlib import sha256
from random import Random
from uuid import UUID

QUESTION_SECTIONS = ("single", "multiple", "binary", "matching", "short", "essay")


def question_section_rank(question: dict) -> int:
    kind = question["kind"]
    if (
        kind == "single"
        and len(question["options"]) == 2
        and {option["id"] for option in question["options"]} == {"yes", "no"}
    ):
        kind = "binary"
    return (
        QUESTION_SECTIONS.index(kind)
        if kind in QUESTION_SECTIONS
        else len(QUESTION_SECTIONS)
    )


def objective_grade(question: dict, answer, points: str) -> dict:
    """Exact-set scoring; open answers always require human review."""
    kind = question["kind"]
    if kind in ("essay", "short"):
        return {"points": None, "feedback": "", "manual": True}
    if kind == "single":
        correct = isinstance(answer, str) and [answer] == question["expected"]
    elif kind == "multiple":
        correct = (
            isinstance(answer, list)
            and len(answer) == len(set(answer))
            and set(answer) == set(question["expected"])
        )
    else:
        correct = isinstance(answer, dict) and answer == question["pairs"]
    return {
        "points": str(Decimal(points) if correct else Decimal(0)),
        "feedback": "",
        "manual": False,
    }


def public_question(item: dict) -> dict:
    content = item["content"]
    result = {
        "id": item["id"],
        "points": item["points"],
        "kind": content["kind"],
        "prompt": content["prompt"],
        "media": [
            {key: entry[key] for key in ("id", "label", "kind", "play_limit")}
            for entry in content.get("media", [])
        ],
        "options": content["options"],
    }
    if content["kind"] == "matching":
        order = content.get("matching_order")
        result["left"] = (
            list(order["categories"]) if order else sorted(content["pairs"])
        )
        result["right"] = (
            list(order["options"]) if order else sorted(content["pairs"].values())
        )
    return result


def attempt_questions(
    snapshots: list[dict], attempt_id: UUID, *, shuffle_within_sections: bool = False
) -> list[dict]:
    """Return a repeatable presentation order without changing answer identifiers."""
    questions = [
        (public_question(snapshot), snapshot["content"].get("matching_order"))
        for snapshot in snapshots
    ]
    random = Random(int.from_bytes(sha256(attempt_id.bytes).digest(), "big"))
    if shuffle_within_sections:
        random.shuffle(questions)
    questions.sort(key=lambda item: question_section_rank(item[0]))
    for question, matching_order in questions:
        if question["options"]:
            question["options"] = list(question["options"])
            random.shuffle(question["options"])
        if question["kind"] == "matching" and matching_order is None:
            random.shuffle(question["left"])
            random.shuffle(question["right"])
    return [question for question, _ in questions]

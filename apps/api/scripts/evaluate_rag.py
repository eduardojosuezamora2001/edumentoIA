"""Evaluate a synthetic published corpus through the real authenticated API.

Requires RAG_EVAL_ACCESS_TOKEN in the process environment. Never logs the token.
Consumes configured quotas and may incur provider charges; run deliberately.
"""

import argparse
import json
import os
import uuid
from pathlib import Path

import httpx


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-url", default="http://localhost:8000")
    parser.add_argument("--institution-id", required=True, type=uuid.UUID)
    parser.add_argument("--version-id", required=True, type=uuid.UUID)
    parser.add_argument(
        "--cases", type=Path, default=Path("tests/fixtures/rag_quality.json")
    )
    args = parser.parse_args()
    token = os.environ.get("RAG_EVAL_ACCESS_TOKEN")
    if not token:
        raise SystemExit(
            "Set RAG_EVAL_ACCESS_TOKEN without putting it in the command or repository"
        )
    cases = json.loads(args.cases.read_text(encoding="utf-8"))
    results = []
    with httpx.Client(
        timeout=90, headers={"Authorization": f"Bearer {token}"}
    ) as client:
        for index, case in enumerate(cases, start=1):
            response = client.post(
                f"{args.api_url.rstrip('/')}/api/v1/institutions/{args.institution_id}/curriculum/chat",
                json={
                    "prompt": case["question"],
                    "version_ids": [str(args.version_id)],
                },
            )
            if response.status_code != 200:
                results.append(
                    {
                        "case": index,
                        "passed": False,
                        "http_status": response.status_code,
                    }
                )
                continue
            answer = response.json()
            supported = answer["supported"] == case["expect_supported"]
            citations = answer["citations"]
            evidence = (
                not case["expect_supported"]
                or bool(citations)
                and any(
                    case.get("expected_quote", "").lower() in citation["quote"].lower()
                    for citation in citations
                )
                and all(
                    citation["page"] in case.get("allowed_pages", [citation["page"]])
                    and citation["version_id"] == str(args.version_id)
                    for citation in citations
                )
            )
            results.append({"case": index, "passed": bool(supported and evidence)})
    print(
        json.dumps(
            {
                "passed": sum(item["passed"] for item in results),
                "total": len(results),
                "cases": results,
            },
            indent=2,
        )
    )
    raise SystemExit(0 if all(item["passed"] for item in results) else 1)


if __name__ == "__main__":
    main()

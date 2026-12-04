"""Bounded read-only API smoke load using a real demo student session.

This is a latency and error check, not a capacity benchmark. It never writes data.
"""

import argparse
import asyncio
import getpass
import statistics
import time
from collections import Counter

import httpx

from app.core.config import get_settings

COLLEGE_ID = "fc873e9b-1694-f3f5-a074-6176d1556782"
GROUP_ID = "0685049a-a7d1-e99c-f29b-64e2be327637"
STUDENT_EMAIL = "student-college@edumentor.example.test"


async def run(base_url: str, duration: float, concurrency: int, password: str) -> int:
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_publishable_key:
        raise RuntimeError("Supabase Auth configuration is required")
    async with httpx.AsyncClient(timeout=20) as client:
        auth = await client.post(
            f"{settings.supabase_url}/auth/v1/token?grant_type=password",
            headers={"apikey": settings.supabase_publishable_key},
            json={"email": STUDENT_EMAIL, "password": password},
        )
        auth.raise_for_status()
        token = auth.json()["access_token"]
        path = f"/api/v1/institutions/{COLLEGE_ID}/classrooms/{GROUP_ID}/activities"
        headers = {"Authorization": f"Bearer {token}"}
        probe = await client.get(f"{base_url}{path}", headers=headers)
        probe.raise_for_status()
        latencies: list[float] = []
        statuses: Counter[int] = Counter()
        deadline = time.monotonic() + duration

        async def worker() -> None:
            while time.monotonic() < deadline:
                start = time.monotonic()
                try:
                    response = await client.get(f"{base_url}{path}", headers=headers)
                    statuses[response.status_code] += 1
                except httpx.HTTPError:
                    statuses[0] += 1
                latencies.append((time.monotonic() - start) * 1000)

        await asyncio.gather(*(worker() for _ in range(concurrency)))
    ordered = sorted(latencies)
    p95 = ordered[min(len(ordered) - 1, int(len(ordered) * 0.95))]
    print(
        f"requests={len(ordered)} status={dict(statuses)} "
        f"p50_ms={statistics.median(ordered):.0f} p95_ms={p95:.0f} "
        f"max_ms={ordered[-1]:.0f}"
    )
    return 0 if set(statuses) == {200} else 1


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--duration", type=float, default=10)
    parser.add_argument("--concurrency", type=int, default=2)
    args = parser.parse_args()
    if not 1 <= args.duration <= 60 or not 1 <= args.concurrency <= 8:
        parser.error("duration must be 1-60 seconds and concurrency 1-8")
    password = getpass.getpass("Temporary demo password: ")
    raise SystemExit(
        asyncio.run(
            run(args.base_url.rstrip("/"), args.duration, args.concurrency, password)
        )
    )


if __name__ == "__main__":
    main()

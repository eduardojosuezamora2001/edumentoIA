"""Separate worker process, sharing the locked Python environment of the monolith."""
import asyncio
import os
import sys
from pathlib import Path

api = Path(__file__).resolve().parents[1] / "api"
sys.path.insert(0, str(api))
os.chdir(api)

from app.documents_rag.worker import main  # noqa: E402

if __name__ == "__main__":
    asyncio.run(main("--once" in sys.argv))

"""Run browser E2E with an interactive password and no credential files."""

import argparse
import getpass
import os
import subprocess


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pnpm", default="pnpm")
    args = parser.parse_args()
    env = {
        **os.environ,
        "DEMO_E2E_PASSWORD": getpass.getpass("Temporary demo password: "),
    }
    raise SystemExit(
        subprocess.call(
            [
                args.pnpm,
                "--filter",
                "web",
                "exec",
                "playwright",
                "test",
                "--config",
                "playwright.live.config.ts",
            ],
            env=env,
        )
    )


if __name__ == "__main__":
    main()

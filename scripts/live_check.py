"""Opt-in paid smoke test. Kept outside pytest discovery."""

import os
from tempfile import TemporaryDirectory
from pathlib import Path

from src.config import Settings
from src.processing import Pipeline


def main():
    if not os.environ.get("OPENAI_API_KEY"):
        raise SystemExit("Set OPENAI_API_KEY before the paid smoke test.")
    with TemporaryDirectory() as directory:
        work = Path(directory)
        config = Settings.load("live")
        for mode in ("live", "replay"):
            pipe = Pipeline(Settings(mode, config.model, work / "captures"), work / f"{mode}.db")
            pipe.paths = [p for p in pipe.paths if p.stem == "wrong-price"]
            (row,) = pipe.batch()
            pipe.store.close()
            if row["difference"] != 2000 or not row["draft"] or row["draft"]["source"] != mode:
                raise SystemExit(
                    row["error"] or (row["draft"] or {}).get("error") or "Check INV-2 extraction"
                )
            print(mode, row["current"], row["draft"]["text"])


if __name__ == "__main__":
    main()

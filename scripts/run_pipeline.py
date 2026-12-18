import argparse

from src.config import MODES, Settings
from src.processing import Pipeline
from src.reconciliation import summarize


def main():
    parser = argparse.ArgumentParser(description="Process the registered invoice images.")
    parser.add_argument("--mode", choices=MODES)
    parser.add_argument("--retry-failed", action="store_true")
    args = parser.parse_args()
    pipe = Pipeline(Settings.load(args.mode))
    try:
        rows = pipe.batch(args.retry_failed)
        failures = 0
        for r in rows:
            error = r.get("refresh_error") or r["error"] or (r["draft"] or {}).get("error")
            failures += bool(error)
            print(r["id"], r["extraction"]["source"], r["status"], error or "")
        print("USD cents", summarize(rows))
        if failures:
            raise SystemExit(1)
    finally:
        pipe.store.close()


if __name__ == "__main__":
    main()

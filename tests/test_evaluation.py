from scripts.evaluate import run
from src.config import DATA, read


def test_evaluation(tmp_path):
    report, failures = run("simulation", tmp_path)
    assert not failures and "9/9 table rows pass" in report


def test_original_seeds_preserved(pipe):
    supplied = read(DATA.parent / "tasks/invoices/expected-seed-results.json")
    for seed in supplied:
        row = pipe.store.get(seed["file_id"])
        assert row["status"].lower() == seed["status"]
        for k in ("billed", "expected", "difference"):
            if k + "_cents" in seed:
                assert row[k] == seed[k + "_cents"]

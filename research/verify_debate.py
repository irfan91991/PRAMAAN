"""Run a real seven-stage debate with synthetic, externally shareable evidence."""
import json

from desk.config import load
from sources.provider import collect
from .engine import analyze


def main():
    load()
    result = analyze(collect("fixture"), "fixture", verify_fixture_model=True)
    verified = [row for row in result["model_calls"] if row["status"] == "validated"]
    passed = len(verified) == 7 and result["forecast"]["status"] == "pending"
    print(json.dumps({"status": "verified" if passed else "unavailable",
                      "scope": "Synthetic data, real model, isolated verification; paper ledger untouched.",
                      "model": result["model_status"], "stages": result["model_calls"],
                      "judge": result["judge"], "fixture_probability": result["forecast"]["p_outperform"],
                      "limitations": result["limitations"]}, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())

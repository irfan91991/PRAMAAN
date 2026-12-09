import argparse
import json
import sys

from . import config, storage


def main():
    config.load()
    parser = argparse.ArgumentParser(description="PRAMAAN research desk")
    parser.add_argument("command", choices=["serve","migrate","fixture","live-smoke","paper-step","paper-reset","paper-mark"])
    parser.add_argument("run_id", nargs="?", help="Root live research run for paper-step")
    parser.add_argument("--reason", help="Operator reason for a defensive reset")
    parser.add_argument("--symbol", default="INFY", help="NSE symbol for fixture or live-smoke")
    args = parser.parse_args()
    action = args.command
    if (action in ("paper-step", "paper-reset", "paper-mark")) != bool(args.run_id):
        parser.error("Paper commands require a root live run ID")
    if (action == "paper-reset") != bool(args.reason):
        parser.error("--reason is required for paper-reset and applies only to that command")
    if action in ("fixture", "live-smoke"):
        from sources.company_filings import COMPANIES
        if args.symbol not in COMPANIES:
            parser.error("Unsupported company")
    elif args.symbol != "INFY":
        parser.error("--symbol applies only to fixture and live-smoke")
    storage.migrate()
    if action == "serve":
        from .service import serve
        serve()
    elif action in ("paper-mark", "paper-reset"):
        from .live_paper import mark, reset_defensive
        with storage.database() as db:
            owner = db.execute("SELECT workspace FROM runs WHERE id=? AND mode='live' AND parent_id IS NULL AND symbol='INFY'",
                               (args.run_id,)).fetchone()
        if owner is None:
            parser.error("Expected an existing root live run")
        try:
            result = (mark(owner["workspace"]) if action == "paper-mark"
                      else reset_defensive(owner["workspace"], args.reason))
        except (ValueError, KeyError, OSError) as exc:
            print(f"Paper operation unavailable ({type(exc).__name__}). Check the valuation, grant and account status.",
                  file=sys.stderr)
            return 1
        print(json.dumps(result, indent=2))
    elif action == "paper-step":
        from .live_paper import process
        try:
            result = process(args.run_id)
        except (KeyError, ValueError, OSError) as exc:
            print(f"Paper step unavailable ({type(exc).__name__}). Check the live run and private feed configuration.",
                  file=sys.stderr)
            return 1
        print(json.dumps(result, indent=2))
    elif action != "migrate":
        from .service import start
        workspace = storage.session(None)
        mode = "live" if action == "live-smoke" else "fixture"
        run = start(workspace, mode, symbol=args.symbol)
        result = run["result"]
        outlook = result.get("filing_outlook")
        print(json.dumps({"id":run["id"],"mode":mode,"symbol":run["symbol"],"status":run["status"],
                          "sources":[i["kind"] for i in run["items"]],
                          "source_issues":run.get("source_issues", []),
                          "model":result.get("model_status"),"forecast":result.get("forecast",{}).get("status"),
                          **({"filing_outlook": {key: outlook[key] for key in
                             ("metric_label", "target_end", "projected_value", "unit")}} if outlook else {}),
                          "error":run.get("error"),"limitations":result.get("limitations",[])}, indent=2))
        return int(run["status"] != "succeeded")
    return 0


if __name__ == "__main__":
    sys.exit(main())

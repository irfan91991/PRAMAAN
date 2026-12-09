import argparse
import json
import sys

from . import config, storage


def main():
    config.load()
    parser = argparse.ArgumentParser(description="PRAMAAN research desk")
    parser.add_argument("command", choices=["serve","migrate","fixture","live-smoke"])
    action = parser.parse_args().command
    storage.migrate()
    if action == "serve":
        from .service import serve
        serve()
    elif action != "migrate":
        from .service import start
        workspace = storage.session(None)
        mode = "live" if action == "live-smoke" else "fixture"
        run = start(workspace, mode)
        result = run["result"]
        print(json.dumps({"id":run["id"],"mode":mode,"status":run["status"],
                          "sources":[i["kind"] for i in run["items"]],
                          "source_issues":run.get("source_issues", []),
                          "model":result.get("model_status"),"forecast":result.get("forecast",{}).get("status"),
                          "error":run.get("error"),"limitations":result.get("limitations",[])}, indent=2))
        return int(run["status"] != "succeeded")
    return 0


if __name__ == "__main__":
    sys.exit(main())

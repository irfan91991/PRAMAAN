# PRAMAAN

A research desk for Indian equities. The current local preview covers Infosys, with a working synthetic research and paper-account workflow. Live coverage is partial.

**New agent:** read PROJECT_MASTER.md, then [docs/PROGRESS.md](docs/PROGRESS.md) for the handoff, blockers and first tasks. The [validation record](docs/VALIDATION.md) distinguishes local fixture evidence from live checks.

## Start locally

From the repository root, run `make bootstrap migrate dev` and open http://127.0.0.1:8787. The desk opens a labeled fixture. Inspect a filing or forecast, open the paper portfolio, then use Challenge to compare an item with the saved run. The live refresh button attempts actual sources.

| Command | Purpose |
|---|---|
| `make fixture` | Run the deterministic one-company workflow from the CLI |
| `make verify` | Run Python tests and check browser JavaScript syntax |
| `make evaluate` | Regenerate docs/evaluation.json from the labeled development cases |
| `python3 -m research.model` | Check the configured model with one structured request |
| `python3 -m research.verify_debate` | Exercise the real model over labeled synthetic evidence |
| `make live-smoke` | Exercise the live desk and exit nonzero when degraded |
| `make pdf-reader` | Install the optional pinned PDF extraction dependency on Linux |
| `make build` | Pack the application in dist/pramaan.tar.gz |

The fixture works with Python's standard library. Use Python 3.11 or later and Node for the JavaScript syntax check. SQLite stores local state under .state/. The optional PDF reader also requires libseccomp.so.2. Set GEMINI_API_KEY privately in the ignored .env file and select the Gemini model via PRAMAAN_MODEL. The server reads configuration at startup. Environment settings are listed in .env.example.

The app is for education and paper research. Forecasts are judgmental and uncalibrated. The 20-session relative price event may be favorable even when both stock and benchmark fall. Accounts and fills in the fixture use synthetic prices. There is no live brokerage integration. OpenAI Codex assisted with development. Google Gemini is the selected live model provider. Gemini 3.1 Flash-Lite completed the three analyst calls, three cross-examinations and synthesis judge on synthetic evidence. The live news-only run withheld its forecast because financial inputs were missing.

See [design decisions](docs/DECISIONS.md), [source usage](docs/SOURCES.md), and the [recorded fixture demo](docs/media/fixture-demo.mp4).

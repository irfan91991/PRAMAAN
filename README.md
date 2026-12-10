# Pramaan

**An equity research desk for Indian company filings.** Open a company report, trace a figure to its source, and test how a different assumption changes the outlook. Pramaan follows 14 NSE-listed companies across 11 sectors.

### LIVE: https://pramaan-desk.onrender.com/

[Quick start](#quick-start) · [Explore a report](#explore-a-report) · [Company coverage](#company-coverage) · [Documentation](#documentation)

![Pramaan’s company selector and searchable directory, with options to start research or open a synthetic demo](docs/media/company-directory.png)

## Quick start

From the repository root, with **Python 3.11+** and **Make** installed, run:

```sh
make bootstrap
make dev
```

Open [localhost:8787](http://127.0.0.1:8787), choose **Tata Consultancy Services (TCS)**, and select **Start research**. The server creates and migrates a local SQLite database on first launch. The filing outlook works without an API key when two comparable annual figures are available.

To enable the three analysts and synthesis judge, create a local `.env` from the example, set `GROQ_API_KEY`, then restart the server. The default model is Groq’s `openai/gpt-oss-120b`. The example also includes keys for Gemini and OpenAI and settings for PostgreSQL. [Configuration example](.env.example)

## Explore a report

### Compare reported financials

On the Research homepage, switch between **Revenue** and **Operating cash flow**, then select a year to see the reported amount and year-over-year change.

![Infosys financials chart with operating cash flow selected, showing FY2024 through FY2026 and a 7.2% year-over-year decline in FY2026](docs/media/infosys-financials-chart.png)

### Follow a number back to the filing

In the TCS report below, two annual revenue figures drive the estimate. FY2025 revenue from operations was ₹2,55,324 crore and FY2026 revenue was ₹2,67,021 crore. Repeating that growth rate gives an FY2027 estimate of **₹2,79,253.87 crore**. Select either revenue citation to inspect the source, or expand **Reproduce filing outlook** for the inputs and formula.

![TCS research report showing two reported revenue bars, a hatched FY2027 estimate, and citations for the two annual filings](docs/media/tcs-filing-outlook.png)

### Test an assumption

Select **Challenge this thesis** → **Run a hypothetical scenario** and enter:

```text
growth -5 percentage points
```

The change report puts the original and revised estimates side by side. The original stays in **Saved runs**. You can also submit a filing excerpt, a supported source URL or a PDF, or remove one source to see which conclusions depend on it. Pramaan records how it verified each submission. [Challenge examples](docs/CHALLENGES.md) · [PDF support](docs/PDF.md)

### Check the next result

Open **Portfolio** from a live report to see the filing watchlist. It tracks the company, metric, target fiscal year and original estimate. When a later refresh finds a matching filing, the watchlist pairs the reported result with the estimate. Where three comparable observations are already available, **Check against a past filing** lets you inspect a historical comparison immediately.

## Company coverage

| Financial source | Companies | Reviewed annual period |
| --- | --- | --- |
| SEC filings | Infosys, Wipro, Dr. Reddy’s Laboratories, HDFC Bank | FY2026 |
| Issuer disclosures | TCS, Reliance Industries, Maruti Suzuki, Hindustan Unilever, Sun Pharma | FY2026 |
| Public Enterprises Survey | Coal India, SAIL, Indian Oil, NTPC, Bharat Electronics | FY2025 |

The metric follows the company’s accounts. HDFC Bank uses net interest revenue. The public-enterprise survey supplies net profit and identifies the reporting entity. Each report carries its own period and accounting basis. [Company-by-company evidence](docs/COMPANY_COVERAGE.md)

## How it works

1. **Collect evidence.** The desk saves the filing, reporting period and source location with each observation. Comparable values feed the financial calculations. Qualifying government announcements carry their own citations.
2. **Review the evidence.** With a model configured, three analysts take independent positions, review a peer objection and submit cited arguments to a separate judge. The application validates the selections and calculates the figures.
3. **Keep the research history.** Each comparison points back to its saved report. You can reopen either version and inspect the evidence, assumptions and decision that belonged to it. [Architecture decisions](docs/DECISIONS.md)

**Paper trading** is available through **Run synthetic demo**. It opens an isolated virtual account with ₹10 lakh and records simulated orders, fees and fills. The separate live stock-return forecast and paper execution paths require authorized market data. [Forecast methodology](docs/FORECASTS.md) · [Paper accounting](docs/PAPER.md)

## Development

| Command | Purpose |
| --- | --- |
| `make verify` | Run the Python tests and check JavaScript syntax with Node.js |
| `npm ci --prefix ui && make verify-accessibility` | Check the main interface states with axe on Node.js 22.12+ |
| `make pdf-reader` | Install the optional Linux PDF and OCR dependencies |
| `python3 -m desk fixture --symbol WIPRO` | Run a reproducible synthetic case for one company |
| `make build` | Package the application and documentation in `dist/pramaan.tar.gz` |

## Documentation

[Product walkthrough](docs/DEMO.md) · [Source register](docs/SOURCES.md) · [Validation results](docs/VALIDATION.md) · [Deployment and recovery](docs/DEPLOY.md) · [Implementation status](docs/MASTER_AUDIT.md)

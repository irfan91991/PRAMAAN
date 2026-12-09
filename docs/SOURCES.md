# Source register

The initial instrument is Infosys Limited (NSE cash-market symbol INFY, EQ series). Market history for the US-listed ADR would measure a different security. All checks below were performed on 9 December 2026 from the development environment. Deployment connectivity requires a separate check.

| Input | Retrieval observed | Scope in this build |
| --- | --- | --- |
| Exchange and index | NSE’s public MCP accepted initialization and tool discovery. Dated history returned a positive INFY EQ close for 9 December and the index snapshot returned a Nifty 50 close for the same date. | Technical feasibility only. The paper desk withholds these records because the referenced terms restrict storage, publication and use in virtual trading or simulations. |
| Company financials | The application fetched both FY2025 and FY2026 consolidated annual revenue from the CC0 Figurewell distribution of SEC financial statement facts. The direct SEC API returned HTTP 403. | The original Form 20-F, exact row locators, accession, archive release and retrieval time are attached to each fact. The archive path covers one annual filing. |
| Company news | A fresh call to the GOV.UK Search and Content APIs found the Department for Science, Innovation and Technology’s 3 December release about UK–India AI pilots. The parser recovered one relevant list item naming Infosys. | Published government statements in the last 30 days, in English. These are attributed announcements. Their scope is narrower than general company news. |
| Sentiment | A fresh run calculated vocabulary counts over the one retained passage. No directional words from the method’s lexicon occurred. | This small, single-publisher sample measures expressed wording. Its output records its counts, evidence IDs, lookback, lexicon and method. |
| Calendar and execution observations | Available from the synthetic development corpus. | Actual exchange session, adjustment, liquidity and execution data require a permitted provider. The fixture calendar is solely a simulation schedule. |

## Market observation checks

The documented Bhavcopy endpoint is `https://mcp.nseindia.in/bhavcopy/cm/mcp`. Version 1.0.0 negotiated protocol 2025-03-26. Direct HTTPS JSON-RPC requests used `initialize`, `tools/list`, and `tools/call`. The discovered stock-history input was `{"symbol":"INFY","months":1,"endDate":"2026-12-09"}`. The returned row contained symbol, series, exchange date and close. The index-snapshot input was `{"date":"2026-12-09","filter":"Nifty 50"}`. The substring filter also returned Nifty 500, so the check selected the exact index name and row date. The single-date stock lookup returned a bare number and could not establish a session by itself. Raw market values are excluded from project files. [NSE MCP](https://www.nseindia.in/nse-mcp)

NSE describes informational, noncommercial AI access and unadjusted end-of-day history. Its site terms explicitly restrict use in simulation and public redistribution. There is no documented separate project entitlement. Live quote/benchmark display, market-data export, paper execution and model training from this source are disabled. An operator must secure coverage of the intended use or supply another licensed provider. Upstox’s public policy restricts display to other users, including educational/paper-trading platforms. [NSE terms, section 8](https://www.nseindia.in/static/nse-terms-of-use) · [Upstox API usage policy](https://upstox.com/developer/api-documentation/api-usage-policy/)

## Filing evidence

The research-tool cross-check found the row “Revenues | 49,244 | 44,490 | 10.7% | 48,211 | 2.1%” in Exhibit 99.4, consolidated IFRS comprehensive income, three months, INR crore. The first two values refer to the quarters ended 30 September 2026 and 30 September 2025. The six-month, USD and standalone tables have different scopes. This documented manual extraction supplies an exact citation for review. It does not count as an application-runtime fetch or enter live research. [Official fact sheet, Exhibit 99.4](https://www.sec.gov/Archives/edgar/data/1067491/000106749126000044/exv99w04.htm)

SEC describes EDGAR public filings as free to access and reuse. Its company-concept API provides issuer-wide structured facts. A successful application response retains the original fact row, stable accession, source digest, JSON pointer, filing date, period, unit and retrieval time. When a precise acceptance timestamp is unavailable, the adapter uses a conservative availability boundary after the filing date. Older and revised accessions remain distinguishable. The adapter’s full-year figures and the quarterly Exhibit 99.4 cross-check are different datasets. [SEC API](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) · [SEC reuse terms](https://www.sec.gov/about/webmaster-frequently-asked-questions)

## News and sentiment

Contains public sector information licensed under the Open Government Licence v3.0. GOV.UK publishes most of its government-authored text under this licence. Only attributed passages in official GOV.UK news stories and releases are ingested. Quoted third-party blocks, images and attachments are omitted. Each qualifying record carries attribution and a licence link. [GOV.UK terms](https://www.gov.uk/help/terms-conditions) · [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/)

The adapter requests six search hits, checks the newest three, and extracts up to two short issuer-mention passages per page. It accepts only public GOV.UK paths, matching document type and path, and publication/update times within the 30-day window. A company-specific search may miss relevant events. A repeated source URL is counted once. Updates retain retrieval time, passage locator, text and raw-document digest. Sentiment covers the retained passages only, weighted one count per matched word. The current source has very low coverage. GDELT was also tested and returned HTTP 429. [GOV.UK announcement used for the runtime check](https://www.gov.uk/government/news/british-ai-innovators-team-up-with-leading-indian-tech-firms-to-put-ai-to-work)

## Local verification

Run `python3 -m unittest -v sources.test_provider` for source selection, field validation, public endpoint restrictions, exact visible passage and amendment lineage checks. The source checks passed on 9 December. This network command exercises the application adapter from the current runtime:

```sh
python3 -c 'from sources.provider import collect_detailed; rows, gaps = collect_detailed("live"); print([(r["kind"], r["observed_at"]) for r in rows], gaps)'
```

The development host returned news and sentiment with observation time `2026-12-03T09:48:00Z`, a filing HTTP 403 and the market-licence gap. The caller may persist these explicit partial results. If no source succeeds, `collect("live")` raises `SourceUnavailable`.

The source reader limits provider responses to 1 MiB, declines redirects/compression, pins its TLS connection to a vetted public IP and excludes user-supplied hosts. A separate Python process parses government article bodies under CPU, memory, wall-time and capability limits. This adapter inspects selected text only and makes no claim about arbitrary visually hidden content.

## Fixtures and verification deltas

`fixtures/infosys.json` contains invented values and an explicit synthetic session schedule. `fixtures/infosys-amendments.json` contains a later amended quarterly figure. Its `supersedes` field identifies the original. A matching URL or full passage admits the independently loaded fixture record in a fixture branch. Extra unsupported text fails whole-passage matching. In live runs a supported GOV.UK URL retrieves its own current official record under the same scope and time checks. Text is compared to independently collected passages. Submitted text cannot create a new source record by itself.

## Follow-up source checks

The runtime's SEC company-concept request returned HTTP 403 again. A HEAD request to the SEC's quarterly financial statement ZIP also returned HTTP 403. The archive is a potential offline acquisition path from a permitted environment, subject to confirming its filing coverage. [SEC Financial Statement Data Sets](https://www.sec.gov/data-research/sec-markets-data/financial-statement-data-sets)

NSE's data policy addresses historical and delayed records as well as real-time products. Section 7.4 covers provision to virtual-trading and simulation applications. Global Datafeeds also explicitly excludes simulation applications. A retail or ordinary display subscription would not establish permission for this desk. [NSE policy](https://www.nseindia.in/static/market-data/nse-data-policy) · [Global Datafeeds product conditions](https://globaldatafeeds.in/asdf/)

## Runtime annual filing verification

On 9 December the application retrieved two rows over HTTPS from Figurewell's CC0 distribution of the SEC Financial Statement Data Sets. The exact document is Infosys Limited Form 20-F for the year ending 31 March 2026, accession 0001193125-26-270520. The SEC filing detail records acceptance at 11:03:56 Eastern on 15 June 2026. Its consolidated statements of comprehensive income report revenue in USD millions. The FY2025 and FY2026 amounts were 19,277 and 20,158. These independently match the distribution's USD amounts of 19,277,000,000 and 20,158,000,000. Both comparisons are as presented in this filing. [SEC annual filing](https://www.sec.gov/Archives/edgar/data/1067491/000119312526270520/infy-20260331.htm) · [SEC acceptance](https://www.sec.gov/Archives/edgar/data/1067491/000119312526270520/0001193125-26-270520-index.htm) · [Figurewell dataset and licence](https://huggingface.co/datasets/CyberMax-tools/figurewell-sec-xbrl-financials)

The reviewed archive revision is 63433fec044d25fa9e96654882441ed647f36177. The adapter requests two records beginning at row 2093071 of facts/train. It validates the server's release identifier, accession, entity, ticker, form, period, duration, taxonomy, revenue tag and currency. It stores the returned row, original and distribution locators, raw-response SHA-256 and timestamps. A changed revision requires rechecking the row indices and primary-source agreement. A fresh retrieval of this archive establishes the reported annual facts. More recent quarterly results, subsequent corrections and same-day filing discovery remain outside this path. The primary connector now requests the revenue-from-contracts tag actually used in this filing.

## Current-session market data feasibility

The SEBI circular of 8 May 2026 describes a 30-day lag and a legal agreement for investor-education price sharing. It specifies a separate one-day simulation-lab provision for NISM. The NIFTY Indices terms also require a licence to use or distribute index data. The reviewed educational route cannot supply a current-session NSE stock and benchmark pair for this desk. A historical replay would still require applicable permissions and an explicit historical observation clock. [SEBI circular](https://www.sebi.gov.in/legal/circulars/may-2026/norms-for-sharing-and-usage-of-price-data-for-educational-purposes_101293.html) · [NSE Indices terms](https://www.niftyindices.com/disclaimer)

The published NSE equities schedule covers 2026, including exceptional sessions. The 20-session forecast from 9 December reaches January 2027. No official 2027 equities calendar was located during this check. The fixture uses only its declared synthetic sessions. [NSE market timings and holidays](https://www.nseindia.in/resources/exchange-communication-holidays)

## Comparative earnings, operating cash flow and liquidity

The live collector retrieved the following additional audited figures from the reviewed Figurewell release on 9 December 2026. Each pair was checked against the consolidated statements in the same Infosys FY2026 Form 20-F. Amounts below are USD millions. The application stores USD, preserves the raw row and gives separate locators for the statement and distribution. [Original Form 20-F](https://www.sec.gov/Archives/edgar/data/1067491/000119312526270520/infy-20260331.htm) · [Figurewell dataset and licence](https://huggingface.co/datasets/CyberMax-tools/figurewell-sec-xbrl-financials)

| Filing measure | FY2025 | FY2026 | Statement | Distribution row indices, FY2025 / FY2026 |
|---|---:|---:|---|---|
| Consolidated net profit including noncontrolling interests | 3,162 | 3,316 | Consolidated statements of cash flows, opening net profit | 2093019 / 2093020 |
| Net cash generated by operating activities | 4,351 | 4,039 | Consolidated statements of cash flows, operating subtotal | 2092801 / 2092802 |
| Total current assets | 11,359 | 10,912 | Consolidated balance sheet | 2092822 / 2092823 |
| Total current liabilities | 5,012 | 5,516 | Consolidated balance sheet | 2092834 / 2092835 |

Cash flow and net profit cover the twelve months ending 31 March of the indicated year. Current assets and liabilities are balances at the close of that date. The collector validates the IFRS tag, period type, period end, currency, accession and distribution revision before admitting these figures. It loads these comparative pairs when revenue from the same accession is present. A failure in the supplemental retrieval preserves the existing revenue and records the coverage gap.

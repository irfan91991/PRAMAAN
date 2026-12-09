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

## Multi-company financial evidence

The 10 December 2026 catalog links listed operating entities by NSE symbol and ISIN. For SEC filers the desk also checks CIK, US ticker and the filing accession. Sector labels describe the desk's coverage. The listing check uses identifiers only. [NSE listed-equity identifiers](https://archives.nseindia.com/content/equities/EQUITY_L.csv)

| NSE symbol | Reviewed reporting scope | Exact-period figures independently matched to the filing (INR millions, FY2025 → FY2026) |
|---|---|---|
| WIPRO | Consolidated IFRS fiscal years ending 31 March | Revenue 890,884 → 926,240. Net profit 132,180 → 132,655. Operating cash flow 169,426 → 149,316. [Wipro Form 20-F](https://www.sec.gov/Archives/edgar/data/1123799/000119312526253514/wit-20260331.htm) |
| DRREDDY | Consolidated IFRS fiscal years ending 31 March | Revenue 325,535 → 335,933. Net profit 57,245 → 42,466. Operating cash flow 46,428 → 56,755. PDF pages 115 and 121 in the issuer copy. [Issuer Form 20-F](https://www.drreddys.com/cms/sites/default/files/2026-05/Form_20F_March_2026.pdf) |
| HDFCBANK | Consolidated US GAAP as filed on Form 20-F | Net interest revenue 1,404,485.6 → 1,499,769.5. Total assets at each year end 48,187,671.1 → 52,621,193.2. The bank's interest measure and point-in-time assets have distinct metric identifiers. [HDFC Bank Form 20-F](https://www.sec.gov/Archives/edgar/data/1144967/000119312526322004/d88195d20f.htm) |

The application retrieved all 16 comparative observations for these three companies in a runtime check. The archive reader pins the reviewed distribution revision and checks its exact pair of rows, year, period type, CIK, ADR ticker, accession, accounting taxonomy, tag, currency and annual filing type. Values are normalized to INR. Rows remain linked to their original statements and archive locators. Each report preserves a conservative availability timestamp and its actual retrieval time. [Figurewell CC0 SEC archive](https://huggingface.co/datasets/CyberMax-tools/figurewell-sec-xbrl-financials)

Five additional issuers have historical financial coverage from the Ministry of Heavy Industries' written reply to Lok Sabha question 2941 on 10 March 2026. Annexure I reports net profit in INR lakh for the individual named public enterprises for FY2023, FY2024 and FY2025. Separate subsidiaries can have their own rows, and consolidation is unspecified for this series. The desk displays the source as a government survey and preserves this accounting limitation. The Ministry permits reproduction with attribution and accurate context, except separately identified third-party material. [Official answer and Annexure I](https://www.heavyindustries.gov.in/sites/default/files/2026-03/lsauq_2941.pdf) · [Ministry reproduction policy](https://www.heavyindustries.gov.in/copyright-policy)

| Symbol | Named enterprise | Source locator (PDF page, serial number) |
|---|---|---|
| COALINDIA | Coal India Ltd. | 2, 4 |
| SAIL | Steel Authority of India Ltd. | 2, 22 |
| IOC | Indian Oil Corporation Ltd. | 2, 26 |
| NTPC | NTPC Ltd. | 3, 66 |
| BEL | Bharat Electronics Ltd. | 6, 215 |

The runtime downloaded the government report and verified its SHA-256 against the independently checked document, `14187e50823df3e87694bf294464c9cb46453e147092757db3c238d748dc4c82`, before admitting any transcribed values. A changed report requires a new row review. All 15 survey values were available in the 10 December run. More recent earnings and group-wide accounting for these five companies require separate sources.

The five direct issuer disclosure profiles (TCS, RELIANCE, MARUTI, HINDUNILVR and SUNPHARMA) return dated, pinned published observations. Each links the corresponding original disclosure, exact reporting basis, scale and statement locator, including the continuing-operations and restatement notes where applicable. Their retrieval mode distinguishes these observations from financial figures independently downloaded on each run. Full filing contents are excluded from the profiles. [Issuer profile definitions](../sources/issuer_disclosures.py)

The 30-day GOV.UK press-release search is scoped by issuer name. Only independently fetched passages that mention the selected company enter its sentiment corpus. In the initial 14-company collector check on 10 December only Infosys had qualifying GOV.UK coverage. Wipro's FY2027 Q2 release is independently retrieved at its exact issuer URL. The connector verifies the issuer, quarter and reviewed visible result and records the original publication boundary and a passage locator. It withholds the observation if that content changes or becomes unavailable. All 14 companies also have separate synthetic demos. [Wipro FY2027 Q2 release](https://www.wipro.com/newsroom/press-releases/2026/wipro-announces-results-for-the-quarter-ended-september-30-2026/)

An upstream timeout or temporary HTTP response (408, 429 or 5xx) during a WIPRO, DRREDDY or HDFCBANK archive read can use a pinned copy of the original CC0 pair. The fallback was populated from the 16 actual responses' filing observations retrieved at 19:08 UTC on 9 December. It retains their raw row, original response hash, original retrieval time, accession and dataset revision. The evidence view discloses the failed refresh and snapshot, and the source issues record the failure. The desk validates the packaged snapshot hash and all issuer/row fields before publication. A revision, identity, period, format or source-permission mismatch does not invoke this fallback. A controlled HTTP 429 comparison retained all 16 rows with their original source identities across the three companies. These are historical annual observations only. [Reviewed SEC pairs](../sources/reviewed_sec_pairs.json)

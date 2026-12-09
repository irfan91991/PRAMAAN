# Reviewing a challenge

Challenge starts from the selected run's saved evidence and writes a child snapshot. Open the original run in history to inspect the prior claims and portfolio. A challenge with no admitted change reuses the saved decision and records the verification result.

## Revisions, withdrawals and removal

The fixture has a synthetic issuer withdrawal at `https://issuer.example/infosys/withdrawal-1`. Submit this URL against the original Infosys fixture. The independently loaded notice identifies the earlier revenue observation. The child records the notice in `source_notices`, excludes the withdrawn amount, drops the dependent year-on-year calculation and issues no paper proposal. Repeating the notice in a descendant reuses the result. A superseding filing must agree with its target on financial context and come from a later publication.

Remove from comparison is a sensitivity test. It excludes the selected item and any dependent news-tone measurement from the child's inputs. This operation creates no issuer notice. The same saved parent supports both comparisons.

## Publication time and changed bulletins

A live comparison uses timezone-aware provider timestamps. New news passages must meet the provider's 30-day publication lookback. Updating an old document does not reset its original publication date. The live freeze excludes records published in the future. A synthetic fixture comparison has a separately bounded clock through the end of the fixture reference date in India. Its later amendment and withdrawal retain their actual simulated release times. The child's original knowledge cutoff and its most recent admitted delta time remain separately visible.

When a judge submits an already retained GOV.UK news URL, the connector re-reads that page for the selected company. A complete, newer extraction can replace passages. A dated, explicit GOV.UK `withdrawn_notice` retires the page's retained passages and records a publisher notice in the child. The vocabulary count is rebuilt from the remaining corpus. An unavailable page or incomplete extraction preserves the saved decision and records the verification issue. An issuer withdrawal requires a separately sourced notice identifying the filing it withdraws. [GOV.UK withdrawal contract](https://content-api.publishing.service.gov.uk/reference.html)

Wipro's FY2027 Q2 release is a supported exact URL. Against a saved Wipro report that predates the connector, the app re-fetches the published result, verifies the visible quarterly income passage, and allows the synthesis judge to cite it when selecting scenario assumptions. Against a report that already contains the same statement, it reuses the decision. [Wipro results](https://www.wipro.com/newsroom/press-releases/2026/wipro-announces-results-for-the-quarter-ended-september-30-2026/)

The fixture withdrawal demonstrates the workflow with synthetic data. A live filing withdrawal still depends on a supported independently retrieved record carrying explicit revision lineage. The GOV.UK extractor is limited to its supported visible-text selection and two eligible passages per page.

Run `python3 -m unittest -v tests.test_challenges` for the local retraction, publication-time, frozen snapshot and bulletin revision checks. The bulletin revision test exercises the actual extractor on controlled provider responses.

## Challenging a live run with an annual filing

Paste the HTTPS filing detail or primary document link for an Infosys annual report. The URL identifies an accession. The desk reads provider data through its existing server-controlled connectors. For the FY2026 Form 20-F it independently retrieves the reviewed archive rows for revenue, net profit, operating cash flow, current assets and current liabilities. Its detail page and report link identify the same observations. Repeating either link reuses the saved decision when the relevant facts are already present. [FY2026 filing detail](https://www.sec.gov/Archives/edgar/data/1067491/000119312526270520/0001193125-26-270520-index.htm)

For another recent Form 20-F or 20-F/A, the desk checks the accession, issuer, form, report date and primary filename against SEC submissions metadata. It then looks for one matching annual IFRS revenue disclosure in USD for that accession. The stored evidence includes the acceptance time, source hashes and locators for both the fact and filing metadata. This path covers the current report year. Access depends on both SEC endpoints. Direct requests returned HTTP 403 on the development host on 9 December 2026. [EDGAR submissions and XBRL APIs](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)

An amendment may replace a saved fact when the filing history identifies a unique original annual filing for the same report date, the accepted amendment is later, the financial context agrees and the reported value changed. A competing figure without that lineage stays excluded. Fixture inputs, unrelated exhibits, absent rows and unsupported documents give no authority to withdraw a live filing. Controlled metadata and fact responses exercise an unfamiliar amendment, repeat submissions through the index, an unrelated exhibit, future publication and removal followed by attempted restoration.

## Comparing methods across releases

Each recomputed child records the parent and child prompt version, model adapter, distinct model versions returned by validated provider calls, forecast calculation version and research risk-policy version. The comparison shows changes to those fields alongside the evidence changes. Older runs supply the version fields already present in their saved results. A missing historical version stays unknown. An unsupported input reuses the saved method and decision even after a software update.

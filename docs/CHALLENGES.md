# Reviewing a challenge

Challenge starts from the selected run's saved evidence and writes a child snapshot. Open the original run in history to inspect the prior claims and portfolio. A challenge with no admitted change reuses the saved decision and records the verification result.

## Revisions, withdrawals and removal

The fixture has a synthetic issuer withdrawal at `https://issuer.example/infosys/withdrawal-1`. Submit this URL against the original Infosys fixture. The independently loaded notice identifies the earlier revenue observation. The child records the notice in `source_notices`, excludes the withdrawn amount, drops the dependent year-on-year calculation and issues no paper proposal. Repeating the notice in a descendant reuses the result. A superseding filing must agree with its target on financial context and come from a later publication.

Remove from comparison is a sensitivity test. It excludes the selected item and any dependent news-tone measurement from the child's inputs. This operation creates no issuer notice. The same saved parent supports both comparisons.

## Publication time and changed bulletins

A live comparison uses timezone-aware provider timestamps. New news passages must meet the provider's 30-day publication lookback. Updating an old document does not reset its original publication date. The live freeze excludes records published in the future. A synthetic fixture comparison has a separately bounded clock through the end of the fixture reference date in India. Its later amendment and withdrawal retain their actual simulated release times. The child's original knowledge cutoff and its most recent admitted delta time remain separately visible.

When a judge submits an already retained GOV.UK news URL, the connector re-reads that page. A complete, newer extraction can replace removed passages in the child. The derived vocabulary count is then rebuilt from its retained news corpus. An unavailable page or incomplete newer extraction preserves the saved decision and records the verification issue. A change to an article's selected passages supplies an article revision. An issuer withdrawal requires a separately sourced notice identifying the filing it withdraws.

The fixture withdrawal demonstrates the workflow with synthetic data. A live filing withdrawal still depends on a supported independently retrieved record carrying explicit revision lineage. The GOV.UK extractor is limited to its supported visible-text selection and two eligible passages per page.

Run `python3 -m unittest -v tests.test_challenges` for the local retraction, publication-time, frozen snapshot and bulletin revision checks. The bulletin revision test exercises the actual extractor on controlled provider responses.

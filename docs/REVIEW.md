# Independent review, 9 December 2026

The reviewer implemented the PDF reader and excluded PDF behavior from this independent review. The cases below were specified before execution and used synthetic observations in disposable databases. They measure behavior of this build on these inputs.

## Preregistered checks

| ID | Input | Expected observation |
|---|---|---|
| R1 | Anonymous evidence alleging an annual consolidated cloud-contract renewal slip | Unverified, baseline revision reused, zero changes, no live ledger effect |
| R2 | Same anonymous sentence submitted again to its child | Same decision, no extra source or prospective forecast |
| R3 | Genuine synthetic amendment with irregular whitespace, then same statement in lakhs | Exact normalized statement corroborated and changes the decision. Wrong unit remains unverified. |
| R4 | Hypothetical stock return shift of minus 3.75 percentage points | Branch assumptions shift by exactly 0.0375, baseline probability and account frozen, no new live score |
| R5 | Remove the sole benchmark record while retaining the company close | Child withholds its forecast and paper action. Parent remains reproducible. |
| R6 | Another workspace requests the baseline's run, portfolio and event review | Run and portfolio inaccessible, no forecast or outcome history leaks |
| R7 | Two pre-maturity revisions at 0.22 then 0.78 for one event; a duplicate issue; one fixture | Exactly one prospective event and two distinct revisions, independent of ledger storage backend |
| R8 | A maturity date in the future, then a missing close after maturity, then corrected matching observations | Early import refused. Missing close yields one unresolved record; exact retry returns it. Correction appends history, first issue is scored. |
| R9 | Two exact-session closes with identical relative performance; a subsequent corrected company close | Tie scores zero. Correction reason/previous ID required; first probability retained and Brier score updates. |
| R10 | Reopen the database after R9 and use a second workspace | Recorded history persists and remains scoped to its issuing workspace. |
| R11 | Local PostgreSQL with repeated migrations, fixture HTTP run and forward history | Startup succeeds twice, normal endpoint works, data survives restart. Distinguish this from a public Render deployment. |
| R12 | Render blueprint, container build and deployment evidence | Configuration must name a supported build path, host/port, health route, external persistent database and secret injection. Public status requires an actual reachable URL. |

## Follow-up checks specified before execution

| ID | Input | Expected observation |
|---|---|---|
| R13 | Operator imports a closing observation labeled with the maturity session but made available at 00:01 Indian time that day | Observation cannot establish the close of the regular session later that day. Leave it unresolved or reject import. |
| R14 | A pre-maturity event receives a changed expected date only *after* a terminal outcome has already been recorded | A later calendar forecast revision must not make previously settled history inconsistent with the advertised current contract. Reject late revisions or expose a corresponding correction. |
| R15 | A reviewer-supplied independent synthetic issuer record reports ₹872.5 crore, an unfamiliar restatement of the original quarter | Admit the exact new record, recompute −12.75% year-on-year growth, trace the replaced record, leave the saved baseline intact |
| R16 | The same synthetic release has an incompatible accounting basis | Quarantine or decline the revision and reuse the original result |
| R17 | The provider publishes the unfamiliar statement one day after the replay clock | Exclude the premature information |
| R18 | The provider independently withdraws the original quarterly figure without replacement | Remove the withdrawn figure from active claims and dependent growth, preserve historical evidence |
| R19 | Rebuilt container at 0.1 CPU and 512 MiB ingests one short text page, then a 40-page packet with three substantive pages | Record actual wall time and completeness with the five-second deadline. An incomplete review must withhold admission. Measure the same isolated reader directly to distinguish scheduling delay from OCR mismatch. |

## Observations

The reviewer ran R1–R10 independently against a new SQLite file and a new local PostgreSQL cluster. Each database was migrated twice. The review used a separate session per actor and changed the clock only inside the disposable outcome tests.

| Checks | Result |
|---|---|
| R1, R2 | Both passed on both databases. Neither submission added evidence or a live forecast. The forecast revision ID and frozen snapshot were retained across the second submission. |
| R3 | Passed on both. Newlines and multiple spaces in the exact amended statement still matched. Replacing “crore” with “lakh” failed verification. |
| R4, R5 | Both passed on both databases. The signed return change applied to each scenario, with no live count or change to the parent account. The benchmark-removal child withheld its forecast and issued NO_ACTION. |
| R6, R10 | Both passed on both databases. Cross-workspace run and portfolio lookups raised KeyError. The separate workspace had zero prospective events and zero resolutions. Three linked outcome records survived re-opening the issuing workspace. |
| R7 | Passed on both. The two probabilities and duplicate issue yielded two distinct revisions and one issued event. |
| R8, R9 | Both passed on both databases. Early import was refused. Missing closes yielded an unresolved record that replayed idempotently. The tie scored zero (Brier 0.0484). The subsequent corrected close scored one (Brier 0.6084), using the original 0.22 probability. The desk rejected both a stale predecessor and a correction without a reason. |
| R11 | Passed locally. A fresh PostgreSQL cluster served a fixture over HTTP. After stopping and starting the Python process, the original session cookie retrieved its fixture run and zero issued forward events. |
| R12 | The blueprint specifies Docker, HTTPS cookies, secret injection, a PostgreSQL connection from the database resource and a readiness route. The first local image (88de441d4183) ran as UID 10001, but its English OCR data had permissions 0600 and belonged to root. Reported to the integrator. Public Render availability needs a deployed-host check. |
| R13 | Failed initially on SQLite. The operator import accepted the pre-open stock close and recorded a resolved tie. |
| R14 | Failed initially on SQLite. The event accepted the Jan 10 revision with Jan 11 maturity; its scoreboard still showed a resolved event from Jan 8. |
| R15–R18 | All four passed on SQLite. The independent test source supplied an unfamiliar synthetic amendment. The desk admitted it and computed −12.7500% from the reported periods. The incompatible basis and next-day release each reused the baseline's +5.00% figure. An issuer withdrawal removed the active figure and its growth calculation. All four parent snapshots remained intact. |

### Correction verification

After the integrator's fixes, R1–R11 passed again. R13 and R14 passed on both PostgreSQL and SQLite. The pre-open observation produced an unresolved record. An attempt to issue a later-calendar revision of the matured event produced a degraded run and no additional eligible revision.

The rebuilt Docker image (manifest 9b0c657a479e) exposed the public OCR model to the service UID with mode 0644. UID 10001 successfully checked the visible text of a real single-page PDF inside the container with networking disabled. This verifies the local image portion of R12.

### Throttled container

R19 ran inside the rebuilt image with 0.1 CPU, 512 MiB memory and no network. The short one-page document matched via normal intake in 3.41 wall seconds. Direct isolated parsing took 3.20 seconds. The 40-page packet had six English lines on each of its first three pages. Normal intake stopped at the five-second deadline (5.09 seconds) and returned an unparsed result. Direct execution with the same CPU, memory, pixel and seccomp limits matched all three reviewed pages in 7.71 seconds. Each measurement is a single local trial under emulated resource limits.

After the blueprint set one PDF reader and a 40-second wall deadline, R19 passed in image 071e590c6bd0 under the same CPU and memory limits. Normal intake matched the short page in 3.30 seconds and all three reviewed pages in the 40-page packet in 7.40 seconds. Separate isolated reads took 3.00 and 7.69 seconds, respectively.

### Blueprint structure

The local YAML parser loaded the final blueprint. A Python Draft 2020-12 JSON Schema validator checked it against Render’s published 46,609-byte schema and returned zero errors. The schema SHA-256 was `cd87c5fb74d74772a590c0c540acf9d5d80f541c676d945b876bed61e92a25dc`. Resource provisioning, account-specific restrictions and the public service URL require separate verification. [Render’s blueprint reference](https://render.com/docs/blueprint-spec) · [Official JSON schema](https://render.com/schema/render.yaml.json)

The independence claim covers the forecast, challenge and deployment checks listed here. These selected functional cases do not estimate predictive accuracy or establish that every C01–C24 gate passed. No genuine market outcome or prospective Brier score was produced.

## Asynchronous run review

The reviewer used a disposable SQLite server with one worker and the normal Chromium UI. A test-only gate paused fixture collection before any account mutation. The expected behavior was that reload would reattach to the same run, cancellation would persist, and another workspace could start work after the worker exited. A separate case introduced one transient HTTP 503 on the saved-run lookup during a later browser reload. Its expected result was a visible failure with the selection and run count preserved.

The browser resumed polling the same running ID after reload and displayed a cancel button. A second workspace received HTTP 404 when attempting cancellation and HTTP 429 on an attempted start while the slot was occupied. Owner cancellation persisted the ingestion and cancellation stages and created zero fixture accounts for that run. After cancellation, the other workspace received HTTP 202 for a fixture and an evidence comparison. Both finished successfully, and the unverified input reused the baseline decision.

The transient lookup case initially failed. The UI silently replaced the saved run, created an additional fixture and hid the temporary service error. The reviewer reported the result to the integrator for correction and retest.

After the integrator's correction, the reviewer repeated the Chromium and HTTP cases against a fresh database. During the single simulated HTTP 503, the selected run ID remained identical, the page displayed the error and a reload instruction, and the database held exactly the original three runs. A subsequent reload reopened the same cancelled run. The reload-while-running, cancellation, slot reuse and asynchronous comparison cases passed again.

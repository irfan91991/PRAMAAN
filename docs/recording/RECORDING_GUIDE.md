# Recording Pramaan

**Target cut: 5 minutes 55 seconds.** Follow one real forecast from filing to watchlist, then challenge a synthetic decision with a correction, a rumor and two versions of the same PDF. Record the opening shot last. The three-minute cut and the paste-ready inputs are below.

## Before you press record

- Open the project in a fresh private browser window for the homepage shot. Keep that same window through the walkthrough so its saved runs stay accessible. For local recording, run `make dev` in the project root and open [the local desk](http://127.0.0.1:8787/).
- Keep [the clean voice track](voiceover.txt), [the readable PDF](infosys-amendment.pdf) and [the clipped PDF](infosys-clipped.pdf) handy. Rehearse TCS once and check that both PDFs produce the expected results in the setup you will film. The local PDF reader can be installed with `make pdf-reader`.
- Record at 1920 × 1080. Frame one question per shot. Put the pointer beside a number, hold for two seconds, then click. Trim network waits between click and result. Keep the date, units and mode visible whenever possible.
- Record one **TCS — Live research** parent and one **INFY — Synthetic demo** parent. Note their timestamps in **Saved runs**. Start each new example from the designated parent so the before and after numbers match the script.

## Full script and shot list

The quoted paragraphs are the complete spoken track. Times are edit targets, including breathing room and quiet time to read the screen.

### 0:00–0:15 | Cold open · one line, two decisions

**On screen.** Record this insert after scene 10. Start on the full PDF with “950 crore” visible. Cut to its Change report showing 55% and 35%. Keep “Comparison from demo” in the crop. On the last sentence, cut to the homepage.

> One line in this document takes the chance of Infosys beating the index from fifty-five percent to thirty-five. What happens to that simulated forecast when the same line is cut off?

### 0:15–0:40 | Research · find a question worth asking

**On screen.** In a fresh workspace, show Company research. In Infosys financials, select Revenue and FY2026, then Operating cash flow and FY2026. Pause on the change under the chart and the Form 20-F link. Under Browse companies type `TCS`, then click Tata Consultancy Services. The row starts research. Alternatively select TCS in Company and click Start research.

> This is Pramaan, a research desk for Indian equities. On the homepage, Infosys reported higher revenue in fiscal twenty twenty-six, but operating cash flow fell about seven percent. Both numbers come from the same annual filing. Let’s open Tata Consultancy Services and see how a reported number becomes an estimate we can actually check.

### 0:40–1:14 | Research · follow the money into the filing

**On screen.** Keep the Live research badge and Evidence cutoff in frame. In Annual filing outlook, select FY2026, then the revenue citation dated 2026-03-31. It opens its Evidence notebook entry. Hold on the amount, period, source locator and timestamp. Return to the card, select FY2027 est., and expand Reproduce filing outlook. In Research audit → Published claims, open Reproduce calculation on the revenue change.

> T C S reported about two lakh sixty-seven thousand crore rupees in revenue from operations. Clicking that figure takes me to the statement it came from. Back in the chart, the first two years are reported. The third is our estimate. If the last annual growth rate repeats, revenue reaches about two lakh seventy-nine thousand crore. Here are the two inputs, the growth rate and the formula.

### 1:14–1:38 | Research and Portfolio · test the method against an actual

**On screen.** Open Check against a past filing. Hold on the estimated and reported FY2026 amounts. Click Open filing watchlist. Show TCS, target 2027-03-31, and Trend estimate. Click Open report on that row to return to the original.

> How well would that rule have worked a year earlier? It would have overshot the reported result by about one point three percent. For the coming year, the filing watchlist keeps the estimate and its target date together. A later research refresh can pair it with the actual figure once a matching filing arrives.

### 1:38–2:06 | Challenge · change one assumption

**On screen.** From the original TCS report choose Challenge this thesis → Run a hypothetical scenario. Paste `growth -5 percentage points`. Click Compare with saved run. Hold the Change report on Before ₹2,79,253.87 crore and After ₹2,65,902.82 crore. Briefly open Inspect resulting research to show the scenario premise.

> Suppose growth slows by five percentage points. I’ll enter exactly that assumption. The two reported years stay the same. Next year’s estimate drops by more than thirteen thousand crore rupees. That whole difference comes from changing one assumption. I can reopen the original report whenever I want to challenge a different part of it.

### 2:06–2:39 | Research · put the analysts in the same argument

**On screen.** Under Research select Infosys (INFY) → Run synthetic demo. Note the time of this root run. Keep Synthetic demo visible. Show Research summary, scroll to Analyst perspectives, then Research audit → Cross-examination. Show the business analyst’s response to the skeptical analyst. All remaining company examples use this synthetic root.

> Now I’ll switch to the Infosys synthetic demo. We can follow the entire decision using invented financials and prices. The business analyst sees recovering demand in five percent sales growth. The skeptic asks whether investors have already priced that in. The market analyst asks how much of a move the index could explain. Open cross-examination and you can see one analyst take up another’s objection. The judge keeps that objection alongside the thesis.

### 2:39–3:00 | Research · interpret the probability

**On screen.** Return to Simulated outlook. Point to 55%, the NIFTY 50 label, the sensitivity range and 20 sessions. Open Market forecast assumptions and contract to show modeled returns and weights. Keep the horizon and benchmark visible during the first line.

> Fifty-five percent means scenarios carrying fifty-five percent of the weight put the stock ahead of the Nifty Fifty after twenty sessions. It could beat the index even if both fall. Move a little weight between outcomes and the estimate ranges from forty-five to sixty-five percent. You can inspect the assumptions behind that spread.

### 3:00–3:27 | Portfolio · follow a single paper fill

**On screen.** Click Portfolio. Show Synthetic account, Available cash, Holdings and Order ledger. Frame the INFY row under Paper fills and zoom to Shares, Price, Fee and Net cash change. Open Order checks or Fill references once. Keep the fill price separate from the marked price in Holdings.

> Here’s what that judgment did in a ten lakh rupee practice account. The ledger shows a purchase of sixty-six shares. The fill price was just over twelve hundred rupees a share. Add the fee of thirty-nine rupees and sixty-five paise, and the cash debit comes to seventy-nine thousand three hundred twenty-six rupees and eleven paise. That debit explains the remaining balance.

### 3:27–3:52 | Challenge · a rumor and a what-if

**On screen.** On the original Infosys demo, choose Challenge → Add evidence text. Paste the anonymous note from the input card. Submit and hold on Unverified and the reuse message. Restore the original demo. Choose Run a hypothetical scenario, paste `stock return -5 percentage points`, and submit. Show both outcomes in quick succession.

> First, an anonymous note claims pricing has changed. Pramaan records the submission, looks for corroboration, and reuses the saved decision. Now I’ll make an explicit what-if. Shift the stock return down five percentage points. In this particular set of scenarios, none of the modeled outcomes still beats the index. The report labels this as a scenario.

### 3:52–4:25 | Challenge · what a correction changes

**On screen.** Restore the original Infosys demo. Choose Add evidence text and paste the full amendment, or Check a source URL and paste its fixture URL. Submit. Show Evidence corroborated, Retired evidence IDs, the changed probability and Paper decision. Click Portfolio on this child to show Comparison only and Proposed portfolio consequence.

> Here’s a stronger challenge. The simulated issuer corrected quarterly revenue from one thousand fifty crore to nine hundred fifty crore. Last year was one thousand crore. So what looked like five percent growth is actually a five percent decline. Pramaan finds the matching amendment, retires the old figure, and cuts the probability from fifty-five to thirty-five percent. The new comparison makes no paper proposal. The original account still has its sixty-six shares.

### 4:25–4:57 | Challenge · the PDF reveal

**On screen.** Record two separate uploads, each starting from the same original Infosys demo. For each, choose Upload a PDF → Choose file → Compare with saved run. Use infosys-amendment.pdf first, then infosys-clipped.pdf. In the edit, show the two rendered pages side by side, then the two actual Change reports. Highlight “agreed on 1” versus “agreed on 0” and 35% versus 55%.

> Now for the document from the opening. In the first PDF, you can read the nine hundred fifty crore figure on the page. The document reader sees it too, and the desk can match the passage to the amendment. In the second PDF, the same sentence is in the text layer, but the amount falls off the edge of the page. This time the visual check fails. The original fifty-five percent decision stands.

### 4:57–5:28 | Challenge · withdrawing a source versus asking to omit it

**On screen.** Restore the original demo. Choose Check a source URL and submit the withdrawal URL. Hold on Issuer retraction → Publisher and issuer notices and Retired evidence IDs. Restore the original again. Choose Compare without a source and select the revenue statement dated 2026-09-30. Show Source excluded from this comparison and Recorded differences. Both rehearsed branches show 50% with no proposal.

> A correction supplies a replacement number. A withdrawal takes the old number off the table. This issuer notice withdraws the quarterly figure entirely, so the growth calculation loses an input. I can also ask what the report would say if I excluded that source myself. The second comparison records that I chose to leave it out. Anyone reviewing the two runs can tell who made that decision.

### 5:28–5:55 | Close · what the viewer can verify

**On screen.** Open Research → Saved runs → original INFY — Synthetic demo. Show 55% again, then briefly show the original holding. Finish on the unchanged root report or the change report beside the original. Overlay the measured result “15/15 synthetic workflow cases passed · 13/13 comparisons preserved the parent” with small credit “Project holdout review, 9 Dec 2026”. Leave the last frame readable for two seconds.

> Back in the original run, the probability is still fifty-five percent and the paper holding is still there. In the project’s recorded evaluation, all fifteen synthetic workflow cases passed. All thirteen comparisons preserved the original report and account. If you disagree with a conclusion in Pramaan, you can point to the exact source or assumption you would change, and see what follows.

## Copy-and-paste challenge card

Use **Compare with saved run** after every entry. To restore a parent, click **Research → Saved runs**, select the original company and mode by timestamp, and return to **Challenge**. Selecting the company alone changes the picker for the next run. It does not reopen a saved report. The `.example` URLs below are identifiers recognized by the synthetic connector. Paste them into the app.

| Starting report | Comparison type | Input | Rehearsed result |
| --- | --- | --- | --- |
| TCS · Live research | Run a hypothetical scenario | `growth -5 percentage points` | **Assumption tested**. FY2027 estimate moves from ₹2,79,253.87 crore to ₹2,65,902.82 crore. |
| INFY · Synthetic demo | Add evidence text | `An anonymous desk note claims pricing has changed.` | **Unverified**. Saved 55% decision reused. |
| INFY · Synthetic demo | Run a hypothetical scenario | `stock return -5 percentage points` | **Assumption tested**. 55% → 0%, no paper proposal. |
| INFY · Synthetic demo | Add evidence text | Paste the full sentence immediately below this table. | **Evidence corroborated**. 55% → 35%, no proposal. |
| INFY · Synthetic demo | Check a source URL | `https://issuer.example/infosys/amendment-1` | Same corrected observation as the exact text. |
| INFY · Synthetic demo | Upload a PDF | [Readable amendment](infosys-amendment.pdf) | One page agrees with OCR. **Evidence corroborated**, 35%. |
| INFY · Synthetic demo | Upload a PDF | [Clipped copy](infosys-clipped.pdf) | Zero pages agree with OCR. **Unverified**, original 55% reused. |
| INFY · Synthetic demo | Check a source URL | `https://issuer.example/infosys/withdrawal-1` | **Issuer retraction**. 55% → 50%, the revenue growth claim drops out, no proposal. |
| INFY · Synthetic demo | Compare without a source | Choose the **2026-09-30 · revenue · Synthetic quarterly statement** entry. | **Source excluded from this comparison**. 55% → 50%, no proposal. The original still contains the record. |

**Exact amendment text** — paste as a single line, including the final period.

```text
The amended synthetic filing reports consolidated quarterly revenue of INR 950 crore for the period ended 2026-09-30.
```

**For a judge who supplies their own input.** First identify the company and original run. Use **Add evidence text** for a factual passage, **Check a source URL** for a supported official document, or **Run a hypothetical scenario** for a premise. For a PDF, choose a file up to 1 MiB. The reader checks at most the first three pages of an eligible document, and requires agreement with the rendered page and a matching source record for admission. Read the actual verification decision on screen. Retrying a previously admitted submission can produce **Already in the saved report**. [PDF reader scope](../PDF.md) · [Challenge behavior](../CHALLENGES.md)

## Numbers to keep beside the recording monitor

| Screen | Values to match |
| --- | --- |
| Homepage · Infosys FY2025 → FY2026 | Revenue US$19,277m → US$20,158m (+4.6%). Operating cash flow US$4,351m → US$4,039m (−7.2%). Both metrics are in US dollars. |
| TCS · live annual figures | FY2025 ₹2,55,324 crore → FY2026 ₹2,67,021 crore. Repeat-growth estimate for year ending 31 March 2027 is ₹2,79,253.87 crore. The five-point scenario gives ₹2,65,902.82 crore. |
| TCS · historical check | For FY2026 the earlier trend gave ₹2,70,619.51 crore compared with ₹2,67,021 crore reported, about 1.3% above the actual. |
| INFY · synthetic quarterly comparison | Prior ₹1,000 crore, original ₹1,050 crore, amended ₹950 crore. That changes year-on-year growth from +5% to −5%. |
| INFY · synthetic portfolio | Opening cash ₹10,00,000. Fill 66 × ₹1,201.31 plus ₹39.65 fee = ₹79,326.11 debited. Remaining cash ₹9,20,673.89. The holding is marked at ₹1,200.10 per share. |

## If the viewer opens another panel

| Where to click | What to show or say |
| --- | --- |
| Research → Research summary / What to watch | Read the actual change condition from the selected run. A configured live model can select different arguments. The fixture has repeatable analyst responses for filming. |
| Evidence notebook → a dated record → Open source | Show the date, passage, locator and publisher. Open the external link for a live filing. The home chart also links directly to the Infosys Form 20-F. |
| Research audit → Source coverage / Dossier coverage | Show which source categories were available. Qualifying announcements or news-tone records appear only when the connector supplied them. |
| Research audit → Published claims | Open a calculated claim, follow each input citation, and compare its reporting period and unit. |
| Market forecast assumptions and contract / Forecast eligibility in this run / Workspace forward results | Show modeled outcomes and maturity. Synthetic probabilities and scenario branches do not earn a prospective performance record. Live stock and benchmark coverage determines whether a market forecast can be issued. |
| Run details and limitations | Show the cutoff, stage status, model status and recorded model calls for the run on screen. If a live model is unavailable, use the live filing calculation and show the debate in the labeled fixture. |
| Portfolio → Holdings / Order ledger / Paper fills | Follow the same symbol and share count through the records. Expand Exposure by sector, Order checks, Account events, Fill references, Modeled stress loss or Risk checks where present. These show the controls and references for that account. |
| Portfolio from a comparison | Show **Comparison only → Proposed portfolio consequence**. Reopen the root before displaying actual virtual cash or fills. |
| Challenge → Recorded differences / Inspect resulting research | Expand the detailed changes, then open the child report. A retirement or withdrawal can also expose retired IDs and issuer notices. Use Saved runs to retrieve the starting report. |
| Company directory / sector coverage | Search by name, symbol or sector. The directory covers 14 companies across 11 sectors. HDFC Bank uses net interest revenue. The government-survey series uses net profit. Keep the company, period and unit in frame when changing sectors. |

## Free voiceover and final edit

**My pick for this recording is Microsoft Clipchamp.** Its free editor puts text-to-speech clips directly on the same timeline as the screen capture. You can correct the pronunciation of a company or an amount by replacing one clip. Microsoft lists free AI voiceovers and free, watermark-free 1080p export with free features. [Voice generator](https://clipchamp.com/en/features/ai-voice-over-generator/) · [Free plan](https://clipchamp.com/en/pricing/)

1. Create a 16:9 project and import your screen captures. Choose **Record & create → Text to speech**. Preview an English (India) voice if available. Audition it with “Pramaan. T C S. Nine hundred fifty crore rupees.” Choose the voice that pronounces those three naturally. [Microsoft voiceover instructions](https://support.microsoft.com/en-us/clipchamp/how-to-add-voiceovers-to-videos)
2. Paste one paragraph at a time from [voiceover.txt](voiceover.txt). Each blank line starts a new scene. Start at normal pitch and roughly 145–150 spoken words per minute. Pause after each comparison and move the next clip to the matching screen. For pronunciation, try “Pruh-maan” in the audio input and retain **Pramaan** in captions. Use “T C S”, “Nifty Fifty”, and “crore” in the spoken track.
3. Keep the exact figures visible while the voice rounds them. Generate captions after the edit. Proofread **Pramaan**, **Infosys**, **TCS**, **NIFTY 50**, **crore**, and all percentages. Add small “Live filing research” and “Synthetic demo” overlays only where a close crop would hide the native mode badge.
4. Export at **1080p** using your capture and free features. Play the final minute once on a phone. The PDF amount, verification outcome and two percentage figures should still be readable. [Clipchamp export options](https://clipchamp.com/en/video-editor/)

## If the submission is capped at three minutes

Keep the same screen footage and use this shorter spoken cut. Approximate time marks leave space for clicks and close-ups.

| Time | Picture | Voiceover |
| --- | --- | --- |
| 0:00–0:18 | Full PDF → corrected probability → homepage | “One corrected revenue figure changes a simulated forecast from fifty-five percent to thirty-five. I’ll show you the evidence it takes to move that number, and what happens when the evidence fails.” |
| 0:18–0:50 | TCS citation, formula, past filing, watchlist | “This is Pramaan. Open T C S, click its reported revenue, and you can see the filing behind it. Repeat the last annual growth rate and next year’s estimate is about two lakh seventy-nine thousand crore rupees. Used one year earlier, the same rule overshot the actual result by about one point three percent. The watchlist keeps the new estimate for comparison with a future filing.” |
| 0:50–1:10 | Submit live growth scenario, hold Before and After | “What if growth slows by five percentage points? With the same two financial statements, the estimate drops by more than thirteen thousand crore. The original report is still saved.” |
| 1:10–1:38 | Cut to Infosys synthetic debate, 55%, then paper fill | “Here’s the separate Infosys simulation. Sales grew, but the skeptic asks whether that growth was already priced in. The judge records the objection. Across the weighted scenarios, the stock has a fifty-five percent chance of beating the Nifty Fifty over twenty sessions. The paper ledger records sixty-six shares and the fee paid.” |
| 1:38–2:03 | Anonymous note → Unverified, readable PDF → Evidence corroborated | “An anonymous pricing claim leaves the decision alone. A matching issuer amendment changes it. Revenue was nine hundred fifty crore, against one thousand crore a year earlier. That makes reported growth a decline. The simulated probability falls to thirty-five percent, and the revised report makes no paper proposal.” |
| 2:03–2:33 | Clipped PDF beside readable PDF, verification counts, withdrawal notice | “Now look at the second copy. Its hidden text contains the number, but the visible page cuts it off. The reader catches the mismatch. The decision stays at fifty-five percent. When the issuer actually withdraws the figure, the desk removes the growth calculation that depended on it.” |
| 2:33–2:55 | Original saved research and holdings, closing evaluation card | “I can reopen the original and see exactly what the desk knew at the time. In the recorded evaluation, all fifteen synthetic workflow cases passed. All thirteen comparisons preserved the original report and account. That’s what I want from a research tool when someone hands me a better piece of evidence.” |

## Recording fallback

If the live filing source is unavailable, reopen a saved **TCS — Live research** report in the same workspace and show its actual cutoff. Change “Let’s open” to “Here’s a saved report” in the narration. If neither is available, [the earlier captured live research](../media/desk-demo.mp4) can illustrate the older interface if labeled as an earlier recording. The synthetic section can be recorded in full locally. If PDF review returns “unparsed” or reaches a deadline, use the text or URL for the amendment take and record the PDF contrast on the local setup with the reader installed. [Local setup](../../README.md) · [PDF setup](../PDF.md)

**Verification scope.** The TCS live figures, watchlist and growth comparison were checked locally, with external model calls disabled for that rehearsal. The synthetic probabilities, branch decisions, account and both supplied PDF outcomes were exercised with the repository workflow. Browser checks covered switching pages, opening evidence, the TCS scenario, the fixture, the anonymous note, amendment, withdrawal and clipped upload. Live inputs can change with later filings. The evaluation numbers used in the closing card are the project's dated results for synthetic workflow cases. [Recorded holdout results](../HOLDOUT.md)

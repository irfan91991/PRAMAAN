# PRAMAAN walkthrough

[Watch the narrated product demo](recording/pramaan-demo.mp4) (3 minutes 26 seconds, Gemini voiceover and English captions). The recording follows a TCS filing outlook and then challenges the Infosys synthetic account using text, scenarios, PDFs, a withdrawal notice and source exclusion.

For a new recording, use the [timed script and shot list](recording/RECORDING_GUIDE.md). It includes a clean TTS track, two ready-to-upload challenge PDFs and the expected result for each take.

## Live walkthrough without a market feed

1. Select TCS and click **Refresh live research**. Open **Annual filing outlook** and follow the two annual revenue citations. Show **Reproduce filing outlook**, then **Check against a past filing** to compare the same calculation with actual FY2026 revenue.
2. Choose **Challenge this thesis**, select **Run a hypothetical scenario**, and enter `growth -5 percentage points`. Compare the two filing estimates. Reopen the original report to show its unchanged assumptions.
3. Open **Portfolio** to see the tracked company and fiscal year. A later matching live filing supplies the actual value. Try HDFC Bank for net interest revenue or Coal India for survey net profit with an older reporting vintage.
4. Use **Run synthetic demo** only when demonstrating the separate market-probability and paper-fill workflow. The captions below describe the previous screen layout.

## Recorded product tour

[Watch the captioned desk demo](media/desk-demo.mp4). The opening screens show a fresh live Infosys research run from a local application server on 10 December 2026. The subsequent screens show the labeled synthetic fixture. Enable English captions in a player that supports MP4 subtitles. The earlier [fixture-only recording](media/fixture-demo.mp4) remains available.

The captured live run, `bae8a164cc7e87c63775dcdac88e2aeb`, began at 00:24 IST. The application retrieved ten FY2025 and FY2026 annual financial observations from Infosys Form 20-F, accession `0001193125-26-270520`. Seven Gemini 3.1 Flash-Lite selections passed validation across the analysts, cross-examinations and judge. Price and benchmark coverage was insufficient for a live forecast.

| Screen | What to inspect |
|---|---|
| [Live research](media/live-research.png) | Research mode, source coverage, thesis and withheld forecast |
| [Live filing](media/live-filing.png) | Company, period, financial statement locator, publication time and attribution |
| [Calculation](media/live-calculation.png) | Reproducible year-on-year revenue change in USD |
| [Analysts](media/live-analysts.png) | Three perspectives and their cited premises or evidence gaps |
| [Fixture research](media/fixture-research.png) · [Fixture evidence](media/fixture-evidence.png) | Synthetic baseline, 20-session judgmental probability and inspected passage |
| [Fixture portfolio](media/fixture-portfolio.png) · [Paper fill](media/fixture-fill.png) | Virtual cash, held shares, executed fixture price, fee and cash movement |
| [Scenario](media/fixture-comparison.png) · [Amendment](media/fixture-amendment.png) · [Withdrawal](media/fixture-withdrawal.png) | Changes from distinct frozen baselines and their evidence decisions |
| [PDF review](media/fixture-pdf.png) | A clipped synthetic statement retained for audit after its extracted text differed from its rendered page |

## Demonstrate the expanded research desk

Open Research and use **Company to research** to switch sectors. Choose TCS, HDFC Bank or Maruti Suzuki, then select **Refresh live research**. Open the dated statement and calculation, then challenge the saved report. For a contrasting source, choose Coal India. Its figures come from a government survey through FY2025. **Run synthetic demo** works for the selected company with shared invented inputs and an isolated ledger. Saved runs keep their company when reopened. The recording shows the earlier Infosys workflow. [Coverage matrix](COMPANY_COVERAGE.md)

## Six-minute guided demonstration

1. **First minute — open Research.** Select Refresh live research. Identify the run time and source coverage. Explain that the model can review the filing even when missing stock and index references prevent a prospective price forecast.
2. **Second minute — inspect a number.** Open the FY2026 revenue citation, then Published claims and Reproduce calculation. The annual statement reports USD 20.158 billion for FY2026 and USD 19.277 billion for FY2025. Their difference divided by FY2025 revenue is about 4.57%. Open the analyst perspectives and cross-examination to show how arguments cite a source or record a gap.
3. **Third minute — demonstrate a committed probability.** Run the labeled fixture. Its 55% estimate is the sum of the weights for simulated outcomes where the stock's return exceeds the index's. Open the portfolio to inspect the isolated purchase, slippage, fee, marked holding and remaining cash. Explain that this is educational paper research.
4. **Fourth minute — challenge the baseline.** Select Challenge and add a hypothetical premise of `stock return -5 percentage points`. Inspect the changed comparison, then return to the saved original fixture. Submit an unfamiliar unsupported claim and inspect the recorded reason for reusing the decision.
5. **Fifth minute — distinguish a revision from a withdrawal.** From the original fixture, submit `https://issuer.example/infosys/amendment-1` as a source URL. Inspect the amended revenue and changed paper decision. Return to the same original fixture and submit `https://issuer.example/infosys/withdrawal-1`. Show the retired evidence ID and the missing derived calculation.
6. **Final minute — show the limits.** Compare live and fixture labels, open one of the recorded run histories, and explain the available evidence. For a judge-supplied document use the PDF route and review its page-level verification result. Report the development suite and the independent review with their scope. State that the 20-session prospective results require real future observations.

## Repeat the recording

Start the application with the server-side Gemini key configured and an isolated local database. Start Chromium's matching driver on loopback. Run `python3 ui/verify_browser.py --live --media /path/to/new/capture --driver http://127.0.0.1:18931 --url http://127.0.0.1:8787`. The capture verifies live filing retrieval and seven validated model stages before writing the mixed live/fixture recording. It also checks both Research and Challenge at a 390 px viewport. A source outage can prevent a new capture. Use the dated recording with its original labels during an outage.

To include the PDF segment, install the optional rendered reader with `make pdf-reader`. Supply `--pdf-review /path/to/clipped-fixture.pdf` to the browser command. Generate the exact local test document from the project root with this script:

```python
import base64
import json
from pathlib import Path
from tests.test_pdf import packet

amendment, = json.loads(Path("fixtures/infosys-amendments.json").read_text())
pages = [(300, [amendment["text"]])]
Path("clipped-fixture.pdf").write_bytes(base64.b64decode(packet(pages)))
```

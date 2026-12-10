"""Exercise the served desk in Chromium and optionally capture the demonstrated runs."""
import argparse
import base64
import json
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path


class Browser:
    def __init__(self, driver):
        self.driver = driver.rstrip("/")
        args = ["--headless", "--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu",
                "--window-size=1360,1000", "--force-device-scale-factor=1", "--hide-scrollbars"]
        self.session = self.request("/session", {
            "capabilities": {"alwaysMatch": {"browserName": "chrome", "goog:chromeOptions": {"args": args}}}
        })["sessionId"]

    def request(self, path, payload=None, method=None):
        raw = None if payload is None else json.dumps(payload).encode()
        req = urllib.request.Request(self.driver + path, data=raw, method=method,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.load(resp)["value"]
        except urllib.error.HTTPError as exc:
            raise RuntimeError(exc.read().decode(errors="replace")) from exc

    def call(self, path, payload=None):
        return self.request("/session/" + self.session + path, payload)

    def script(self, expression, *args):
        return self.call("/execute/sync", {"script": expression, "args": list(args)})

    def wait(self, condition, timeout=35):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.script("return Boolean(" + condition + ")"):
                return
            time.sleep(.2)
        raise RuntimeError("UI condition timed out: " + condition + "\n" +
                           self.script("return document.body.innerText.slice(0,2200)"))

    def capture(self):
        return base64.b64decode(self.call("/screenshot"))

    def close(self):
        self.request("/session/" + self.session, method="DELETE")


class Recorder:
    def __init__(self, browser, destination):
        self.browser = browser
        self.destination = destination
        self.temp = tempfile.TemporaryDirectory(prefix="pramaan-capture-")
        self.raw = Path(self.temp.name) / "browser.mp4"
        self.captions = []
        self.stop = threading.Event()
        self.frames = 0
        self.error = None
        self.process = subprocess.Popen([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "image2pipe",
            "-framerate", "4", "-i", "pipe:0", "-an", "-c:v", "libx264", "-threads", "2",
            "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-pix_fmt", "yuv420p", "-movflags",
            "+faststart", str(self.raw)
        ], stdin=subprocess.PIPE)
        self.thread = threading.Thread(target=self.record, daemon=True)
        self.thread.start()

    def record(self):
        try:
            while not self.stop.is_set():
                start = time.monotonic()
                self.process.stdin.write(self.browser.capture())
                self.frames += 1
                self.stop.wait(max(0, .25 - (time.monotonic() - start)))
        except Exception as exc:
            self.error = exc
        finally:
            self.process.stdin.close()

    def caption(self, text):
        self.captions.append((self.frames, text))

    def close(self):
        self.stop.set()
        self.thread.join()
        if self.process.wait() or self.error or self.frames < 4:
            raise RuntimeError(f"Video capture failed after {self.frames} frames") from self.error
        def timestamp(frame):
            seconds, subsecond = divmod(frame * 250, 1000)
            mins, sec = divmod(seconds, 60)
            return f"00:{mins:02}:{sec:02}.{subsecond:03}"
        cues = ["WEBVTT", ""]
        for (start, text), (stop, _) in zip(self.captions, self.captions[1:] + [(self.frames, "")]):
            if start < stop:
                cues.extend([f"{timestamp(start)} --> {timestamp(stop)}", text, ""])
        subtitle = Path(self.temp.name) / "captions.vtt"
        subtitle.write_text("\n".join(cues))
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(self.raw),
                        "-i", str(subtitle), "-map", "0:v", "-map", "1:s", "-c:v", "copy",
                        "-c:s", "mov_text", "-metadata:s:s:0", "language=eng", "-disposition:s:0",
                        "default", "-movflags", "+faststart", str(self.destination)], check=True)
        self.temp.cleanup()


def verify(browser, url, media, live=False, pdf_review=None, axe_path=None):
    browser.call("/url", {"url": url})
    browser.wait("document.querySelector('[aria-label^=\"Run synthetic demo\"]:enabled')")
    if browser.script("return state.run !== null"):
        raise AssertionError("A new visit should wait for the visitor to choose a research mode")
    browser.script("const s=document.querySelector('[aria-label=\"Search companies\"]'); s.value='pharmaceuticals'; s.dispatchEvent(new Event('input'))")
    browser.wait("document.querySelectorAll('.company-entry').length === 2")
    browser.wait("document.querySelector('.directory-count').textContent === '2 companies'")
    browser.script("document.querySelector('[aria-label^=\"Run synthetic demo\"]').click()")
    browser.wait("document.querySelector('.evidence') && document.querySelector('.prob')?.textContent.includes('%')")
    baseline = browser.script('return sessionStorage.getItem("pramaan.run")')
    recorder = None
    if media:
        media.mkdir(parents=True, exist_ok=True)

    def caption(text):
        if recorder:
            recorder.caption(text)

    def hold(seconds=2):
        if media:
            time.sleep(seconds)

    def screenshot(name):
        if media:
            (media / (name + ".png")).write_bytes(browser.capture())

    if axe_path:
        browser.script(axe_path.read_text())

    def accessibility(view):
        if not axe_path:
            return
        report = browser.call("/execute/async", {"script": """
            const done = arguments[arguments.length - 1];
            axe.run(document, {runOnly:{type:'tag', values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}})
              .then(r => done({passes:r.passes.length, incomplete:r.incomplete.map(i=>i.id),
                               violations:r.violations.map(v=>({id:v.id,nodes:v.nodes.map(n=>n.target)}))}))
              .catch(e => done({error:String(e)}));
        """, "args":[]})
        print(view, json.dumps(report), flush=True)
        if report.get("error") or report.get("violations"):
            raise AssertionError(f"Accessibility failures on {view}")

    def click(selector):
        browser.script("document.querySelector(arguments[0]).click()", selector)

    def scroll(selector):
        browser.script("document.querySelector(arguments[0]).scrollIntoView({behavior:'smooth',block:'start'})", selector)
        time.sleep(.6)

    def select_baseline():
        click('nav [href="#research"]')
        browser.script("const s=document.querySelector('[aria-label=\"Open a saved run\"]'); s.value=arguments[0]; s.dispatchEvent(new Event('change'))", baseline)
        browser.wait("state.run?.mode === 'fixture' && !document.querySelector('.actions button').disabled")
        browser.script("scrollTo({top:0,behavior:'instant'})")

    try:
        if live:
            click(".actions button.primary")
            browser.wait("state.run?.mode === 'live' && !document.querySelector('.actions button').disabled", timeout=200)
            run = browser.script("return state.run")
            phases = [c["stage"] for c in run["result"]["model_calls"] if c["status"] == "validated"]
            filings = [i for i in run["items"] if i["kind"] == "filing" and not i["fixture"]]
            if len(set(phases)) != 7 or not filings or not run["result"]["model_status"].startswith("gemini"):
                raise AssertionError(f"Live capture incomplete: filings={len(filings)}, stages={len(set(phases))}, "
                                     f"model={run['result']['model_status']}, issues={run.get('source_issues', [])}, "
                                     f"limitations={run['result'].get('limitations', [])}")
            outlook = run["result"].get("filing_outlook")
            if not outlook or outlook["metric"] != "revenue" or not browser.script("return Boolean(document.querySelector('.filing-outlook'))"):
                raise AssertionError("The real annual filing outlook did not render")
            print("Live capture:", run["id"], run["created_at"], run["result"]["model_status"],
                  "validated stages:",len(set(phases)), "filing accession:", filings[0]["accession"], flush=True)
            if media:
                recorder = Recorder(browser, media / "desk-demo.mp4")
            caption("Live Infosys research verifies annual financials and runs Gemini. The filing outlook uses a repeat-growth scenario from reported numbers.")
            screenshot("live-research")
            hold(5)
            filing = max((r for r in filings if r.get("metric") == "revenue"), key=lambda r:r["period_end"])
            browser.script("showEvidence(arguments[0])", filing["id"])
            browser.wait("document.querySelector('.evidence[open] blockquote')")
            caption("Open the filing. The citation identifies the financial statement, period, publication time and original document.")
            screenshot("live-filing")
            hold(5)
            browser.script("const a=Array.from(document.querySelectorAll('details.audit')).find(n=>n.querySelector('summary').textContent==='Published claims');a.open=true;const c=Array.from(a.querySelectorAll('details')).find(d=>d.querySelector('summary')?.textContent==='Reproduce calculation');if(!c) throw Error('Missing revenue calculation');c.open=true;c.scrollIntoView({block:'center'})")
            caption("The desk calculates year-on-year revenue growth from two cited amounts and shows the formula and units.")
            screenshot("live-calculation")
            hold(5)
            browser.script("const h=Array.from(document.querySelectorAll('h2')).find(e=>e.textContent==='Analyst perspectives');h.scrollIntoView({block:'start'})")
            caption("Three analysts select sourced arguments. A separate judge weighs their competing views.")
            screenshot("live-analysts")
            hold(5)
            click('nav [href="#portfolio"]')
            browser.wait("!state.busy && document.querySelector('table caption')?.textContent === 'Filing watchlist'")
            browser.wait("document.querySelector('table tbody td')?.textContent === 'Infosys'")
            click('table tbody button')
            browser.wait("!state.busy && state.run?.mode === 'live' && document.querySelector('.filing-outlook')")
            click('nav [href="#challenge"]')
            browser.wait("document.querySelector('form select')")
            browser.script("""const s = document.querySelector('form select'); s.value = 'hypothetical'; s.dispatchEvent(new Event('change'));
              const input = document.querySelector('textarea'); input.value = 'growth -5 percentage points'; input.dispatchEvent(new Event('input'));""")
            click('form button[type=submit]')
            browser.wait("!state.busy && state.run?.result?.filing_outlook?.scenario_applied === true", timeout=200)
            branch = browser.script("return state.run.result.filing_outlook")
            if branch["event_id"] != outlook["event_id"] or float(branch["projected_value"]) >= float(outlook["projected_value"]):
                raise AssertionError("The isolated growth scenario should lower the same filing estimate")
            print("Live filing outlook, tracked report, and growth scenario verified", flush=True)
            select_baseline()
        elif media:
            recorder = Recorder(browser, media / "fixture-demo.mp4")
        print("Fixture dossier and numeric forecast visible", flush=True)
        caption("The synthetic Infosys dossier records a judgmental probability and the strongest objection.")
        screenshot("fixture-research")
        hold(3)
        accessibility("Research")
        click(".links button")
        browser.wait("document.activeElement.matches('details.evidence[open] > summary')")
        browser.script("document.activeElement.parentElement.open = false")
        caption("Open the source passage to inspect the original observation, time and locator.")
        click(".evidence summary")
        scroll(".evidence")
        browser.wait("document.querySelector('.evidence').open && document.querySelector('blockquote').textContent")
        screenshot("fixture-evidence")
        hold(3)
        browser.script("scrollTo({top:0,behavior:'smooth'})")
        hold(1)
        caption("The fixture account shows virtual cash, holdings and the recorded paper order.")
        click('nav [href="#portfolio"]')
        browser.wait("document.body.innerText.includes('Order ledger') && document.querySelector('.account-summary dd')?.textContent.includes('₹')")
        browser.wait("document.title.includes('Paper portfolio') && document.querySelector('table caption')?.textContent === 'Holdings'")
        browser.script("document.querySelector('.skip').click()")
        browser.wait("location.hash === '#portfolio' && document.activeElement.id === 'workspace'")
        accessibility("Fixture portfolio")
        screenshot("fixture-portfolio")
        print("Isolated fixture account rendered", flush=True)
        hold(3)
        browser.script("const h=Array.from(document.querySelectorAll('h2')).find(e=>e.textContent==='Paper fills');h.scrollIntoView({block:'start'})")
        browser.wait("document.querySelector('main').innerText.includes('Net cash change') && document.querySelector('main').innerText.includes('Fee')")
        caption("The ledger records the fill price, whole shares, transaction fee, observation time and cash change.")
        screenshot("fixture-fill")
        hold(4)
        click('nav [href="#challenge"]')
        caption("Compare a hypothetical five-percentage-point drop against the frozen research snapshot.")
        browser.wait("document.querySelector('form select')")
        accessibility("Challenge")
        browser.script("const s=document.querySelector('form select'); s.value='hypothetical'; s.dispatchEvent(new Event('change'))")
        browser.script("const t=document.querySelector('textarea'); t.value='stock return -5 percentage points'; t.dispatchEvent(new Event('input'))")
        hold(3)
        browser.script("document.querySelector('button[type=submit]').focus()")
        click('button[type="submit"]')
        browser.wait("document.body.innerText.includes('Change report') && !document.querySelector('button[type=submit]').disabled")
        browser.wait("document.activeElement.id === 'change-report-heading'")
        accessibility("Completed comparison")
        scroll("#screen .section-title")
        caption("The saved baseline and hypothetical branch retain separate forecasts and paper decisions.")
        screenshot("fixture-comparison")
        hold(4)
        print("Hypothetical comparison recorded and baseline remains selectable", flush=True)
        click('nav [href="#research"]')
        browser.wait("document.querySelector('#screen .notice-text')?.textContent.includes('Scenario stock return -5 percentage points')")
        browser.script("scrollTo({top:0,behavior:'smooth'})")
        hold(2)
        click('nav [href="#challenge"]')
        browser.script("const s=document.querySelector('form select'); s.value='evidence'; s.dispatchEvent(new Event('change'))")
        caption("An unfamiliar anonymous claim must pass the evidence check before it can change the thesis.")
        browser.script("const t=document.querySelector('textarea'); t.value='An anonymous desk note claims pricing has changed.'; t.dispatchEvent(new Event('input'))")
        hold(2)
        click('button[type="submit"]')
        browser.wait("document.querySelector('.decision-note h3')?.textContent.toLowerCase() === 'unverified' && !state.busy")
        scroll("#screen .section-title")
        hold(3)
        print("Unfamiliar text remains unverified", flush=True)
        caption("Return to the saved fixture and compare an amended quarterly filing.")
        select_baseline()
        click('nav [href="#challenge"]')
        filing = "The amended synthetic filing reports consolidated quarterly revenue of INR 950 crore for the period ended 2026-09-30."
        browser.script("const t=document.querySelector('textarea'); t.value=arguments[0]; t.dispatchEvent(new Event('input'))", filing)
        hold(2)
        click('button[type="submit"]')
        browser.wait("document.querySelector('.decision-note h3')?.textContent.toLowerCase().includes('corroborated') && !state.busy")
        scroll("#screen .section-title")
        caption("The desk corroborates the fixture amendment. The corrected revenue changes the paper decision.")
        screenshot("fixture-amendment")
        hold(4)
        print("Corroborated filing amendment reached change report", flush=True)
        select_baseline()
        click('nav [href="#challenge"]')
        browser.script("const s=document.querySelector('form select');s.value='url';s.dispatchEvent(new Event('change'))")
        browser.script("const i=document.querySelector('input[type=url]');i.value='https://issuer.example/infosys/withdrawal-1';i.dispatchEvent(new Event('input'))")
        caption("A second, separate fixture comparison checks an issuer withdrawal against the original filing.")
        hold(3)
        click('button[type="submit"]')
        browser.wait("document.querySelector('.decision-note h3')?.textContent.toLowerCase().includes('issuer retraction') && !state.busy")
        scroll("#screen .section-title")
        caption("The withdrawal removes the revenue observation and its derived claim. The retained parent remains available.")
        screenshot("fixture-withdrawal")
        hold(5)
        print("Issuer withdrawal reached change report", flush=True)
        if pdf_review:
            select_baseline()
            click('nav [href="#challenge"]')
            browser.script("const s=document.querySelector('form select');s.value='pdf';s.dispatchEvent(new Event('change'))")
            element = browser.script("return document.querySelector('input[type=file]')")
            element_id = element["element-6066-11e4-a52e-4f735466cecf"]
            browser.call("/element/"+element_id+"/value", {"text":str(pdf_review.resolve())})
            caption("A test PDF has a line clipped by its narrow page. The desk compares visible text with the extracted layer.")
            hold(3)
            click('button[type="submit"]')
            browser.wait("state.run?.challenge?.kind === 'pdf' && !state.busy && state.run.reused_decision === true")
            if not browser.script("return state.run.challenge.passages.some(p=>p.visual_agreement==='text differs from rendering')"):
                raise AssertionError("PDF visual disagreement was not observed")
            scroll("#screen .section-title")
            caption("The PDF remains unverified. Its uncorroborated text changes neither the saved decision nor the paper account.")
            screenshot("fixture-pdf")
            hold(4)
            print("Clipped PDF reviewed without changing the saved decision", flush=True)
        if recorder:
            recorder.close()
            recorder = None
        fits = "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
        for width in (320, 390):
            browser.call("/goog/cdp/execute", {"cmd": "Emulation.setDeviceMetricsOverride",
                         "params": {"width": width, "height": 820, "deviceScaleFactor": 1, "mobile": True}})
            for page, title in (("challenge", "Challenge this thesis"),
                                ("portfolio", "Paper portfolio"), ("research", "Infosys")):
                click(f'nav [href="#{page}"]')
                browser.wait(f"document.querySelector('h1')?.textContent === {json.dumps(title)} && {fits}")
        print("Research, Portfolio and Challenge fit 320px and 390px viewports", flush=True)

        browser.script("const s=document.querySelector('[aria-label=\"Company to research\"]'); s.value='MARUTI'; s.dispatchEvent(new Event('change'))")
        click('[aria-label="Run synthetic demo for Maruti Suzuki India"]')
        browser.wait("state.run?.symbol === 'MARUTI' && !state.busy && document.querySelector('.prob')?.textContent === '55%'")
        click('nav [href="#portfolio"]')
        browser.wait("document.querySelector('table tbody td')?.textContent === 'MARUTI'")
        click('nav [href="#challenge"]')
        browser.wait("document.querySelector('form select')")
        browser.script("const s=document.querySelector('form select');s.value='remove';s.dispatchEvent(new Event('change'))")
        browser.wait("Array.from(document.querySelectorAll('form select option')).some(o=>o.textContent.includes('2025-09-30')) && "
                     "Array.from(document.querySelectorAll('form select option')).some(o=>o.textContent.includes('2026-09-30'))")
        browser.script("""const input = document.querySelectorAll('form select')[1];
            input.value = 'fixture-maruti-revenue-2026-09-30';
            document.querySelector('form button').click();
            document.querySelector('nav [href="#portfolio"]').click();""")
        browser.wait("!state.busy && state.run?.challenge?.decision === 'removed_from_comparison' && "
                     "document.querySelector('#screen').innerText.includes('Proposed portfolio consequence')")
        print("Maruti demo, dated source removal, and switching to Portfolio during comparison passed", flush=True)

        browser.call("/goog/cdp/execute", {"cmd": "Emulation.setEmulatedMedia", "params": {
            "features": [{"name": "prefers-reduced-motion", "value": "reduce"}]}})
        click('nav [href="#research"]')
        browser.wait("state.page === 'research' && document.querySelector('.evidence summary')")
        click(".evidence summary")
        browser.wait("document.querySelector('.evidence[open] .detail')")
        assert browser.script("return document.querySelector('#screen').getAnimations().length === 0 && "
                              "getComputedStyle(document.querySelector('.evidence[open] .detail')).animationName === 'none'")
        print("Reduced motion disables view and disclosure animations", flush=True)
    finally:
        if recorder:
            recorder.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", default="http://127.0.0.1:18931")
    parser.add_argument("--url", default="http://127.0.0.1:8787")
    parser.add_argument("--media", type=Path)
    parser.add_argument("--live", action="store_true", help="Exercise a real source/model run with configured credentials.")
    parser.add_argument("--pdf-review", type=Path, help="Exercise the clipped-page fixture with rendered OCR installed.")
    parser.add_argument("--axe", type=Path, help="Run WCAG A/AA checks using a local axe-core browser bundle.")
    args = parser.parse_args()
    chrome = Browser(args.driver)
    try:
        verify(chrome, args.url, args.media, args.live, args.pdf_review, args.axe)
    finally:
        chrome.close()

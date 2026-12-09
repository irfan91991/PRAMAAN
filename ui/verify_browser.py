"""Exercise the served desk in Chromium and optionally record the fixture demonstration."""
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


def verify(browser, url, media, live=False):
    browser.call("/url", {"url": url})
    browser.wait("document.querySelector('.evidence') && document.querySelector('.prob')?.textContent.includes('%')")
    baseline = browser.script('return sessionStorage.getItem("pramaan.run")')
    recorder = None
    if media:
        media.mkdir(parents=True, exist_ok=True)
        recorder = Recorder(browser, media / "fixture-demo.mp4")

    def caption(text):
        if recorder:
            recorder.caption(text)

    def hold(seconds=2):
        if media:
            time.sleep(seconds)

    def screenshot(name):
        if media:
            (media / (name + ".png")).write_bytes(browser.capture())

    def click(selector):
        browser.script("document.querySelector(arguments[0]).click()", selector)

    def scroll(selector):
        browser.script("document.querySelector(arguments[0]).scrollIntoView({behavior:'smooth',block:'start'})", selector)
        time.sleep(.6)

    try:
        print("Fixture dossier and numeric forecast visible", flush=True)
        caption("The synthetic Infosys dossier records a judgmental probability and the strongest objection.")
        screenshot("fixture-research")
        hold(3)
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
        browser.wait("document.body.innerText.includes('Order ledger') && document.querySelector('.prob')?.textContent.includes('₹')")
        screenshot("fixture-portfolio")
        print("Isolated fixture account rendered", flush=True)
        hold(3)
        click('nav [href="#challenge"]')
        caption("Compare a hypothetical five-percentage-point drop against the frozen research snapshot.")
        browser.wait("document.querySelector('form select')")
        browser.script("const s=document.querySelector('form select'); s.value='hypothetical'; s.dispatchEvent(new Event('change'))")
        browser.script("const t=document.querySelector('textarea'); t.value='stock return -5 percentage points'; t.dispatchEvent(new Event('input'))")
        hold(3)
        click('button[type="submit"]')
        browser.wait("document.body.innerText.includes('Change report') && !document.querySelector('button[type=submit]').disabled")
        scroll("#screen .section-title")
        caption("The saved baseline and hypothetical branch retain separate forecasts and paper decisions.")
        screenshot("fixture-comparison")
        hold(4)
        print("Hypothetical comparison recorded and baseline remains selectable", flush=True)
        click('nav [href="#research"]')
        browser.wait("document.querySelector('.notice-text')?.textContent.includes('Hypothetical premise')")
        browser.script("scrollTo({top:0,behavior:'smooth'})")
        hold(2)
        click('nav [href="#challenge"]')
        browser.script("const s=document.querySelector('form select'); s.value='evidence'; s.dispatchEvent(new Event('change'))")
        caption("An unfamiliar anonymous claim must pass the evidence check before it can change the thesis.")
        browser.script("const t=document.querySelector('textarea'); t.value='An anonymous desk note claims pricing has changed.'; t.dispatchEvent(new Event('input'))")
        hold(2)
        click('button[type="submit"]')
        browser.wait("document.querySelector('#screen')?.innerText.includes('unverified') && !document.querySelector('button[type=submit]').disabled")
        scroll("#screen .section-title")
        hold(3)
        print("Unfamiliar text remains unverified", flush=True)
        caption("Return to the saved fixture and compare an amended quarterly filing.")
        click('nav [href="#research"]')
        browser.script("const s=document.querySelector('.actions select'); s.value=arguments[0]; s.dispatchEvent(new Event('change'))", baseline)
        browser.wait("document.querySelector('.meta .tag')?.textContent === 'fixture' && !document.querySelector('.actions button').disabled")
        click('nav [href="#challenge"]')
        filing = "The amended synthetic filing reports consolidated quarterly revenue of INR 950 crore for the period ended 2026-09-30."
        browser.script("const t=document.querySelector('textarea'); t.value=arguments[0]; t.dispatchEvent(new Event('input'))", filing)
        hold(2)
        click('button[type="submit"]')
        browser.wait("document.querySelector('#screen')?.innerText.includes('corroborated') && !document.querySelector('button[type=submit]').disabled")
        scroll("#screen .section-title")
        caption("The desk corroborates the fixture amendment. The corrected revenue changes the paper decision.")
        screenshot("fixture-amendment")
        hold(4)
        print("Corroborated filing amendment reached change report", flush=True)
        if recorder:
            recorder.close()
            recorder = None
        browser.call("/goog/cdp/execute", {"cmd": "Emulation.setDeviceMetricsOverride",
                     "params": {"width": 390, "height": 820, "deviceScaleFactor": 1, "mobile": True}})
        browser.wait("document.documentElement.scrollWidth <= window.innerWidth")
        click('nav [href="#research"]')
        browser.wait("document.querySelector('h1')?.textContent === 'Infosys' && document.documentElement.scrollWidth <= window.innerWidth")
        print("Research and challenge layouts fit a 390px viewport", flush=True)
        if live:
            browser.call("/goog/cdp/execute", {"cmd":"Emulation.clearDeviceMetricsOverride","params":{}})
            click(".actions button.primary")
            browser.wait("document.querySelector('.meta .tag')?.textContent === 'live' && !document.querySelector('.actions button').disabled", timeout=200)
            report = browser.script("return document.querySelector('#screen').innerText")
            if "Source coverage" not in report and "Evidence notebook" not in report:
                raise AssertionError("Live run lacks source status")
            screenshot("live-research")
            print("Live research refresh rendered; evidence and limitations remain visible", flush=True)
    finally:
        if recorder:
            recorder.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", default="http://127.0.0.1:18931")
    parser.add_argument("--url", default="http://127.0.0.1:8787")
    parser.add_argument("--media", type=Path)
    parser.add_argument("--live", action="store_true", help="Exercise a real source/model run with configured credentials.")
    args = parser.parse_args()
    chrome = Browser(args.driver)
    try:
        verify(chrome, args.url, args.media, args.live)
    finally:
        chrome.close()

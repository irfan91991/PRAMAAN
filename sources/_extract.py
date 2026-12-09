"""Isolated reader for a GOV.UK Content API response."""
from html.parser import HTMLParser
import json
import re
import resource
import sys


class Passages(HTMLParser):
    def __init__(self, company_names=("Infosys",)):
        super().__init__()
        self.issuer = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(name) for name in company_names) + r")(?!\w)", re.I)
        self.tag = None
        self.words = []
        self.rows = []
        self.skip = []
        self.ordinal = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if self.skip or tag in {"blockquote", "script", "style", "noscript", "template"} or any(
            key in attrs for key in ("hidden", "style", "aria-hidden")
        ):
            if tag not in {"br", "img", "input", "hr", "meta", "link", "wbr"}:
                self.skip.append(tag)
            return
        if tag in {"p", "li"}:
            self.ordinal += 1
            self.tag = tag
            self.words = []

    def handle_data(self, data):
        if self.tag and not self.skip:
            self.words.append(data)

    def handle_endtag(self, tag):
        if self.skip:
            if self.skip[-1] == tag:
                self.skip.pop()
            return
        if tag == self.tag:
            text = " ".join("".join(self.words).split())
            if len(text) <= 1200 and self.issuer.search(text):
                self.rows.append([self.ordinal, text])
            self.tag = None


if __name__ == "__main__":
    # Darwin does not support the Linux address-space cap.
    if sys.platform != "darwin":
        resource.setrlimit(resource.RLIMIT_AS, (96 << 20, 96 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (2, 2))
    def deny_capabilities(event, args):
        if event == "open" or event.startswith(("socket.", "subprocess.", "os.exec", "os.spawn", "os.system")):
            raise PermissionError("Source readers have no file, process or network tools")

    sys.addaudithook(deny_capabilities)
    limit = 1024 * 1024
    raw = sys.stdin.buffer.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Content API response exceeds the reader limit")
    if sys.argv[1:2] == ["--issuer-statement"]:
        parser = Passages(sys.argv[2:])
        parser.feed(raw.decode("utf-8"))
        parser.close()
        print(json.dumps(parser.rows[:12]))
        sys.exit(0)
    payload = json.loads(raw)
    parser = Passages(sys.argv[1:] or ("Infosys",))
    withdrawal = None
    notice = payload.get("withdrawn_notice")
    if notice is not None and notice != {}:
        withdrawal = notice["withdrawn_at"]
        if not isinstance(withdrawal, str) or not withdrawal:
            raise ValueError("Invalid publisher withdrawal timestamp")
    else:
        parser.feed(payload["details"]["body"])
        parser.close()
    print(json.dumps({"title": payload["title"], "path": payload["base_path"],
                      "published": payload["first_published_at"], "updated": payload["public_updated_at"],
                      "type": payload["document_type"], "passages": parser.rows[:2],
                      "withdrawn_at": withdrawal,
                      "eligible_passage_count": len(parser.rows)}))

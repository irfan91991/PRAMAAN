"""Install the pinned English Tesseract model into the local PDF reader."""
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen


def main():
    path = Path(".state/pdf-deps/tessdata/eng.traineddata")
    digest = "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2"
    if path.is_file() and sha256(path.read_bytes()).hexdigest() == digest:
        path.chmod(0o644)
        return
    url = "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/eng.traineddata"
    with urlopen(url, timeout=30) as response:
        model = response.read(5_000_001)
    if sha256(model).hexdigest() != digest:
        raise ValueError("OCR model checksum mismatch")
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(model)
    installed = Path(tmp.name)
    installed.chmod(0o644)
    installed.replace(path)


if __name__ == "__main__":
    main()

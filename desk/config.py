import os
from pathlib import Path


def load():
    file = Path(".env")
    if file.is_file():
        for line in file.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                key, sep, value = line.partition("=")
                if not sep or not key.isidentifier():
                    raise ValueError("Expected KEY=value in .env")
                os.environ.setdefault(key,value.strip())

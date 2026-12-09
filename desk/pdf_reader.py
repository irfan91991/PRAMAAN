"""Linux-only isolated reader. All imports precede the syscall allowlist."""
import ctypes
import errno
import io
import json
import math
from pathlib import Path
import resource
import sys

DEPS = Path(__file__).resolve().parents[1] / ".state/pdf-deps"
sys.path.insert(0, str(DEPS))
import pypdfium2
import tesserocr
from pypdf import PdfReader
import pypdf.filters
import pypdf.xmp
import encodings.utf_16_be
import encodings.charmap


def restrict():
    resource.setrlimit(resource.RLIMIT_AS,(256 << 20,256 << 20))
    resource.setrlimit(resource.RLIMIT_CPU,(3,3))
    lib = ctypes.CDLL("libseccomp.so.2")
    lib.seccomp_init.argtypes = [ctypes.c_uint32]
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_rule_add.argtypes = [ctypes.c_void_p,ctypes.c_uint32,ctypes.c_int,ctypes.c_uint]
    lib.seccomp_load.argtypes = [ctypes.c_void_p]
    ctx = lib.seccomp_init(0x00050000 | errno.EPERM)
    if not ctx:
        raise RuntimeError("sandbox unavailable")
    for name in ("read","write","close","fstat","brk","mmap","mremap","munmap","mprotect","futex","clock_gettime",
                 "getrandom","getpid","gettid","rt_sigaction","rt_sigreturn","rt_sigprocmask","exit","exit_group"):
        number = lib.seccomp_syscall_resolve_name(name.encode())
        if number >= 0 and lib.seccomp_rule_add(ctx,0x7fff0000,number,0):
            raise RuntimeError("sandbox setup failed")
    if lib.seccomp_load(ctx):
        raise RuntimeError("sandbox activation failed")


def check_page(page, text, ocr):
    width, height = page.get_size()
    scale = 2.5
    if not all(math.isfinite(n) and 0 < n <= 4000 for n in (width, height)):
        return "unsupported geometry"
    if math.ceil(width * scale) * math.ceil(height * scale) > 4_000_000:
        return "raster limit"
    bitmap = page.render(scale=scale, grayscale=True, draw_annots=True)
    try:
        ocr.SetImageBytes(bytes(bitmap.buffer), bitmap.width, bitmap.height, 1, bitmap.stride)
        ocr.SetSourceResolution(180)
        visible = ocr.GetUTF8Text()
        # Ignore layout whitespace only. Amounts, punctuation and case must all agree.
        return "matched" if visible.split() == text.split() else "text differs from rendering"
    finally:
        bitmap.close()
        ocr.Clear()


def inspect(raw, ocr):
    reader = PdfReader(io.BytesIO(raw),strict=True)
    if reader.is_encrypted:
        return {"reviewed_pages":0, "passages":[], "completeness":"Encrypted PDF. No pages reviewed."}
    if len(reader.pages) > 40:
        return {"page_count":len(reader.pages), "reviewed_pages":0, "passages":[],
                "completeness":"PDF exceeds the 40-page intake limit. No pages reviewed."}
    doc = pypdfium2.PdfDocument(raw)
    if len(reader.pages) != len(doc):
        raise ValueError("inconsistent page count")
    reviewed = min(3, len(doc))
    passages = []
    for index in range(reviewed):
        text = reader.pages[index].extract_text().strip()
        if not text:
            agreement = "no text layer"
        elif len(text) > 750:
            agreement = "excerpt limit"
        else:
            page = doc[index]
            try:
                agreement = check_page(page, text, ocr)
            finally:
                page.close()
        passages.append({"page":index+1,"excerpt":text[:750],"truncated":len(text)>750,
                         "visual_agreement":agreement})
    matched = sum(p["visual_agreement"] == "matched" for p in passages)
    return {"page_count":len(doc),"reviewed_pages":reviewed,"passages":passages,"reader_version":"pdf-ocr-en-v1",
            "completeness":f"Checked {reviewed} of {len(doc)} pages. Text and English OCR agreed on {matched}."}


if __name__ == "__main__":
    # Load the fixed OCR model before dropping filesystem access. Parse the submitted
    # bytes only after the allowlist and resource limits are active.
    ocr = tesserocr.PyTessBaseAPI(path=str(DEPS / "tessdata"), lang="eng", psm=tesserocr.PSM.SINGLE_BLOCK)
    restrict()
    raw = sys.stdin.buffer.read(1048577)
    print(json.dumps(inspect(raw, ocr)))

"""Linux-only isolated reader. All imports precede the syscall allowlist."""
import ctypes
import errno
import io
import json
from pathlib import Path
import resource
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".state/pdf-deps"))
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


if __name__ == "__main__":
    raw = sys.stdin.buffer.read(1048577)
    restrict()
    reader = PdfReader(io.BytesIO(raw),strict=True)
    if reader.is_encrypted or len(reader.pages)>40:
        raise ValueError("unsupported document")
    passages = []
    for n,page in enumerate(reader.pages):
        text = page.extract_text().strip()
        if text:
            passages.append({"page":n+1,"excerpt":text[:750],"truncated":len(text)>750})
    print(json.dumps({"page_count":len(reader.pages),"passages":passages,
                      "completeness":"text extraction only; visual agreement unverified"}))

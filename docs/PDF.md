# PDF challenges

A PDF contributes a search hint when the page's text layer agrees with an independent reading of its rendered pixels. The connector retrieves an authoritative record and compares its full text with the submitted page or an individual line. Only the connector's record can enter research. The challenge preserves the document digest, page number, excerpt and visual-agreement result. The normal replay rules still apply.

## Deployment

Use Linux with Python 3.11 or newer, pip, Make and libseccomp.so.2. Install the system libseccomp package with the deployment image. From the repository root run:

```sh
make pdf-reader
python3 -m unittest -v tests.test_pdf tests.test_desk.DeskCase.test_pdf_passage_corroboration_through_reader
```

Installation downloads the pinned pypdf, PDFium and Tesseract Python wheels into `.state/pdf-deps`. It verifies the SHA-256 digest of the English recognition model before installation. Keep this directory available to each PDF worker. Public PyPI and GitHub connectivity are needed during installation. The reader runs locally during requests. [PDFium interface](https://pypdfium2.readthedocs.io/en/stable/python_api.html) · [Tesseract interface](https://github.com/sirfz/tesserocr) · [English recognition model](https://github.com/tesseract-ocr/tessdata_fast/tree/4.1.0)

## Reading limits

The upload limit is 1 MiB. For a document of at most 40 pages the reader considers the first three pages in order. It compares each complete text layer of up to 750 characters with English OCR on a grayscale rendering at 180 dpi, up to four million pixels per page. The comparison collapses whitespace and preserves letters, punctuation and numbers. A printed line that clips an amount can therefore fail even when the original amount is extractable.

Encrypted files, image-only pages, long pages, oversized rasters and disagreements supply no new passage from the affected content. OCR can reject valid fine print, tables or multilingual writing. A judge can enter the visible passage as text or submit a supported official URL for independent retrieval. Whole-document visual verification, signatures and document authenticity are outside this reader's coverage.

The local default admits two simultaneous readers with a five-second wall deadline. The free Render configuration admits one and allows 40 wall-clock seconds for its 0.1 CPU allocation. Both enforce a three-second CPU limit and a 256 MiB address-space limit. The worker loads its fixed model before installing a syscall allowlist. PDF parsing, rasterization and OCR then run with filesystem opens, networking and child process creation disabled.

from pathlib import Path

import pymupdf
import requests

DEFAULT_URL = "https://claretcollege.edu.in/pdf/NEP1_2Sem_BSc.pdf"
# DEFAULT_URL = "https://claretcollege.edu.in/pdf/NEP3_4Sem_BBA.pdf"
# DEFAULT_URL = "https://claretcollege.edu.in/pdf/NEP1_2Sem_Generic_English.pdf"


def read(source=None):
    """Read a PDF from a local path or a remote URL and return combined text."""
    if source is None:
        source = DEFAULT_URL

    if isinstance(source, (str, Path)) and str(source).startswith(("http://", "https://")):
        return _read_from_url(str(source))

    path = Path(source).expanduser()
    if not path.exists():
        raise FileNotFoundError(f"PDF not found: {path}")

    return _read_from_path(path)


def _read_from_url(url):
    response = requests.get(url, timeout=120)
    response.raise_for_status()
    doc = pymupdf.open(stream=response.content, filetype="pdf")
    return _extract_text(doc)


def _read_from_path(path):
    doc = pymupdf.open(path)
    return _extract_text(doc)


def _extract_text(doc):
    texts = []
    try:
        for page in doc:
            text = page.get_text()
            if text:
                texts.append(text)
    finally:
        doc.close()

    return "\n\n".join(texts)


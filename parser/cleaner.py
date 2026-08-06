import re


def clean_text(text):
    """Clean extracted PDF text without performing any parsing."""
    text = text or ""

    text = re.sub(r"Page\s+\d+\s+(?:of\s+)?\d+", "", text, flags=re.IGNORECASE)
    text = text.replace("–", "-").replace("—", "-")

    lines = [line.strip() for line in text.splitlines()]
    text = "\n".join(line for line in lines if line)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    text = re.sub(r"[ \t]+", " ", text)

    return text.strip()


def clean_pdf(text):
    """Backward-compatible wrapper for the old cleaner entry point."""
    return clean_text(text)

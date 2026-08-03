from .pdf_reader import read
import re
def clean_pdf():
    text = read()
    text = re.sub(r'\n\s*\n+', '\n\n', text)
    text = re.sub(r"\n{2,}", "\n\n", text)
    text = re.sub(r"\n{2,}", "\n\n", text)
    text = text.strip()
    return text
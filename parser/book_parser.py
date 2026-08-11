import re
from .utils import parse_numbered_items

def parse_books(text):
    """Parse textbooks, reference books, and related book lists for one course block."""
    return {
        "textbooks": extract_textbooks(text),
        "reference_books": extract_reference_books(text),
    }


def extract_textbooks(text):
    textbook_match = re.search(
        r"""
        ^\s*(?:Text\s*Books?|Textbooks?)\s*:\s*
        (.*?)
        (?=
            ^\s*(?:Reference\s*Books?|References?|Suggested\s*Readings?)\s*:\s*
            |
            ^\s*Web\s*Resources?\s*:\s*
            |
            ^\s*(?:Module|Unit|Chapter|Paper)\s*(?:No\.?\s*)?[-:]?\s*[IVX\d]+\s*
            |
            $
        )
        """,
        text,
        re.DOTALL | re.MULTILINE | re.VERBOSE | re.IGNORECASE,
    )

    if textbook_match:
        return parse_numbered_items(textbook_match.group(1))
    return []


def extract_reference_books(text):
    reference_match = re.search(
        r"""
        ^\s*(?:Reference\s*Books?|References?|Suggested\s*Readings?)\s*:\s*
        (.*?)
        (?=
            ^\s*Web\s*Resources?\s*:\s*
            |
            ^\s*(?:Module|Unit|Chapter|Paper)\b
            |
            $
        )
        """,
        text,
        re.DOTALL | re.MULTILINE | re.VERBOSE | re.IGNORECASE,
    )

    if reference_match:
        return parse_numbered_items(reference_match.group(1))

    return []

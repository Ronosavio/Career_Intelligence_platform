import re

from .utils import parse_numbered_items


def extract_textbooks(text):
    textbook_match = re.search(
        r"""
        Text\s*Books?\s*:
        (.*?)
        (?=
            Reference\s*Books?\s*:
            |
            Web\s*Resources?\s*:
            |
            $
        )
        """,
        text,
        re.DOTALL | re.VERBOSE | re.IGNORECASE,
    )

    if textbook_match:
        return parse_numbered_items(textbook_match.group(1))

    return []


def extract_reference_books(text):
    reference_match = re.search(
        r"""
        Reference\s*Books?\s*:
        (.*?)
        (?=
            Web\s*Resources?\s*:
            |
            $
        )
        """,
        text,
        re.DOTALL | re.VERBOSE | re.IGNORECASE,
    )

    if reference_match:
        return parse_numbered_items(reference_match.group(1))

    return []


def extract_web_resources(text):
    web_match = re.search(
        r"""
        Web\s*Resources?\s*:
        (.*?)
        $
        """,
        text,
        re.DOTALL | re.VERBOSE | re.IGNORECASE,
    )

    if not web_match:
        return []

    web_text = re.sub(r"\s*\n\s*", " ", web_match.group(1))
    resources = re.findall(
        r"""
        \d+\.
        \s*
        (.*?)(?=
            \s+\d+\.
            |
            $
        )
        """,
        web_text,
        re.DOTALL | re.VERBOSE,
    )

    web_resources = []

    for resource in resources:
        resource = resource.strip()
        url_match = re.search(r"https?://[^\s\"”]+", resource)
        url = url_match.group(0) if url_match else None
        title = resource

        if url:
            title = title.replace(url, "")

        title = title.strip(' “”"')

        web_resources.append({"url": url, "title": title if title else None})

    return web_resources


def parse_web_resources(text):
    """Parse web resources for a single course block."""
    return extract_web_resources(text)

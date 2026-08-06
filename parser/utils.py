import re


def normalize_text(text):
    text = text or ""

    text = re.sub(
        r"Page\s+\d+\s+(?:of\s+)?\d+",
        "",
        text,
        flags=re.IGNORECASE,
    )

    text = text.replace("–", "-")
    text = text.replace("—", "-")

    text = "\n".join(line.strip() for line in text.splitlines())
    text = re.sub(r"\n\s*\n+", "\n\n", text)

    return text.strip()


def split_non_empty_lines(text):
    return [line.strip() for line in text.splitlines() if line.strip()]


def normalize_body(body):
    body = body.strip()
    body = re.sub(r"\s*\n\s*", " ", body)
    return re.sub(r"\s+", " ", body).strip()


def parse_numbered_items(section_text):
    """
    Parse numbered entries like:
    1.
    Book name...
    2008.

    or

    1. Book name...
    """

    if not section_text:
        return []

    items = []
    current = []

    for line in section_text.splitlines():
        line = line.strip()

        if not line:
            continue

        if re.fullmatch(r"\d+\.", line):
            if current:
                items.append(" ".join(current))
                current = []
            continue

        match = re.match(r"^(\d+)\.\s*(.*)", line)
        if match:
            if current:
                items.append(" ".join(current))
            current = [match.group(2)] if match.group(2) else []
            continue

        current.append(line)

    if current:
        items.append(" ".join(current))

    return items

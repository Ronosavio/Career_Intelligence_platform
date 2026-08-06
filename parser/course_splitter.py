import re


COURSE_HEADER_PATTERN = re.compile(
    r"(?im)^\s*(CS-[A-Za-z0-9]+(?:T|P))\s*-\s*(.+)$"
)
FALLBACK_COURSE_PATTERN = re.compile(
    r"(?im)^(?:Course\s*Code(?:\s*[:\-]?\s*.*)?|Course\s*Title(?:\s*[:\-]?\s*.*)?|Course\s*Name(?:\s*[:\-]?\s*.*)?|Course\s*Level(?:\s*[:\-]?\s*.*)?)$",
    re.MULTILINE,
)


def split_courses(text):
    """Split a cleaned syllabus document into course blocks."""
    if not text:
        return []

    matches = list(COURSE_HEADER_PATTERN.finditer(text))
    if matches:
        return _build_blocks(text, matches)

    fallback_matches = list(FALLBACK_COURSE_PATTERN.finditer(text))
    if fallback_matches:
        if len(fallback_matches) == 1:
            return [text.strip()]
        return _build_blocks(text, fallback_matches)

    return []


def _build_blocks(text, matches):
    blocks = []
    for index, match in enumerate(matches):
        start = match.start()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        block = text[start:end].strip()
        if block:
            blocks.append(block)
    return blocks

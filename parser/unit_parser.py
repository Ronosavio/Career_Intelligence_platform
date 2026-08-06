import re

from .utils import normalize_body


UNIT_PATTERN = r"""
    UNIT
    \s*[-]?\s*
    ([IVX]+)
    \s*
    \[
    \s*(\d+)\s*Hours?
    \s*\]
    (.*?)(?=
        UNIT\s*[-]?\s*[IVX]+
        |
        Text\s*Books?\s*:
        |
        Reference\s*Books?\s*:
        |
        Web\s*Resources?\s*:
        |
        $
    )
"""

HEADING_PATTERN = re.compile(
    r"""
    (?:
        ^|
        (?<=[.!?])\s+
    )
    (
        [A-Z][A-Za-z0-9/&()\- ]{1,80}?
    )
    \s*:
    """,
    re.VERBOSE,
)


def extract_units(text):
    unit_matches = re.findall(
        UNIT_PATTERN,
        text,
        re.DOTALL | re.VERBOSE | re.IGNORECASE,
    )

    units = []

    for number, hours, body in unit_matches:
        body_clean = normalize_body(body)
        sections = parse_sections(body_clean)

        units.append(
            {
                "unit_number": number.upper(),
                "hours": int(hours),
                "sections": sections,
            }
        )

    return units


def parse_units(text):
    """Parse units for a single course block."""
    return extract_units(text)


def parse_sections(body_clean):
    heading_matches = list(HEADING_PATTERN.finditer(body_clean))

    if heading_matches:
        sections = []

        for i, heading_match in enumerate(heading_matches):
            section_name = heading_match.group(1).strip()
            content_start = heading_match.end()

            if i + 1 < len(heading_matches):
                content_end = heading_matches[i + 1].start()
            else:
                content_end = len(body_clean)

            section_content = body_clean[content_start:content_end].strip()
            section_content = section_content.strip(" .;")
            topics = re.split(r"\s*[,;]\s*", section_content)
            cleaned_topics = []

            for topic in topics:
                topic = topic.strip().strip(" .;")
                if topic:
                    cleaned_topics.append(topic)

            sections.append({"name": section_name, "topics": cleaned_topics})

        return sections

    return [{"name": None, "topics": [body_clean]}]

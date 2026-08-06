from .pdf_reader import read
import re


def clean_pdf():
    text = read()

    # ============================================================
    # 1. CLEAN THE EXTRACTED TEXT
    # ============================================================

    # Remove page numbers such as:
    # Page 7 of 16
    text = re.sub(
        r"Page\s+\d+\s+(?:of\s+)?\d+",
        "",
        text,
        flags=re.IGNORECASE
    )

    # Normalize different dash characters
    text = text.replace("–", "-")
    text = text.replace("—", "-")

    # Remove unnecessary spaces before/after lines
    text = "\n".join(
        line.strip()
        for line in text.splitlines()
    )

    # Reduce multiple blank lines
    text = re.sub(r"\n\s*\n+", "\n\n", text)

    text = text.strip()

    # ============================================================
    # 2. COURSE NAME
    # ============================================================

    course_name = None

    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ]

    for i, line in enumerate(lines):

        if re.search(
            r"Total\s+Teaching\s+Hours",
            line,
            re.IGNORECASE
        ):

            if i > 0:
                course_name = lines[i - 1]

            break

    # ============================================================
    # 3. TOTAL TEACHING HOURS
    # ============================================================

    teaching_hours = None

    match = re.search(
        r"Total\s+Teaching\s+Hours\s*:\s*(\d+)",
        text,
        re.IGNORECASE
    )

    if match:
        teaching_hours = int(match.group(1))

    # ============================================================
    # 4. HOURS PER WEEK
    # ============================================================

    hours_per_week = None

    match = re.search(
        r"No\.?\s*of\s*Hours\s*/\s*Week\s*:\s*(\d+)",
        text,
        re.IGNORECASE
    )

    if match:
        hours_per_week = int(match.group(1))

    # ============================================================
    # 5. EXTRACT UNITS
    # ============================================================

    unit_pattern = r"""
        UNIT
        \s*[-]?\s*
        ([IVX]+)
        \s*
        \[
        \s*(\d+)\s*Hours?
        \s*\]
        (.*?)
        (?=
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

    unit_matches = re.findall(
        unit_pattern,
        text,
        re.DOTALL | re.VERBOSE | re.IGNORECASE
    )

    units = []

    # ============================================================
    # 6. PARSE SECTIONS INSIDE EACH UNIT
    # ============================================================

    for number, hours, body in unit_matches:

        body = body.strip()

        # Join PDF line wraps so something like:
        #
        # Base
        # Conversion
        #
        # becomes:
        #
        # Base Conversion

        body_clean = re.sub(r"\s*\n\s*", " ", body)
        body_clean = re.sub(r"\s+", " ", body_clean).strip()

        sections = []

        # --------------------------------------------------------
        # Find section headings
        # --------------------------------------------------------
        #
        # Examples:
        #
        # Introduction:
        # Fundamental Algorithms:
        # C Programming:
        # Input and Output:
        # Control Flow:
        # Factoring Methods:
        # Array Techniques:
        # Sorting:
        # Searching:
        #
        # A heading:
        # - starts with a capital letter
        # - consists mainly of words/spaces/&/-/
        # - ends with :
        #
        # IMPORTANT:
        # This intentionally avoids lowercase inline labels such as
        # "loops:" in many cases.
        # --------------------------------------------------------

        heading_pattern = re.compile(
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
            re.VERBOSE
        )

        heading_matches = list(
            heading_pattern.finditer(body_clean)
        )

        # --------------------------------------------------------
        # If section headings were found
        # --------------------------------------------------------

        if heading_matches:

            for i, heading_match in enumerate(heading_matches):

                section_name = heading_match.group(1).strip()

                content_start = heading_match.end()

                # End at the next heading
                if i + 1 < len(heading_matches):
                    content_end = heading_matches[i + 1].start()
                else:
                    content_end = len(body_clean)

                section_content = body_clean[
                    content_start:content_end
                ].strip()

                # Remove trailing punctuation
                section_content = section_content.strip(" .;")

                # ------------------------------------------------
                # Split topics
                # ------------------------------------------------

                topics = re.split(
                    r"\s*[,;]\s*",
                    section_content
                )

                cleaned_topics = []

                for topic in topics:

                    topic = topic.strip()

                    # Remove unnecessary punctuation
                    topic = topic.strip(" .;")

                    if topic:
                        cleaned_topics.append(topic)

                sections.append({
                    "name": section_name,
                    "topics": cleaned_topics
                })

        # --------------------------------------------------------
        # Fallback
        # --------------------------------------------------------
        #
        # If we couldn't detect headings, DON'T throw away the
        # information.
        #
        # Store the unit body so validation can decide whether
        # Phi-3 should handle it.
        # --------------------------------------------------------

        else:

            sections.append({
                "name": None,
                "topics": [body_clean]
            })

        units.append({
            "unit_number": number.upper(),
            "hours": int(hours),
            "sections": sections
        })

    # ============================================================
    # 7. HELPER FUNCTION FOR NUMBERED BOOK LISTS
    # ============================================================

    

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

            # Start of a new numbered entry
            if re.fullmatch(r"\d+\.", line):
                if current:
                    items.append(" ".join(current))
                    current = []
                continue

            # Number and text on same line (e.g. "1. Book...")
            m = re.match(r"^(\d+)\.\s*(.*)", line)
            if m:
                if current:
                    items.append(" ".join(current))
                current = [m.group(2)] if m.group(2) else []
                continue

            # Continuation line
            current.append(line)

        if current:
            items.append(" ".join(current))

        return items

    # ============================================================
    # 8. TEXTBOOKS
    # ============================================================

    textbooks = []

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
        re.DOTALL | re.VERBOSE | re.IGNORECASE
    )

    if textbook_match:

        textbooks = parse_numbered_items(
            textbook_match.group(1)
        )
        print("=" * 80)
        print("TEXTBOOK SECTION")
        print(repr(textbook_match.group(1)))
        print("=" * 80)
        

    # ============================================================
    # 9. REFERENCE BOOKS
    # ============================================================

    reference_books = []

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
        re.DOTALL | re.VERBOSE | re.IGNORECASE
    )
    

    if reference_match:

        reference_books = parse_numbered_items(
            reference_match.group(1)
        )

    # ============================================================
    # 10. WEB RESOURCES
    # ============================================================

    web_resources = []

    web_match = re.search(
        r"""
        Web\s*Resources?\s*:
        (.*?)
        $
        """,
        text,
        re.DOTALL | re.VERBOSE | re.IGNORECASE
    )

    if web_match:

        web_text = web_match.group(1)

        # Join PDF line breaks
        web_text = re.sub(
            r"\s*\n\s*",
            " ",
            web_text
        )

        # Extract numbered resources
        resources = re.findall(
            r"""
            \d+\.
            \s*
            (.*?)
            (?=
                \s+\d+\.
                |
                $
            )
            """,
            web_text,
            re.DOTALL | re.VERBOSE
        )

        for resource in resources:

            resource = resource.strip()

            # Extract URL
            url_match = re.search(
                r"https?://[^\s\"”]+",
                resource
            )

            url = (
                url_match.group(0)
                if url_match
                else None
            )

            # Everything remaining can be treated as title/text
            title = resource

            if url:
                title = title.replace(url, "")

            title = title.strip(
                ' “”"'
            )

            web_resources.append({
                "url": url,
                "title": title if title else None
            })

    # ============================================================
    # 11. FINAL STRUCTURED DATA
    # ============================================================

    data = {
        "course_name": course_name,
        "teaching_hours": teaching_hours,
        "hours_per_week": hours_per_week,
        "units": units,
        "textbooks": textbooks,
        "reference_books": reference_books,
        "web_resources": web_resources
    }

    return data
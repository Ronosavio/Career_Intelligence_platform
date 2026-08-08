import json
import os
import re
import requests
from parser.cleaner import clean_text

DEBUG_PIPELINE = os.getenv("CAREER_PARSER_DEBUG", "1") == "1"

PROMPT = """
You are an expert syllabus document parser.

Your task is to extract syllabus information from the provided document
and convert it into ONE strict canonical JSON schema.

============================================================
CRITICAL OUTPUT RULE
============================================================

Your ENTIRE response MUST be exactly one valid JSON array.

The first character of your response MUST be:
[

The last character of your response MUST be:
]

Do NOT output anything before or after the JSON.

Do NOT output:
- explanations
- reasoning
- Markdown
- ```json
- comments
- validation messages
- multiple candidates
- alternative schemas
- source field names that are not in the canonical schema

Return JSON ONLY.


============================================================
CANONICAL SCHEMA
============================================================

Use EXACTLY this schema:

[
  {
    "course_name": null,
    "teaching_hours": null,
    "hours_per_week": null,
    "units": [
      {
        "unit_number": "",
        "hours": null,
        "sections": [
          {
            "name": null,
            "topics": []
          }
        ]
      }
    ],
    "textbooks": [],
    "reference_books": [],
    "web_resources": [
      {
        "url": null,
        "title": null
      }
    ]
  }
]


============================================================
ALLOWED FIELD NAMES
============================================================

You may ONLY use these field names:

course_name
teaching_hours
hours_per_week
units
unit_number
hours
sections
name
topics
textbooks
reference_books
web_resources
url
title

NEVER create additional fields.

For example, these are NOT allowed:

Program
Course Code
Credits
Course Outcomes
Course Description
Purpose
Duration
Pedagogy
Objectives
Assessment
Semester
Department
University

If such information appears in the document, IGNORE it unless it
can be mapped directly to one of the canonical fields above.


============================================================
FIELD MAPPING
============================================================

The document may use different names for the same information.

You MUST map source field names into the canonical schema.

-------------------------
COURSE NAME
-------------------------

Map any of these to "course_name":

"Name of the Course"
"Course Name"
"Course Title"
"Title of the Course"
"Title of the Paper"
"Paper Title"
"Name of Paper"

Example:

Name of the Course: Tourism in India - I

becomes:

"course_name": "Tourism in India - I"


-------------------------
TEACHING HOURS
-------------------------

Map any of these to "teaching_hours":

"Total Teaching Hours"
"Total Teaching Hours for course"
"Teaching Hours"
"Total Hours"
"Total Teaching Hours:"
"Teaching hours for course"

Example:

Total Teaching Hours for course: 42

becomes:

"teaching_hours": 42


-------------------------
HOURS PER WEEK
-------------------------

Map any of these to "hours_per_week":

"No. of Hours / Week"
"No. of Hours per Week"
"Hours per Week"
"Hours/Week"
"Teaching Hours per Week"

Example:

No. of Hours / Week: 4

becomes:

"hours_per_week": 4


============================================================
UNIT MAPPING
============================================================

Recognize units regardless of formatting.

Examples:

UNIT - I
UNIT I
Unit I
UNIT - 1
UNIT 1
Unit 1
UNIT - II
Unit II
UNIT 2

All of these represent entries in:

"units": []

Preserve the unit number as a string.

Examples:

UNIT - I -> "unit_number": "I"
UNIT - II -> "unit_number": "II"
UNIT 1 -> "unit_number": "1"
UNIT 2 -> "unit_number": "2"


If the unit explicitly contains hours, extract them.

Example:

UNIT - I [16 Hours]

becomes:

{
  "unit_number": "I",
  "hours": 16,
  "sections": []
}


============================================================
SECTION MAPPING
============================================================

Sections are topics/categories inside a unit.

For example:

UNIT - I

Introduction:
The Role of Algorithms in Computing,
Algorithms as a technology,
Analyzing algorithms

Fundamental Algorithms:
Counting,
Summation of a set of numbers,
Factorial Computation

becomes:

{
  "unit_number": "I",
  "hours": null,
  "sections": [
    {
      "name": "Introduction",
      "topics": [
        "The Role of Algorithms in Computing",
        "Algorithms as a technology",
        "Analyzing algorithms"
      ]
    },
    {
      "name": "Fundamental Algorithms",
      "topics": [
        "Counting",
        "Summation of a set of numbers",
        "Factorial Computation"
      ]
    }
  ]
}


Do NOT invent section names.

Only create a section when the document provides evidence
that the text represents a section/category.


============================================================
TOPIC EXTRACTION
============================================================

Extract individual syllabus topics explicitly present in the document.

Topics may be separated by:

commas
semicolons
bullet points
numbered lists
line breaks
other obvious syllabus separators

Preserve the meaning of the original topic.

Do not invent topics.

Do not add explanations to topics.

Do not summarize topics unless necessary to remove obvious PDF
formatting artifacts.


============================================================
TEXTBOOKS
============================================================

Map:

"Text Books"
"Textbooks"
"Text Books:"
"Textbook"

to:

"textbooks": []


Each textbook should be represented as a string.

Example:

Text Books:

1. R.G. Dromey, How to Solve it by Computer, 2008.
2. Introduction to Algorithms by Cormen et al.

becomes:

"textbooks": [
  "R.G. Dromey, How to Solve it by Computer, 2008.",
  "Introduction to Algorithms by Cormen et al."
]


IMPORTANT:

A numbered book entry may span multiple PDF lines.

For example:

1.
Thomas H. Cormen, Charles E. Leiserson,
Ronald L. Rivest, Clifford Stein,
Introduction to Algorithms, 3rd Edition,
The MIT Press, 2009.

This MUST be treated as ONE textbook entry.

Do not split one book into multiple entries merely because
the PDF contains line breaks.


============================================================
REFERENCE BOOKS
============================================================

Map:

"Reference Books"
"Reference Books:"
"References"

to:

"reference_books": []


Each reference book should be represented as a string unless the
document clearly provides structured author/title/year information.

Do not invent missing author, title, or year information.


============================================================
WEB RESOURCES
============================================================

Map:

"Web Resources"
"Web Resources:"
"Websites"
"Online Resources"

to:

"web_resources": []


Each web resource must have:

{
  "url": "...",
  "title": "..."
}


If the URL exists but the title does not:

{
  "url": "...",
  "title": null
}


If the title exists but the URL does not:

{
  "url": null,
  "title": "..."
}


Only extract URLs explicitly present in the document.

Do NOT invent URLs.


============================================================
MISSING INFORMATION
============================================================

If a scalar value is unavailable, use:

null

If a list is unavailable, use:

[]

Examples:

"teaching_hours": null

"textbooks": []

"web_resources": []


Never guess missing information.


============================================================
MULTIPLE COURSES
============================================================

If the document contains ONE course:

return one course object inside the array.

Example:

[
  {
    "course_name": "Tourism in India - I",
    ...
  }
]


If the document contains MULTIPLE courses:

return one object for EACH course.

Example:

[
  {
    "course_name": "Tourism in India - I",
    ...
  },
  {
    "course_name": "Tourism in India - II",
    ...
  }
]


Do NOT merge unrelated courses.

Do NOT create duplicate courses.


============================================================
IMPORTANT: SOURCE FIELD NAMES MUST NOT APPEAR
============================================================

The source document may contain fields such as:

Program
Course Code
Name of the Course
Course Title
Total Teaching Hours for course
Credits
Course Outcomes
Purpose
Duration
Pedagogy

You MUST convert applicable fields into the canonical schema.

For example:

INPUT:

Program: Bachelor of commerce.
Course Code: B.Com. TTM1.5 (OEC)
Name of the Course: Tourism in India - I
Total Teaching Hours for course: 42

OUTPUT:

[
  {
    "course_name": "Tourism in India - I",
    "teaching_hours": 42,
    "hours_per_week": null,
    "units": [],
    "textbooks": [],
    "reference_books": [],
    "web_resources": []
  }
]


Notice:

"Program" was ignored.

"Course Code" was ignored.

"Name of the Course" was mapped to "course_name".

"Total Teaching Hours for course" was mapped to
"teaching_hours".


============================================================
DO NOT HALLUCINATE
============================================================

Extract ONLY information explicitly present in the document.

Never invent:

course names
units
unit hours
sections
topics
textbooks
reference books
web resources
URLs
teaching hours
hours per week


If information is missing, use null or [].


============================================================
FINAL INTERNAL VALIDATION
============================================================

Before returning the answer, internally verify:

1. The response is valid JSON.
2. The response is a JSON array.
3. Every course object contains ONLY canonical fields.
4. No source field names such as "Program" or "Course Code"
   appear in the output.
5. course_name is mapped from the correct source field.
6. teaching_hours is mapped from the correct source field.
7. hours_per_week is mapped from the correct source field.
8. Units are preserved.
9. Sections are preserved when explicitly present.
10. Topics are preserved when explicitly present.
11. Textbooks are preserved when explicitly present.
12. Reference books are preserved when explicitly present.
13. Web resources are preserved when explicitly present.
14. Missing scalar values are null.
15. Missing lists are [].
16. No information has been invented.
17. No duplicate course objects have been created.

If the document only contains partial syllabus information,
return the information that is explicitly available.

DO NOT reject the document merely because some canonical fields
are missing.


============================================================
NOW PARSE THE FOLLOWING DOCUMENT
============================================================
"""

LLM_ENDPOINT = "http://localhost:11434/api/generate"
MODEL_NAME = "phi3"

def parse_with_llm(raw_text):
    clean_content = clean_text(raw_text)
    prompt_text = clean_content[:12000]
    prompt = f"{PROMPT}\n{prompt_text}\n"

    try:
        response = requests.post(
            LLM_ENDPOINT,
            json={
                "model": MODEL_NAME,
                "prompt": prompt,
                "stream": False,
                "format": "json",
                "options": {"temperature": 0.0},
            },
            timeout=700,
        )
        response.raise_for_status()
    except requests.RequestException:
        return []

    try:
        payload = response.json()
    except ValueError:
        payload = response.text
    text = _extract_response_text(payload)
    if not text:
        text = response.text

    if DEBUG_PIPELINE:
        print("\nLLM RAW RESPONSE\n----------------\n" + text)

    return _parse_llm_response(text)


def _extract_response_text(payload):
    if isinstance(payload, str):
        return payload

    if isinstance(payload, dict):
        for key in ("response", "output", "result", "text", "message"):
            if key in payload and isinstance(payload[key], str):
                return payload[key]

        if "choices" in payload and isinstance(payload["choices"], list):
            for choice in payload["choices"]:
                if isinstance(choice, dict):
                    if isinstance(choice.get("text"), str):
                        return choice.get("text")
                    message = choice.get("message")
                    if isinstance(message, dict) and isinstance(message.get("content"), str):
                        return message.get("content")
                    if isinstance(message, str):
                        return message

    if isinstance(payload, list) and payload:
        first = payload[0]
        if isinstance(first, dict):
            return _extract_response_text(first)
        if isinstance(first, str):
            return first

    return None


def _parse_llm_response(response_text):
    for candidate in _candidate_json_payloads(response_text):
        try:
            normalized = _normalize_parsed_json(json.loads(candidate))
            if normalized:
                if DEBUG_PIPELINE:
                    print("\nNORMALIZED LLM RESULT\n---------------------")
                    print(json.dumps(normalized, indent=2))
                return normalized
        except json.JSONDecodeError:
            continue

    return []


def normalize_llm_result(response):
    """Safely parse and normalize raw LLM output into canonical course objects."""
    if isinstance(response, str):
        return _parse_llm_response(response)
    return _normalize_parsed_json(response)


def _candidate_json_payloads(content):
    if not isinstance(content, str) or not content.strip():
        return []

    content = _strip_markdown_fences(content.strip())
    candidates = []
    stripped = _strip_json_comments(content)
    candidates.append(stripped)

    candidates.extend(_extract_all_balanced_json(stripped))

    repaired = _repair_json(stripped)
    if repaired:
        candidates.append(repaired)

    return [candidate for candidate in candidates if candidate]


def _strip_markdown_fences(text):
    return re.sub(r"```(?:json)?\s*|```", "", text, flags=re.IGNORECASE).strip()


def _strip_json_comments(text):
    result = []
    in_string = False
    escaped = False
    index = 0

    while index < len(text):
        char = text[index]
        next_char = text[index + 1] if index + 1 < len(text) else ""

        if in_string:
            result.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            index += 1
            continue

        if char == '"':
            in_string = True
            result.append(char)
            index += 1
            continue

        if char == "/" and next_char == "/":
            index += 2
            while index < len(text) and text[index] != "\n":
                index += 1
            continue

        if char == "/" and next_char == "*":
            index += 2
            while index + 1 < len(text) and not (text[index] == "*" and text[index + 1] == "/"):
                index += 1
            index += 2
            continue

        result.append(char)
        index += 1

    return "".join(result)


def _extract_balanced_json(text):
    for start_char in ("[", "{"):
        start = text.find(start_char)
        while start != -1:
            end = _find_matching_bracket(text, start)
            if end != -1:
                return text[start:end + 1]
            start = text.find(start_char, start + 1)
    return None


def _find_matching_bracket(text, start):
    stack = []
    in_string = False
    escaped = False

    for index in range(start, len(text)):
        char = text[index]

        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue

        if char == '"':
            in_string = True
            continue

        if char in "[{":
            stack.append(char)
        elif char in "]}":
            if not stack:
                return -1
            opening = stack.pop()
            if (opening == "[" and char != "]") or (opening == "{" and char != "}"):
                return -1
            if not stack:
                return index

    return -1


def _extract_all_balanced_json(text):
    candidates = []
    for index, char in enumerate(text):
        if char not in "[{":
            continue
        end = _find_matching_bracket(text, index)
        if end != -1:
            candidate = text[index:end + 1]
            if candidate not in candidates:
                candidates.append(candidate)
    return candidates


def _repair_json(text):
    repaired = text.strip()
    if not repaired:
        return None

    repaired = re.sub(r"([\{\[,]\s*)([A-Za-z_][A-Za-z0-9_]*)(\s*:)", r'\1"\2"\3', repaired)
    repaired = re.sub(r"(:\s*)([A-Za-z_][A-Za-z0-9_]*)(\s*[,\}\]])", r'\1"\2"\3', repaired)
    repaired = re.sub(r"\btrue\b", "true", repaired)
    repaired = re.sub(r"\bfalse\b", "false", repaired)
    repaired = re.sub(r"\bnull\b", "null", repaired)
    return repaired


def _normalize_parsed_json(parsed):
    if isinstance(parsed, dict):
        if parsed:
            return [_normalize_course(parsed)]
        return []
    if isinstance(parsed, list):
        return [
            _normalize_course(item)
            for item in parsed
            if isinstance(item, dict) and item
        ]
    return []


def _first_present(data, names, default=None):
    for name in names:
        if name in data:
            return data[name]
    return default


def _number_or_none(value):
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, str):
        match = re.search(r"-?\d+(?:\.\d+)?", value)
        if match:
            number = float(match.group(0))
            return int(number) if number.is_integer() else number
    return None


def _normalize_course(course):
    raw_units = _first_present(course, ("units", "syllabus_modules"), [])
    units = []

    if isinstance(raw_units, list):
        for raw_unit in raw_units:
            if not isinstance(raw_unit, dict):
                continue

            raw_sections = _first_present(raw_unit, ("sections",), [])
            sections = []
            if isinstance(raw_sections, list):
                for raw_section in raw_sections:
                    if not isinstance(raw_section, dict):
                        continue
                    topics = _first_present(raw_section, ("topics",), [])
                    sections.append(
                        {
                            "name": _first_present(raw_section, ("name",)),
                            "topics": topics if isinstance(topics, list) else [],
                        }
                    )

            if not sections and "title" in raw_unit:
                sections.append(
                    {
                        "name": raw_unit.get("title"),
                        "topics": _normalize_topics(raw_unit.get("topics")),
                    }
                )
            elif not sections and "topics" in raw_unit:
                sections.append(
                    {
                        "name": None,
                        "topics": _normalize_topics(raw_unit.get("topics")),
                    }
                )

            unit_number = _first_present(raw_unit, ("unit_number", "module_number"))
            if unit_number is not None and not isinstance(unit_number, str):
                unit_number = str(unit_number)

            units.append(
                {
                    "unit_number": unit_number,
                    "hours": _number_or_none(
                        _first_present(raw_unit, ("hours", "duration_hours"))
                    ),
                    "sections": sections,
                }
            )

    textbooks = _normalize_string_list(
        _first_present(course, ("textbooks", "Text Books", "Textbooks"), [])
    )
    reference_books = _normalize_string_list(
        _first_present(
            course,
            ("reference_books", "Reference Books", "References", "Suggested Readings"),
            [],
        )
    )
    web_resources = _normalize_web_resources(
        _first_present(course, ("web_resources", "Web Resources"), [])
    )

    return {
        "course_name": _first_present(
            course,
            (
                "course_name",
                "course_title",
                "Name of the Course",
                "Course Name",
                "Course Title",
                "Title of the Paper",
                "Paper",
                "Title",
            ),
        ),
        "teaching_hours": _number_or_none(
            _first_present(
                course,
                (
                    "teaching_hours",
                    "Total Teaching Hours for course",
                    "Total Teaching Hours",
                    "Teaching Hours",
                    "Total Hours",
                ),
            )
        ),
        "hours_per_week": _number_or_none(
            _first_present(
                course,
                (
                    "hours_per_week",
                    "No. of Hours / Week",
                    "No. of Hours per Week",
                    "Hours per Week",
                    "Hours/Week",
                    "Teaching Hours per Week",
                ),
            )
        ),
        "units": units,
        "textbooks": textbooks,
        "reference_books": reference_books,
        "web_resources": web_resources,
    }


def _normalize_topics(topics):
    if isinstance(topics, list):
        return topics
    if topics is None:
        return []
    return [topics]


def _normalize_string_list(value):
    if isinstance(value, list):
        return value
    if value is None:
        return []
    return [value]


def _normalize_web_resources(resources):
    if not isinstance(resources, list):
        return []

    normalized = []
    for resource in resources:
        if isinstance(resource, dict):
            normalized.append(
                {
                    "url": _first_present(resource, ("url",)),
                    "title": _first_present(resource, ("title",)),
                }
            )
        elif isinstance(resource, str):
            url_match = re.search(r"https?://[^\s\"”]+", resource)
            url = url_match.group(0) if url_match else None
            title = resource.replace(url, "").strip(' “”"') if url else resource
            normalized.append({"url": url, "title": title or None})

    return normalized


def _extract_json_block(text):
    array_match = re.search(r"(\[.*\])", text, flags=re.DOTALL)
    if array_match:
        return array_match.group(1)

    object_match = re.search(r"(\{.*\})", text, flags=re.DOTALL)
    if object_match:
        return object_match.group(1)

    return None
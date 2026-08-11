import json
import os
import re
import requests

from parser.cleaner import clean_text
from parser.normalizer import is_meaningful_course, normalize_llm_output


# ============================================================
# CONFIG
# ============================================================

LLM_ENDPOINT = "http://127.0.0.1:11434/api/generate"
MODEL_NAME = "phi3"

DEBUG_PIPELINE = os.getenv("CAREER_PARSER_DEBUG", "0") == "1"


# ============================================================
# CANONICAL LLM PROMPT
# ============================================================

PROMPT = """
You are an expert university syllabus document parser.

Your task is to extract syllabus information from the supplied text.

IMPORTANT:
- Extract ONLY information explicitly present in the input.
- Do NOT invent information.
- Do NOT guess missing values.
- Return JSON ONLY.
- Do NOT return Markdown.
- Do NOT use ```json fences.
- Do NOT provide explanations.
- Do NOT provide comments.
- Do NOT return Program, Course Code, Credits, Purpose, Pedagogy,
  Course Outcomes, Skill Development Activities, etc. unless they
  correspond to a field in the schema below.

Use EXACTLY these canonical field names and this schema:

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

CRITICAL: use ONLY the canonical keys above. Do NOT use alternate names such as:
- total_teaching_hours, total_hours, course_title
- unit_title, module_title, no_of_hours, duration_hours
- referencebooks, Text Books, Reference Books as field names

Rules:

1. course_name
   - Extract the actual name of the course.
   - Do not use the program name.
   - Do not use a topic as the course name.

2. teaching_hours
   - Extract total teaching hours if explicitly available.
   - Use the key teaching_hours only.

3. hours_per_week
   - Extract hours per week if explicitly available.
   - Use the key hours_per_week only.

4. units
   - Extract every Unit or Module explicitly present.
   - Use unit_number for the unit/module number.
   - Use hours for the stated duration of each unit.
   - Put the unit/module title into sections.name.
   - Put topics belonging to that unit into sections.topics.

5. textbooks
   - Return a list of strings (book citations).
   - Extract only actual textbooks.
   - Do not put section labels such as "referencebooks" here.

6. reference_books
   - Return a list of strings (book citations).
   - Extract only actual reference books.

7. web_resources
   - Extract only actual URLs/resources explicitly present.

8. Missing scalar values must be null.
9. Missing lists must be [].
10. Never invent data.
11. If there is one course, return one object inside the array.
12. If there are multiple courses, return multiple objects.
"""


RECOVERY_INSTRUCTIONS = """
RECOVERY MODE:

The document may contain information in a non-standard format.

Try to recover only the missing fields requested below.

Common equivalent labels include:

Course:
- Name of the Course
- Course Name
- Course Title
- Name of Paper
- Paper Title
- Title of the Course

Teaching hours:
- Total Teaching Hours
- Total Teaching Hours for course
- Teaching Hours
- Total Hours

Hours per week:
- Hours per Week
- Hours/Week
- Hrs per week
- Hrs/Week
- No. of Hours / Week

Units:
- Unit
- Unit No.
- Module
- Module No.
- Chapter

Unit duration:
- Hrs
- Hours
- Duration
- Duration Hours

Do not invent information.
"""


# ============================================================
# PUBLIC ENTRY POINT
# ============================================================

def parse_with_llm(raw_text, course_block=None, missing_fields=None):
    """
    Send syllabus text to the LLM and return canonical course objects.
    """

    clean_content = clean_text(raw_text)

    prompt_text = clean_text(
        course_block or clean_content
    )[:12000]

    recovery = ", ".join(missing_fields or [])

    prompt = (
        f"{PROMPT}\n"
        f"{RECOVERY_INSTRUCTIONS}\n"
        f"Missing or weak fields: {recovery or 'inspect the block'}\n\n"
        f"SYLLABUS TEXT:\n"
        f"{prompt_text}\n"
    )

    try:
        response = requests.post(
            LLM_ENDPOINT,
            json={
                "model": MODEL_NAME,
                "prompt": prompt,
                "stream": False,
                "format": "json",
                "options": {
                    "temperature": 0.0
                },
            },
            timeout=700,
        )

        response.raise_for_status()

    except requests.RequestException as exc:

        if DEBUG_PIPELINE:
            print("\nLLM REQUEST ERROR")
            print("----------------")
            print(exc)

        return []

    try:
        payload = response.json()

    except ValueError:
        payload = response.text

    text = _extract_response_text(payload)

    if not text:
        text = response.text

    if DEBUG_PIPELINE:
        print("\nLLM RAW RESPONSE")
        print("----------------")
        print(text)

    result = _parse_llm_response(text)

    if DEBUG_PIPELINE:
        print("\nNORMALIZED LLM RESULT")
        print("---------------------")
        print(
            json.dumps(
                result,
                indent=2,
                ensure_ascii=False
            )
        )

    return result


# ============================================================
# RESPONSE EXTRACTION
# ============================================================

def _extract_response_text(payload):

    if isinstance(payload, str):
        return payload

    if isinstance(payload, dict):

        for key in (
            "response",
            "output",
            "result",
            "text",
        ):
            value = payload.get(key)

            if isinstance(value, str):
                return value

        message = payload.get("message")

        if isinstance(message, dict):

            content = message.get("content")

            if isinstance(content, str):
                return content

        choices = payload.get("choices")

        if isinstance(choices, list):

            for choice in choices:

                if not isinstance(choice, dict):
                    continue

                text = choice.get("text")

                if isinstance(text, str):
                    return text

                message = choice.get("message")

                if isinstance(message, dict):

                    content = message.get("content")

                    if isinstance(content, str):
                        return content

    if isinstance(payload, list) and payload:

        for item in payload:

            if isinstance(item, str):
                return item

            if isinstance(item, dict):

                result = _extract_response_text(item)

                if result:
                    return result

    return None


# ============================================================
# LLM RESPONSE PARSER
# ============================================================

def _parse_llm_response(response_text):

    if not isinstance(response_text, str):
        return []

    response_text = response_text.strip()

    if not response_text:
        return []

    candidates = _candidate_json_payloads(response_text)

    for candidate in candidates:

        try:

            parsed = json.loads(candidate)

        except json.JSONDecodeError:
            continue

        normalized = normalize_llm_result(parsed)

        if normalized:
            meaningful = [
                course
                for course in normalized
                if is_meaningful_course(course)
            ]
            if meaningful:
                return meaningful

    return []


# ============================================================
# NORMALIZE LLM RESULT
# ============================================================

def normalize_llm_result(response):
    """
    Converts any supported LLM JSON structure into canonical course objects.
    Delegates alias resolution to parser.normalizer.
    """
    if response is None:
        return []

    if isinstance(response, str):
        return _parse_llm_response(response)

    return normalize_llm_output(response)


# ============================================================
# JSON EXTRACTION / REPAIR
# ============================================================

def _candidate_json_payloads(content):

    if not isinstance(content, str):
        return []

    content = content.strip()

    if not content:
        return []

    content = _strip_markdown_fences(content)

    stripped = _strip_json_comments(content)

    candidates = []

    # Entire response
    candidates.append(stripped)

    # Every balanced JSON object/array
    candidates.extend(
        _extract_all_balanced_json(stripped)
    )

    # Repaired response
    repaired = _repair_json(stripped)

    if repaired:
        candidates.append(repaired)

    # Remove duplicates while preserving order
    result = []

    for candidate in candidates:

        candidate = candidate.strip()

        if candidate and candidate not in result:
            result.append(candidate)

    return result


def _strip_markdown_fences(text):

    return re.sub(
        r"```(?:json)?\s*|```",
        "",
        text,
        flags=re.IGNORECASE,
    ).strip()


def _strip_json_comments(text):

    result = []

    in_string = False
    escaped = False
    index = 0

    while index < len(text):

        char = text[index]

        next_char = (
            text[index + 1]
            if index + 1 < len(text)
            else ""
        )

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

        # //
        if char == "/" and next_char == "/":

            index += 2

            while (
                index < len(text)
                and text[index] != "\n"
            ):
                index += 1

            continue

        # /*
        if char == "/" and next_char == "*":

            index += 2

            while (
                index + 1 < len(text)
                and not (
                    text[index] == "*"
                    and text[index + 1] == "/"
                )
            ):
                index += 1

            index += 2
            continue

        result.append(char)
        index += 1

    return "".join(result)


def _extract_all_balanced_json(text):

    candidates = []

    for index, char in enumerate(text):

        if char not in "[{":
            continue

        end = _find_matching_bracket(
            text,
            index
        )

        if end == -1:
            continue

        candidate = text[
            index:end + 1
        ]

        if candidate not in candidates:
            candidates.append(candidate)

    return candidates


def _find_matching_bracket(text, start):

    stack = []

    in_string = False
    escaped = False

    for index in range(
        start,
        len(text)
    ):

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

            if (
                opening == "["
                and char != "]"
            ):
                return -1

            if (
                opening == "{"
                and char != "}"
            ):
                return -1

            if not stack:
                return index

    return -1


def _repair_json(text):

    repaired = text.strip()

    if not repaired:
        return None

    # Quote simple unquoted keys
    repaired = re.sub(
        r"([\{\[,]\s*)([A-Za-z_][A-Za-z0-9_ -]*)(\s*:)",
        r'\1"\2"\3',
        repaired,
    )

    # Remove trailing commas
    repaired = re.sub(
        r",\s*([}\]])",
        r"\1",
        repaired,
    )

    return repaired


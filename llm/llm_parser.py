import json
import re
import requests
from parser.cleaner import clean_text

PROMPT = """You are an expert document parser.

Extract the syllabus into JSON.

Return ONLY valid JSON.

Schema:

[
  {
    "course_name":"",
    "teaching_hours":0,
    "hours_per_week":0,
    "units":[
      {
        "unit_number":"",
        "hours":0,
        "sections":[
          {
            "name":"",
            "topics":[]
          }
        ]
      }
    ],
    "textbooks":[],
    "reference_books":[],
    "web_resources":[]
  }
]

Rules:

Return ONLY valid JSON.

If the document contains a single course, return a one-element array.
If the document contains multiple courses, return an array of course objects.

Do not explain.
Do not think aloud.
Do not add markdown.

Extract the following syllabus:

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
            timeout=300,
        )
        response.raise_for_status()
    except requests.RequestException:
        return []

    payload = response.json()
    text = _extract_response_text(payload)
    if not text:
        text = response.text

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
    if not response_text:
        return []

    content = response_text.strip()
    if not content:
        return []

    for candidate in _candidate_json_payloads(content):
        try:
            return _normalize_parsed_json(json.loads(candidate))
        except json.JSONDecodeError:
            continue

    return []


def _candidate_json_payloads(content):
    candidates = []
    stripped = _strip_json_comments(content)
    candidates.append(stripped)

    balanced = _extract_balanced_json(stripped)
    if balanced:
        candidates.append(balanced)

    repaired = _repair_json(stripped)
    if repaired:
        candidates.append(repaired)

    return [candidate for candidate in candidates if candidate]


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
            return [parsed]
        return []
    if isinstance(parsed, list):
        return [item for item in parsed if isinstance(item, dict) and item]
    return []


def _extract_json_block(text):
    array_match = re.search(r"(\[.*\])", text, flags=re.DOTALL)
    if array_match:
        return array_match.group(1)

    object_match = re.search(r"(\{.*\})", text, flags=re.DOTALL)
    if object_match:
        return object_match.group(1)

    return None
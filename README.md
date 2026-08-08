# Career Intelligence Platform

Career Intelligence Platform is a Python pipeline for extracting structured syllabus data from PDF documents. It combines deterministic text parsing with validation and an optional LLM fallback for incomplete or low-confidence extraction.

The current implementation focuses on syllabus structure: courses, teaching hours, units, topics, textbooks, reference books, and web resources. The extracted data is kept in a stable canonical schema so that downstream validation and merging do not depend on the format of the source PDF or the LLM response.

## Features

- Reads syllabus PDFs from remote URLs or local file paths.
- Cleans extracted PDF text before parsing.
- Splits documents into course blocks using course-code and course-heading patterns.
- Extracts course names and teaching-hour metadata from common labels.
- Recognizes syllabus headings such as `Module No. 1: Introduction (10 Hrs)`, `Module 1:`, `Unit No. 1:`, `Unit 1:`, `Chapter 1:`, and `Paper 1:`.
- Extracts unit numbers, hours, section names, and explicitly available topics.
- Keeps textbook and reference-book extraction inside their labeled sections.
- Validates each course and reports a score, validity flag, and errors.
- Uses an LLM fallback only when deterministic extraction is missing or below the configured validation threshold.
- Normalizes single-object, array, alternate-field, numeric-string, and Markdown-wrapped LLM responses.
- Merges LLM values conservatively, using them to fill missing deterministic data rather than replacing reliable values with null or empty values.
- Provides pipeline debug output for regex extraction, LLM responses, normalization, merging, and validation.

## Pipeline

```text
PDF or local file
		|
		v
PDF text extraction
		|
		v
Text cleaning
		|
		v
Deterministic course, metadata, unit, book, and web-resource parsing
		|
		v
Course validation
		|
		+--> Valid result: return deterministic data
		|
		+--> Missing or low-confidence result:
						 LLM extraction
								 |
								 v
						 JSON candidate extraction
								 |
								 v
						 Canonical normalization
								 |
								 v
						 LLM validation
								 |
								 v
						 Conservative merge with deterministic data
								 |
								 v
						 Final validation
```

## Project Structure

```text
Career_Intelligence_platform/
|-- main.py
|-- tmp_inspect_llm.py
|-- llm/
|   `-- llm_parser.py
`-- parser/
		|-- book_parser.py
		|-- cleaner.py
		|-- course_splitter.py
		|-- metadata_parser.py
		|-- normalizer.py
		|-- parser.py
		|-- pdf_reader.py
		|-- unit_parser.py
		|-- utils.py
		|-- validator.py
		`-- web_parser.py
```

## Requirements

- Python 3.10 or newer is recommended.
- `PyMuPDF` for PDF text extraction.
- `requests` for remote PDFs and the optional LLM endpoint.
- An Ollama-compatible HTTP endpoint is required only when LLM fallback is used.

Install the Python dependencies in the active virtual environment:

```powershell
python -m pip install pymupdf requests
```

The repository currently does not include a `requirements.txt` file. The project has been run with the included `myvenv` environment.

## Running the Parser

From the `Career_Intelligence_platform` directory:

```powershell
python main.py
```

`main.py` currently runs the sample BCA syllabus URL configured in the script and prints the number of courses, each course name, the validation score, and whether the LLM fallback was used.

To parse another document from Python:

```python
from parser.parser import parse_syllabus

courses = parse_syllabus("path/to/syllabus.pdf")

for course in courses:
		print(course["course_name"])
		print(course["units"])
```

Remote URLs are supported as well:

```python
courses = parse_syllabus(
		"https://claretcollege.edu.in/pdf/NEP1_Sem_BCom_TTM.pdf"
)
```

## Canonical Schema

The parser returns a list of course dictionaries. Each course follows this structure:

```json
[
	{
		"course_name": "Financial Accountancy",
		"teaching_hours": 42,
		"hours_per_week": null,
		"units": [
			{
				"unit_number": "1",
				"hours": 10,
				"sections": [
					{
						"name": "Introduction to Accountancy",
						"topics": [
							"Introduction",
							"Meaning and Definition of Accounting"
						]
					}
				]
			}
		],
		"textbooks": [],
		"reference_books": [],
		"web_resources": []
	}
]
```

The supported canonical fields are:

```text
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
```

The normalizer maps common alternate LLM labels into this schema, including:

```text
Name of the Course                 -> course_name
Course Title                       -> course_name
Total Teaching Hours for course   -> teaching_hours
Total Hours                        -> teaching_hours
Hours per Week                     -> hours_per_week
```

`normalize_course()` handles one course dictionary. `normalize_llm_output()` handles the complete LLM result and always returns a list. This separation prevents a list from being passed to code that expects dictionary methods such as `.get()`.

## Validation and Fallback

Validation checks include course name presence, unit presence, unit number presence, non-negative numeric unit hours, section and topic structure, and optional textbook, reference, web-resource, and scalar metadata checks when source text is available.

The configured thresholds are defined in `parser/parser.py`:

```python
VALIDATION_THRESHOLD = 90
LLM_FALLBACK_THRESHOLD = 80
```

The LLM result is normalized and validated before it is considered for merging. If the LLM result is empty or invalid, the deterministic result is retained.

## LLM Fallback

The current LLM integration uses:

```text
Endpoint: http://localhost:11434/api/generate
Model:    phi3
```

Start Ollama and make the configured model available before running a case that requires fallback. The parser sends cleaned text and expects a JSON array of canonical course objects. Recovery code also accepts balanced JSON candidates and Markdown-wrapped JSON.

LLM fallback is optional. Deterministic extraction is returned directly when all parsed courses satisfy the configured validation requirements.

## Debug Output

Debug logging is enabled by default through `CAREER_PARSER_DEBUG`:

```powershell
$env:CAREER_PARSER_DEBUG = "1"
python main.py
```

Disable verbose payload logging when only the final summary is needed:

```powershell
$env:CAREER_PARSER_DEBUG = "0"
python main.py
```

Debug output includes regex results, course names, unit counts, unit titles and hours, validation scores, fallback decisions, raw LLM responses, normalized LLM results, merged results, and final validation.

## Inspection Script

`tmp_inspect_llm.py` is a focused inspection utility for the LLM response. It reads the sample PDF, cleans the text, sends it to the local LLM endpoint, extracts JSON candidates, parses each candidate, calls `normalize_llm_output()`, and prints the normalized result.

Run it from the project directory:

```powershell
python tmp_inspect_llm.py
```

## Verification

Compile the parser modules:

```powershell
python -m py_compile parser\parser.py parser\normalizer.py parser\unit_parser.py parser\metadata_parser.py parser\book_parser.py parser\course_splitter.py llm\llm_parser.py
```

The B.Com Tourism and Travel Management sample has been used to verify deterministic extraction of module headings such as:

```text
Module No. 1: Introduction to Accountancy (10 Hrs)
Module No. 2: Consignment Accounts (12 Hrs)
Module No. 3: Accounting for Inland Branches (12 Hrs)
Module No. 4: Leasing & Hire Purchase (14 Hrs)
Module No. 5: Emerging Trends in Accounting (08 Hrs)
```

The first course in that document was extracted with five units and a validation score of 95 without using the LLM fallback.

## Current Scope

The current project is an extraction and normalization foundation. It does not yet implement the full career-recommendation layer described by the project vision. The active code focuses on reliable syllabus parsing, canonical data production, validation, and recovery from inconsistent LLM output.

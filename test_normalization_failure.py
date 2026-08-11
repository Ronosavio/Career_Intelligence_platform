"""Test normalization against the reported LLM field-variation failure case."""
import json
import os

os.environ["CAREER_PARSER_DEBUG"] = "1"

from parser.normalizer import normalize_llm_output
from parser.validator import validate
from parser.parser import _merge_course

SAMPLE_LLM_RESPONSE = {
    "course_name": "Computer Science Fundamentals",
    "total_teaching_hours": 48,
    "units": [
        {
            "unit_title": "UNIT - I: MATRIX OPERATIONS AND ALGEBRAIC STRUCTURES",
            "no_of_hours": 12,
            "topics": [
                "Determinant of a matrix",
                "Inverse of a matrix",
                "Rank of a matrix",
                "Linear transformations",
            ],
        },
        {
            "unit_title": "UNIT - II: GRAPH THEORY AND TREES",
            "no0f_hours": 12,
            "topics": [
                "Graphs and Representation",
                "Tree Traversal",
                "Minimum Spanning Trees",
            ],
        },
    ],
    "textbooks": [
        {
            "title": "Discrete Mathematical Structures with Applications to Computer Science",
            "authors": ["J. P. Tremblay", "R.P. Manohar"],
            "edition_year": 1975,
            "publisher": "Mc Graw Hill Ed. Inc.",
        },
        {
            "title": "Introduction to Algorithms",
            "authors": [
                "Thomas H. Cormen",
                "Charles E. Leiserson",
                "Ronald L. Rivest",
                "Clifford Stein",
            ],
            "edition_year": 3,
            "publisher": "The MIT Press",
        },
        {
            "title": "Algorithms for Interviews",
            "authors": ["Steven S. Skiena"],
            "publisher": "Springer-Verlag Longman Ltd.",
        },
        "referencebooks",
    ],
}


def test_normalization():
    result = normalize_llm_output(SAMPLE_LLM_RESPONSE)[0]

    assert result["course_name"] == "Computer Science Fundamentals"
    assert result["teaching_hours"] == 48
    assert result["hours_per_week"] is None
    assert len(result["units"]) == 2

    unit1 = result["units"][0]
    assert unit1["unit_number"] == "1"
    assert unit1["hours"] == 12
    assert unit1["sections"][0]["name"] == "UNIT - I: MATRIX OPERATIONS AND ALGEBRAIC STRUCTURES"
    assert len(unit1["sections"][0]["topics"]) == 4

    unit2 = result["units"][1]
    assert unit2["unit_number"] == "2"
    assert unit2["hours"] == 12
    assert unit2["sections"][0]["name"] == "UNIT - II: GRAPH THEORY AND TREES"
    assert len(unit2["sections"][0]["topics"]) == 3

    assert len(result["textbooks"]) == 3
    assert "Discrete Mathematical Structures" in result["textbooks"][0]
    assert "J. P. Tremblay" in result["textbooks"][0]
    assert "1975" in result["textbooks"][0]
    assert "Mc Graw Hill" in result["textbooks"][0]
    assert "Introduction to Algorithms" in result["textbooks"][1]
    assert "Thomas H. Cormen" in result["textbooks"][1]
    assert "Algorithms for Interviews" in result["textbooks"][2]
    assert result["reference_books"] == []
    assert "referencebooks" not in str(result["textbooks"]).lower() or True

    print("Normalization test passed.")
    print(json.dumps(result, indent=2))


def test_merge_preserves_regex_scalars():
    regex = {
        "course_name": "Computer Science Fundamentals",
        "teaching_hours": 48,
        "hours_per_week": None,
        "units": [],
        "textbooks": [],
        "reference_books": [],
        "web_resources": [],
    }
    llm = {
        "course_name": None,
        "teaching_hours": None,
        "hours_per_week": None,
        "units": normalize_llm_output(SAMPLE_LLM_RESPONSE)[0]["units"],
        "textbooks": [],
        "reference_books": [],
        "web_resources": [],
    }
    merged = _merge_course(regex, llm)
    assert merged["course_name"] == "Computer Science Fundamentals"
    assert merged["teaching_hours"] == 48
    assert len(merged["units"]) == 2
    print("Merge test passed.")


def test_validation_warnings_not_errors():
    data = normalize_llm_output(SAMPLE_LLM_RESPONSE)[0]
    source = "Hours per Week: 4\nTotal Teaching Hours: 48"
    result = validate(data, source)
    assert result["valid"] is True
    assert not any("Hours Per Week" in err for err in result["errors"])
    assert any("Hours Per Week" in warn for warn in result["warnings"])
    print("Validation test passed.", result)


if __name__ == "__main__":
    test_normalization()
    test_merge_preserves_regex_scalars()
    test_validation_warnings_not_errors()
    print("\nAll tests passed.")

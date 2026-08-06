from parser.cleaner import clean_text
from parser.course_splitter import split_courses
from parser.pdf_reader import read


def test_pipeline_reads_and_splits():
    raw_text = read("https://claretcollege.edu.in/pdf/NEP1_2Sem_BSc.pdf")
    cleaned_text = clean_text(raw_text)
    blocks = split_courses(cleaned_text)

    assert cleaned_text
    assert len(blocks) >= 1

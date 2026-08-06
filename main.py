from parser.parser import parse_syllabus

courses = parse_syllabus("https://bangaloreuniversity.karnataka.gov.in/uploads/media_to_upload1723097496.pdf")
print(f"Parsed {len(courses)} course(s)")
for course in courses:
    print(f"Course: {course.get('course_name')}")
    print(f"Validation score: {course.get('validation', {}).get('score')}")
    print(f"Used LLM fallback: {course.get('used_llm_fallback', False)}")
    print("-" * 40)

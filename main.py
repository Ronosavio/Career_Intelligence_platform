from parser.parser import parse_syllabus

courses = parse_syllabus("https://claretcollege.edu.in/pdf/NEP1_2Sem_BSc.pdf")
print(f"Parsed {len(courses)} course(s)")
for course in courses:
    print(course.get("course_name"), course.get("validation", {}).get("score"))
    print(course)

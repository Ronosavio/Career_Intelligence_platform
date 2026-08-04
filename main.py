from Curriculum_Extraction_Engine.filter_pdf import clean_pdf
import requests
content = clean_pdf()

prompt = """You are an expert document parser.

Extract the syllabus into JSON.

Return ONLY valid JSON.

Schema:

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

Rules:

Return ONLY valid JSON.

Do not explain.
Do not think aloud.
Do not add markdown.
  
Extract the following syllabus:

"""

response = requests.post(
    "http://localhost:11434/api/generate",
    json={
        "model": "phi3",
        "prompt": f"{prompt} This is the content: {content} ",
        "stream": False
    }
)
print(response.json()['response'])

# print(content)



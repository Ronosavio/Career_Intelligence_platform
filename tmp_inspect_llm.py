import requests
from parser.cleaner import clean_text
from llm.llm_parser import PROMPT, _candidate_json_payloads
from parser.pdf_reader import read
from parser.normalizer import normalize_llm_output

raw = read("https://claretcollege.edu.in/pdf/NEP1_Sem_BCom_TTM.pdf")

prompt = f'{PROMPT}\n{clean_text(raw)}\n'
r = requests.post('http://127.0.0.1:11434/api/generate', 
json={'model': 'phi3', 'prompt': prompt, 'stream': False, "format": "json"}, timeout=720)

text = r.json()['response']
print(text[:1200])
# print('---CANDIDATES---')
# for i, candidate in enumerate(_candidate_json_payloads(text), 1):
#     print(i)
#     print(candidate[:1000])
#     print('---')


import json

print("=" * 80)
print("CANDIDATES")
print("=" * 80)

for i, candidate in enumerate(_candidate_json_payloads(text), 1):

    print(f"\nCandidate {i}")
    print(candidate)

    try:
        data = json.loads(candidate)
        data = normalize_llm_output(data)
        print("✅ VALID JSON")
        print(json.dumps(data, indent=2))

    except json.JSONDecodeError as e:
        print("❌ INVALID JSON")
        print("Error:", e)

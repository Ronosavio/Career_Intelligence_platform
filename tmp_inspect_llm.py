import requests
from parser.cleaner import clean_text
from llm.llm_parser import PROMPT, _candidate_json_payloads

raw = 'sample'
prompt = f'{PROMPT}\n{clean_text(raw)}\n'
r = requests.post('http://127.0.0.1:11434/api/generate', json={'model': 'phi3', 'prompt': prompt, 'stream': False}, timeout=120)
text = r.json()['response']
print(text[:1200])
print('---CANDIDATES---')
for i, candidate in enumerate(_candidate_json_payloads(text), 1):
    print(i)
    print(candidate[:1000])
    print('---')

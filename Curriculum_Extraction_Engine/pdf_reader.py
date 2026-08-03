import pymupdf
import requests
# print(response.status_code)
# print(response.headers.get("Content-Type"))
# print(len(response.content))
def read():
    url = "https://claretcollege.edu.in/pdf/NEP1_2Sem_BSc.pdf"
    response = requests.get(url)
    response.raise_for_status()
    doc = pymupdf.open(stream=response.content, filetype="pdf")
    for i in range(doc.page_count):
        if i+1 == 7:
            page = doc.load_page(i)
            # print(i + 1, page.get_text())
            break
    return page.get_text()


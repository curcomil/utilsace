import requests

API_KEY = "7570b366241421fdb3b2d704cfc39b59"
AFFILIATION_ID = "3965"

url = "https://api.elsevier.com/content/search/scopus"
params = {
    "query": f"AF-ID({AFFILIATION_ID})",
    "count": 25,   # cantidad de resultados por página (máx 200)
    "start": 0     # inicio de la paginación
}
headers = {
    "Accept": "application/json",
    "X-ELS-APIKey": API_KEY
}

response = requests.get(url, headers=headers, params=params)

if response.status_code == 200:
    data = response.json()
    print(data)
else:
    print("Error:", response.status_code, response.text)

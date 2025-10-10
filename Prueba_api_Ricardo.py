import requests

API_KEY = "4520aec7d7f6c29947098345d758e916"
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

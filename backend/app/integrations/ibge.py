import unicodedata

import httpx

BASE_URL = "https://servicodados.ibge.gov.br/api"


def normalize(name: str) -> str:
    """Sem acentos nem maiúsculas: o produtor pode ter digitado "sao paulo"."""
    decomposed = unicodedata.normalize("NFD", name)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).lower().strip()


async def get_municipality_center(state: str, name: str) -> tuple[float, float] | None:
    """Latitude e longitude do centro do município, ou None se o nome não existir na UF."""
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=5) as client:
        resp = await client.get(f"/v1/localidades/estados/{state}/municipios")
        resp.raise_for_status()
        wanted = normalize(name)
        code = next((m["id"] for m in resp.json() if normalize(m["nome"]) == wanted), None)
        if code is None:
            return None

        resp = await client.get(f"/v3/malhas/municipios/{code}/metadados")
        resp.raise_for_status()
        center = resp.json()[0]["centroide"]
        return center["latitude"], center["longitude"]

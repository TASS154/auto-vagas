from app.sources.http import get
from app.textutil import clip, tokenize


def search_ciee(queries: list[str], location: str) -> list[dict]:
    wanted = set()
    for query in queries:
        wanted |= tokenize(query)
    matched: list[dict] = []
    fallback: list[dict] = []
    headers = {
        "Accept": "application/json",
        "Origin": "https://portal.ciee.org.br",
        "Referer": "https://portal.ciee.org.br/",
    }
    for page in range(3):
        response = get(
            "https://api.ciee.org.br/vagas/vitrine-vaga/publicadas",
            params={"sort": "codigoVaga,desc", "size": 50, "page": page},
            headers=headers,
        )
        for item in response.json().get("content") or []:
            job = _to_job(item)
            fallback.append(job)
            blob = " ".join(
                [
                    job["title"],
                    job.get("description") or "",
                    item.get("areaProfissional") or "",
                    item.get("areaAtuacao") or "",
                ]
            )
            if not wanted or (tokenize(blob) & wanted):
                matched.append(job)
    return matched or fallback[:20]


def _to_job(item: dict) -> dict:
    local = item.get("local") or {}
    source_id = str(item.get("codigoVaga"))
    salary = item.get("bolsaAuxilio") or item.get("salario")
    title = " · ".join(bit for bit in [item.get("areaProfissional"), item.get("tipoVaga")] if bit) or "Vaga CIEE"
    return {
        "source": "ciee",
        "source_id": source_id,
        "title": title,
        "company": item.get("nomeEmpresa") or "CIEE",
        "location": ", ".join(part for part in [local.get("cidade"), local.get("uf")] if part),
        "workplace": "presencial",
        "salary": f"R$ {salary}" if salary else "",
        "url": f"https://portal.ciee.org.br/quero-uma-vaga/?codigoVaga={source_id}",
        "schedule_start": (item.get("horarioEntrada") or "")[:5],
        "schedule_end": (item.get("horarioSaida") or "")[:5],
        "description": clip(
            " ".join(
                [
                    item.get("descricao") or "",
                    " ".join(item.get("atividades") or []),
                    f"Horário: {item.get('horarioEntrada') or ''} às {item.get('horarioSaida') or ''}",
                ]
            )
        ),
    }

from app.sources.http import get
from app.textutil import clip, strip_html


def search_solides(queries: list[str], location: str) -> list[dict]:
    jobs: dict[str, dict] = {}
    for query in queries[:4]:
        response = get(
            "https://vagas.solides.com.br/api/vacancies",
            params={"title": query, "page": 1},
            headers={"Accept": "application/json"},
        )
        for item in response.json().get("data") or []:
            if item.get("isHiddenJob"):
                continue
            source_id = str(item.get("id"))
            city = (item.get("city") or {}).get("name") or ""
            state = (item.get("state") or {}).get("code") or ""
            slug = item.get("slug")
            url = (
                f"https://{slug}.vagas.solides.com.br/vaga/{source_id}"
                if slug
                else f"https://vagas.solides.com.br/vaga/{source_id}"
            )
            salary = item.get("salary") or {}
            salary_label = ""
            if salary.get("initialRange") or salary.get("finalRange"):
                salary_label = f"R$ {salary.get('initialRange') or '?'} - {salary.get('finalRange') or '?'}"
            jobs[source_id] = {
                "source": "solides",
                "source_id": source_id,
                "title": (item.get("title") or "").strip(),
                "company": item.get("companyName") or "",
                "location": ", ".join(part for part in [city, state] if part),
                "workplace": "remoto" if item.get("homeOffice") else (item.get("jobType") or ""),
                "salary": salary_label,
                "url": url,
                "description": clip(strip_html(item.get("description"))),
            }
    return list(jobs.values())

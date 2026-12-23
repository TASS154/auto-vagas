from bs4 import BeautifulSoup

from app.sources.http import get
from app.textutil import clip, slugify


def search_vagascom(queries: list[str], location: str) -> list[dict]:
    jobs: dict[str, dict] = {}
    for query in queries[:3]:
        url = f"https://www.vagas.com.br/vagas-de-{slugify(query)}"
        response = get(url)
        soup = BeautifulSoup(response.text, "lxml")
        for card in soup.select("li.vaga"):
            link = card.select_one("a.link-detalhes-vaga")
            if not link:
                continue
            source_id = link.get("data-id-vaga") or ""
            company = card.select_one("span.emprVaga")
            loc = card.select_one("div.vaga-local, span.vaga-local")
            details = card.select_one("div.detalhes")
            href = link.get("href") or ""
            jobs[source_id] = {
                "source": "vagascom",
                "source_id": source_id,
                "title": link.get("title") or link.get_text(" ", strip=True),
                "company": company.get_text(" ", strip=True) if company else "",
                "location": loc.get_text(" ", strip=True) if loc else "",
                "workplace": "",
                "salary": "",
                "url": href if href.startswith("http") else f"https://www.vagas.com.br{href}",
                "description": clip(details.get_text(" ", strip=True) if details else ""),
            }
    return [job for job in jobs.values() if job["source_id"] and job["title"]]

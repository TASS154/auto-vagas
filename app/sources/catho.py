from bs4 import BeautifulSoup

from app.sources.http import get
from app.textutil import clip, slugify


def search_catho(queries: list[str], location: str) -> list[dict]:
    jobs: dict[str, dict] = {}
    for query in queries[:3]:
        url = f"https://www.catho.com.br/vagas/{slugify(query)}/"
        response = get(url)
        soup = BeautifulSoup(response.text, "lxml")
        for card in soup.select("li[data-offer-item]"):
            source_id = card.get("data-offer-item") or ""
            link = card.select_one("h2.title_offer a")
            company = card.select_one("p.mb-2 span")
            location_text = ""
            salary = ""
            for paragraph in card.select("article p"):
                text = paragraph.get_text(" ", strip=True)
                if "vaga" in text.lower():
                    location_text = text.split("-")[-1].strip()
                if "R$" in text or "A Combinar" in text:
                    salary = text
            href = link.get("href") if link else ""
            jobs[source_id] = {
                "source": "catho",
                "source_id": source_id,
                "title": link.get_text(" ", strip=True) if link else "",
                "company": company.get_text(" ", strip=True) if company else "",
                "location": location_text or location or "",
                "workplace": "",
                "salary": salary,
                "url": href if href.startswith("http") else f"https://www.catho.com.br{href}",
                "description": clip(link.get("title") if link else ""),
            }
    return [job for job in jobs.values() if job["source_id"] and job["title"]]

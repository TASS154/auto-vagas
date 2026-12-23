from bs4 import BeautifulSoup

from app.sources.http import get
from app.textutil import clip


def search_infojobs(queries: list[str], location: str) -> list[dict]:
    jobs: dict[str, dict] = {}
    for query in queries[:3]:
        response = get("https://www.infojobs.com.br/empregos.aspx", params={"palabra": query})
        soup = BeautifulSoup(response.text, "lxml")
        for card in soup.select("div.js_vacancyLoad"):
            source_id = card.get("data-id") or ""
            href = card.get("data-href") or ""
            title_el = card.select_one(".js_vacancyTitle")
            company_el = card.select_one("a[href*='empresa-']")
            location_el = None
            for block in card.select("div.mb-8"):
                text = block.get_text(" ", strip=True)
                if " - " in text and len(text) < 80:
                    location_el = text
                    break
            snippet = card.select_one("div.text-medium")
            jobs[source_id] = {
                "source": "infojobs",
                "source_id": source_id,
                "title": title_el.get_text(" ", strip=True) if title_el else "",
                "company": company_el.get_text(" ", strip=True) if company_el else "",
                "location": location_el or location or "",
                "workplace": "",
                "salary": "",
                "url": href if href.startswith("http") else f"https://www.infojobs.com.br{href}",
                "description": clip(snippet.get_text(" ", strip=True) if snippet else ""),
            }
    return [job for job in jobs.values() if job["source_id"] and job["title"]]

import time

from bs4 import BeautifulSoup

from app.sources.http import get
from app.textutil import clip


def search_linkedin(queries: list[str], location: str) -> list[dict]:
    jobs: dict[str, dict] = {}
    place = location or "Brazil"
    for query in queries[:3]:
        response = get(
            "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search",
            params={"keywords": query, "location": place, "start": 0},
        )
        soup = BeautifulSoup(response.text, "lxml")
        for card in soup.select("div.base-search-card"):
            urn = card.get("data-entity-urn") or ""
            source_id = urn.rsplit(":", 1)[-1]
            if not source_id:
                continue
            link = card.select_one("a.base-card__full-link")
            title = card.select_one("h3.base-search-card__title")
            company = card.select_one("h4.base-search-card__subtitle")
            loc = card.select_one("span.job-search-card__location")
            jobs[source_id] = {
                "source": "linkedin",
                "source_id": source_id,
                "title": title.get_text(" ", strip=True) if title else "",
                "company": company.get_text(" ", strip=True) if company else "",
                "location": loc.get_text(" ", strip=True) if loc else place,
                "workplace": "",
                "salary": "",
                "url": (link.get("href") if link else f"https://www.linkedin.com/jobs/view/{source_id}").split("?")[0],
                "description": clip(title.get_text(" ", strip=True) if title else ""),
            }
        time.sleep(1.2)
    return list(jobs.values())

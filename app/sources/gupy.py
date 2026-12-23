import re

from app.sources.http import get
from app.textutil import clip, strip_html


def _expand(queries: list[str]) -> list[str]:
    expanded: list[str] = []
    for query in queries:
        cleaned = re.sub(r"\b(junior|júnior|jr|pleno|senior|sênior|sr|sp)\b", " ", query, flags=re.I)
        cleaned = re.sub(r"[-_/]+", " ", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        for item in (query, cleaned):
            if item and item not in expanded:
                expanded.append(item)
    return expanded[:6]


def search_gupy(queries: list[str], location: str) -> list[dict]:
    jobs: dict[str, dict] = {}
    for query in _expand(queries):
        response = get(
            "https://portal.gupy.io/api/job-search/jobs",
            params={"jobName": query, "limit": 20, "offset": 0},
            headers={"Accept": "application/json"},
        )
        for item in response.json().get("data") or []:
            source_id = str(item.get("id"))
            city = item.get("city") or ""
            state = item.get("state") or ""
            location_label = ", ".join(part for part in [city, state] if part) or "Brasil"
            jobs[source_id] = {
                "source": "gupy",
                "source_id": source_id,
                "title": (item.get("name") or "").strip(),
                "company": item.get("careerPageName") or "Confidencial",
                "location": location_label,
                "workplace": item.get("workplaceType") or "",
                "salary": "",
                "url": item.get("jobUrl") or f"https://portal.gupy.io/job-search/term={query}",
                "description": clip(strip_html(item.get("description"))),
            }
    return list(jobs.values())

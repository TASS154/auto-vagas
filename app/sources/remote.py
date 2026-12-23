from app.sources.http import get
from app.textutil import clip, strip_html, tokenize


def search_remote(queries: list[str], location: str) -> list[dict]:
    wanted = set()
    for query in queries:
        wanted |= tokenize(query)
    jobs: dict[str, dict] = {}

    remoteok = get("https://remoteok.com/api", headers={"Accept": "application/json"})
    for item in remoteok.json():
        if not isinstance(item, dict) or not item.get("id"):
            continue
        blob = " ".join(
            [
                item.get("position") or "",
                item.get("company") or "",
                " ".join(item.get("tags") or []),
                item.get("description") or "",
            ]
        )
        if wanted and not (tokenize(blob) & wanted):
            continue
        source_id = f"remoteok-{item['id']}"
        jobs[source_id] = {
            "source": "remote",
            "source_id": source_id,
            "title": item.get("position") or "",
            "company": item.get("company") or "",
            "location": item.get("location") or "Remoto",
            "workplace": "remoto",
            "salary": item.get("salary") or "",
            "url": item.get("url") or f"https://remoteok.com/remote-jobs/{item['id']}",
            "description": clip(strip_html(item.get("description"))),
        }

    remotive = get(
        "https://remotive.com/api/remote-jobs",
        params={"search": queries[0] if queries else "developer"},
        headers={"Accept": "application/json"},
    )
    for item in remotive.json().get("jobs") or []:
        blob = " ".join([item.get("title") or "", item.get("category") or "", item.get("description") or ""])
        if wanted and not (tokenize(blob) & wanted):
            continue
        source_id = f"remotive-{item.get('id')}"
        jobs[source_id] = {
            "source": "remote",
            "source_id": source_id,
            "title": item.get("title") or "",
            "company": item.get("company_name") or "",
            "location": item.get("candidate_required_location") or "Remoto",
            "workplace": "remoto",
            "salary": item.get("salary") or "",
            "url": item.get("url") or "",
            "description": clip(strip_html(item.get("description"))),
        }
    return [job for job in jobs.values() if job["title"] and job["url"]]

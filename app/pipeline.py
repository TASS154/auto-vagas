from datetime import datetime, timezone
from threading import Lock, Thread

from app import db
from app.filters import apply_preferences
from app.matcher import extract_profile, job_type_queries, rank_jobs
from app.preferences import normalize
from app.sources import SOURCE_LABELS, SOURCES

_lock = Lock()
_running = False


def is_running() -> bool:
    return _running


def start_search() -> int:
    global _running
    with _lock:
        if _running:
            latest = db.latest_search()
            return int(latest["id"]) if latest else 0
        _running = True
    search_id = db.create_search()
    Thread(target=_run, args=(search_id,), daemon=True).start()
    return search_id


def _run(search_id: int) -> None:
    global _running
    sources_status: dict[str, dict] = {}
    try:
        profile_row = db.get_profile()
        if not profile_row:
            raise RuntimeError("Envie um currículo antes de buscar vagas.")
        db.update_search(search_id, message="Lendo o currículo com o Gemini")
        profile = extract_profile(profile_row["resume_text"])
        db.save_profile(profile_row["filename"], profile_row["resume_text"], profile)

        prefs = normalize(db.get_preferences())
        queries = profile.get("search_queries") or ["analista"]
        if prefs.get("job_type"):
            db.update_search(search_id, message="Entendendo o tipo de vaga")
            queries = job_type_queries(prefs["job_type"], profile) or queries
            profile = {**profile, "search_queries": queries}
        location = prefs.get("location") or profile.get("location") or "Brasil"
        collected: list[dict] = []

        for key, searcher in SOURCES.items():
            label = SOURCE_LABELS[key]
            db.update_search(search_id, message=f"Buscando vagas em {label}")
            try:
                found = searcher(queries, location)
                sources_status[key] = {"ok": True, "count": len(found), "label": label}
                collected.extend(found)
            except Exception as exc:  # noqa: BLE001
                sources_status[key] = {"ok": False, "count": 0, "label": label, "error": str(exc)}
            db.update_search(search_id, sources_json=__import__("json").dumps(sources_status, ensure_ascii=False))

        unique = {}
        for job in collected:
            unique[(job["source"], job["source_id"])] = job
        jobs = apply_preferences(list(unique.values()), prefs)
        db.update_search(search_id, message=f"Ranqueando {len(jobs)} vagas após filtros")
        ranked = rank_jobs(profile, jobs, prefs)
        db.upsert_jobs(search_id, ranked)
        db.update_search(
            search_id,
            status="ok",
            message=f"{len(ranked)} vagas ranqueadas",
            sources_json=__import__("json").dumps(sources_status, ensure_ascii=False),
            finished_at=datetime.now(timezone.utc).isoformat(),
        )
    except Exception as exc:  # noqa: BLE001
        db.update_search(
            search_id,
            status="erro",
            message=str(exc),
            sources_json=__import__("json").dumps(sources_status, ensure_ascii=False),
            finished_at=datetime.now(timezone.utc).isoformat(),
        )
    finally:
        _running = False

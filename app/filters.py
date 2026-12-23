import re
from typing import Any

from app.textutil import tokenize

STATE_CODES = {
    "ac", "al", "ap", "am", "ba", "ce", "df", "es", "go", "ma", "mt", "ms",
    "mg", "pa", "pb", "pr", "pe", "pi", "rj", "rn", "rs", "ro", "rr", "sc",
    "sp", "se", "to",
}
GENERIC_LOCATION = {"brasil", "brazil", "remoto", "remote", "anywhere", "latam"}
WORKPLACE_HINTS = {
    "remoto": ("remoto", "remote", "home office", "homeoffice", "100% remoto", "anywhere"),
    "hibrido": ("hibrido", "híbrido", "hybrid"),
    "presencial": ("presencial", "on-site", "onsite", "no escritorio", "no escritório"),
}
CONTRACT_HINTS = {
    "clt": ("clt", "efetivo", "carteira assinada"),
    "pj": ("pj", "pessoa juridica", "pessoa jurídica", "pj "),
    "estagio": ("estagio", "estágio", "internship"),
    "aprendiz": ("aprendiz", "jovem aprendiz"),
}
SENIORITY_HINTS = {
    "estagio": ("estagio", "estágio", "intern"),
    "junior": ("junior", "júnior", " jr", "jr "),
    "pleno": ("pleno", "pl "),
    "senior": ("senior", "sênior", " sr", "especialista"),
}


def enrich_job(job: dict[str, Any]) -> dict[str, Any]:
    item = dict(job)
    blob = _blob(item)
    item["workplace"] = _normalize_workplace(item.get("workplace") or "") or _detect(blob, WORKPLACE_HINTS)
    item["contract"] = item.get("contract") or _detect(blob, CONTRACT_HINTS)
    start, end, hours = _schedule(item)
    item["schedule_start"] = start
    item["schedule_end"] = end
    item["hours_per_day"] = hours
    item["seniority"] = item.get("seniority") or _detect(blob, SENIORITY_HINTS)
    return item


def apply_preferences(jobs: list[dict[str, Any]], prefs: dict[str, Any]) -> list[dict[str, Any]]:
    kept = []
    for job in jobs:
        item = enrich_job(job)
        if _matches(item, prefs):
            kept.append(item)
    return kept


def _matches(job: dict[str, Any], prefs: dict[str, Any]) -> bool:
    blob = _blob(job)
    location = (prefs.get("location") or "").strip().lower()
    workplace = job.get("workplace") or ""
    allowed = set(prefs.get("workplaces") or [])

    if workplace and allowed and workplace not in allowed:
        return False

    if location and workplace != "remoto" and not _location_ok(job, location):
        return False

    if prefs.get("seniority") and job.get("seniority") and job["seniority"] != prefs["seniority"]:
        if not (prefs["seniority"] == "junior" and job["seniority"] in {"junior", "estagio"}):
            return False

    contracts = set(prefs.get("contracts") or [])
    if contracts and job.get("contract") and job["contract"] not in contracts:
        return False

    include = [part.strip() for part in (prefs.get("include_keywords") or "").split(",") if part.strip()]
    if include and not any(token in blob for token in include):
        return False
    exclude = [part.strip() for part in (prefs.get("exclude_keywords") or "").split(",") if part.strip()]
    if any(token in blob for token in exclude):
        return False

    min_salary = prefs.get("min_salary")
    salary_value = _salary_number(job.get("salary") or "")
    if min_salary and salary_value and salary_value < min_salary:
        return False

    return _schedule_ok(job, prefs)


def _schedule_ok(job: dict[str, Any], prefs: dict[str, Any]) -> bool:
    wanted_start = _minutes(prefs.get("start_time"))
    wanted_end = _minutes(prefs.get("end_time"))
    wanted_hours = prefs.get("hours_per_day")
    start = _minutes(job.get("schedule_start"))
    end = _minutes(job.get("schedule_end"))
    hours = job.get("hours_per_day")

    unknown = start is None and end is None and not hours
    if unknown:
        return bool(prefs.get("keep_unknown_schedule", True))

    if wanted_start is not None and start is not None and start < wanted_start - 15:
        return False
    if wanted_end is not None and end is not None and end > wanted_end + 15:
        return False
    # 09:00-18:00 costuma incluir almoço; a carga diária só corta quando o anúncio informa as horas.
    if wanted_hours and hours and (start is None or end is None) and hours > float(wanted_hours) + 0.5:
        return False
    return True


def _schedule(job: dict[str, Any]) -> tuple[str, str, float | None]:
    start = (job.get("schedule_start") or "")[:5]
    end = (job.get("schedule_end") or "")[:5]
    hours = job.get("hours_per_day")
    blob = _blob(job)
    if not start or not end:
        match = re.search(r"(\d{1,2})[:h](\d{2})?\s*(?:às|as|-|a)\s*(\d{1,2})[:h](\d{2})?", blob)
        if match:
            start = f"{int(match.group(1)):02d}:{int(match.group(2) or 0):02d}"
            end = f"{int(match.group(3)):02d}:{int(match.group(4) or 0):02d}"
    if not hours and start and end and _minutes(start) is not None and _minutes(end) is not None:
        hours = max((_minutes(end) - _minutes(start)) / 60, 0)
    if not hours:
        match = re.search(r"(\d{1,2}(?:[.,]\d)?)\s*(?:h|horas)\s*(?:diarias|diárias|/dia|por dia)", blob)
        if match:
            hours = float(match.group(1).replace(",", "."))
    return start, end, hours


def _location_ok(job: dict[str, Any], wanted: str) -> bool:
    job_location = (job.get("location") or "").strip()
    if not job_location:
        return True
    job_lower = job_location.lower()
    if any(token in job_lower for token in ("remoto", "remote", "home office", "homeoffice")):
        return True
    wanted_tokens = tokenize(wanted)
    job_tokens = tokenize(job_location)
    wanted_cities = wanted_tokens - STATE_CODES - GENERIC_LOCATION
    job_cities = job_tokens - STATE_CODES - GENERIC_LOCATION
    if wanted_cities and job_cities:
        return bool(wanted_cities & job_cities)
    wanted_states = wanted_tokens & STATE_CODES
    job_states = job_tokens & STATE_CODES
    if wanted_states and job_states:
        return bool(wanted_states & job_states)
    if job_tokens & GENERIC_LOCATION:
        return True
    return not wanted_cities or not job_cities


def _normalize_workplace(value: str) -> str:
    text = (value or "").strip().lower()
    mapping = {
        "remote": "remoto",
        "remoto": "remoto",
        "home office": "remoto",
        "hybrid": "hibrido",
        "hibrido": "hibrido",
        "híbrido": "hibrido",
        "onsite": "presencial",
        "on-site": "presencial",
        "presencial": "presencial",
    }
    return mapping.get(text, "")


def _detect(blob: str, groups: dict[str, tuple[str, ...]]) -> str:
    for name, hints in groups.items():
        for hint in hints:
            pattern = rf"(?<!\w){re.escape(hint.strip())}(?!\w)"
            if re.search(pattern, blob):
                return name
    return ""


def _blob(job: dict[str, Any]) -> str:
    return " ".join(
        [
            job.get("title") or "",
            job.get("company") or "",
            job.get("location") or "",
            job.get("workplace") or "",
            job.get("description") or "",
        ]
    ).lower()


def _minutes(value: str | None) -> int | None:
    if not value or ":" not in str(value):
        return None
    try:
        hour, minute = str(value).split(":")[:2]
        return int(hour) * 60 + int(minute)
    except ValueError:
        return None


def _salary_number(value: str) -> float | None:
    digits = re.findall(r"\d+[\d\.]*", value.replace(".", "").replace(",", "."))
    if not digits:
        return None
    try:
        return float(digits[0])
    except ValueError:
        return None

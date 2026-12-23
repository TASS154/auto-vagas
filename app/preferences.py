from typing import Any

DEFAULT_PREFERENCES: dict[str, Any] = {
    "job_type": "",
    "location": "",
    "workplaces": ["remoto", "hibrido", "presencial"],
    "start_time": "09:00",
    "end_time": "18:00",
    "hours_per_day": 8,
    "contracts": [],
    "min_salary": None,
    "include_keywords": "",
    "exclude_keywords": "",
    "keep_unknown_schedule": True,
}


def normalize(raw: dict[str, Any] | None) -> dict[str, Any]:
    data = dict(DEFAULT_PREFERENCES)
    if raw:
        data.update({key: raw[key] for key in DEFAULT_PREFERENCES if key in raw})
    workplaces = data.get("workplaces") or []
    if isinstance(workplaces, str):
        workplaces = [workplaces]
    data["workplaces"] = [item for item in workplaces if item in {"remoto", "hibrido", "presencial"}]
    if not data["workplaces"]:
        data["workplaces"] = list(DEFAULT_PREFERENCES["workplaces"])
    contracts = data.get("contracts") or []
    if isinstance(contracts, str):
        contracts = [contracts]
    data["contracts"] = [item for item in contracts if item in {"clt", "pj", "estagio", "aprendiz"}]
    try:
        data["hours_per_day"] = float(data.get("hours_per_day") or 0) or None
    except (TypeError, ValueError):
        data["hours_per_day"] = None
    salary = data.get("min_salary")
    try:
        data["min_salary"] = float(salary) if salary not in (None, "") else None
    except (TypeError, ValueError):
        data["min_salary"] = None
    data["keep_unknown_schedule"] = bool(data.get("keep_unknown_schedule", True))
    data["location"] = str(data.get("location") or "").strip()
    data["start_time"] = str(data.get("start_time") or "").strip()
    data["end_time"] = str(data.get("end_time") or "").strip()
    data["job_type"] = str(data.get("job_type") or "").strip()[:120]
    data["include_keywords"] = str(data.get("include_keywords") or "").strip()
    data["exclude_keywords"] = str(data.get("exclude_keywords") or "").strip()
    return data

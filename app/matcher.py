from typing import Any

import re

from app.gemini_client import GeminiError, configured, generate_json, generate_text
from app.textutil import tokenize


def without_contacts(text: str) -> str:
    cleaned = re.sub(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", "[contato]", text or "", flags=re.I)
    cleaned = re.sub(r"https?://\S+", "[link]", cleaned, flags=re.I)
    cleaned = re.sub(r"(?:\+?\d[\d\s().-]{7,}\d)", "[contato]", cleaned)
    return cleaned


def fallback_profile(resume_text: str) -> dict[str, Any]:
    resume_text = without_contacts(resume_text)
    lines = [line.strip() for line in resume_text.splitlines() if line.strip()]
    headline = lines[0][:80] if lines else "Profissional"
    tokens = list(tokenize(resume_text))
    skills = tokens[:18]
    queries = []
    for line in lines[:12]:
        if 8 <= len(line) <= 60:
            queries.append(line)
        if len(queries) >= 4:
            break
    if not queries:
        queries = [headline]
    return {
        "name": headline,
        "headline": headline,
        "location": "Brasil",
        "seniority": "",
        "skills": skills,
        "roles": queries,
        "search_queries": queries[:4],
        "summary": resume_text[:600],
    }


def extract_profile(resume_text: str) -> dict[str, Any]:
    resume_text = without_contacts(resume_text)
    if not configured():
        return fallback_profile(resume_text)
    prompt = f"""
Você analisa currículos para busca de emprego no Brasil.
Extraia um JSON com:
- name: nome da pessoa
- headline: título profissional curto
- location: cidade/estado ou "Brasil" ou "Remoto"
- seniority: junior, pleno, senior, estagio, aprendiz ou outro
- skills: lista de até 20 competências
- roles: lista de até 6 cargos-alvo
- search_queries: lista de 3 a 5 termos curtos de busca em português, bons para sites de vagas
- summary: resumo de 4 linhas do perfil

Currículo:
{resume_text[:12000]}
"""
    try:
        data = generate_json(prompt)
    except GeminiError:
        return fallback_profile(resume_text)
    queries = [q.strip() for q in data.get("search_queries") or data.get("roles") or [] if str(q).strip()]
    if not queries:
        queries = fallback_profile(resume_text)["search_queries"]
    data["search_queries"] = queries[:5]
    data.setdefault("location", "Brasil")
    data.setdefault("skills", [])
    data.setdefault("roles", queries)
    return data


def job_type_queries(job_type: str, profile: dict[str, Any]) -> list[str]:
    """Transforma o que a pessoa digitou em termos de busca para os sites de vagas."""
    typed = [re.sub(r"\((?:a|as|o|os)\)", "", part, flags=re.I).strip() for part in re.split(r"[,;/]", job_type)]
    typed = [part for part in typed if part]
    if not typed or not configured():
        return typed[:5]
    prompt = f"""
A pessoa procura vagas deste tipo no Brasil: {job_type!r}
Devolva JSON {{"search_queries": [...]}} com 3 a 5 termos curtos de busca em português,
bons para sites de vagas. Todos precisam ser desse tipo de vaga, incluindo nomes de cargo equivalentes.
Comece pelo que a pessoa escreveu. Considere o nível da pessoa: {profile.get("seniority") or "não informado"}.
"""
    try:
        data = generate_json(prompt)
        queries = [str(q).strip() for q in data.get("search_queries") or [] if str(q).strip()]
    except (GeminiError, ValueError, AttributeError):
        queries = []
    return (queries or typed)[:5]


def local_score(profile: dict[str, Any], job: dict[str, Any]) -> int:
    profile_tokens = tokenize(
        " ".join(
            [
                profile.get("headline") or "",
                " ".join(profile.get("skills") or []),
                " ".join(profile.get("roles") or []),
                " ".join(profile.get("search_queries") or []),
            ]
        )
    )
    job_tokens = tokenize(" ".join([job.get("title") or "", job.get("description") or "", job.get("company") or ""]))
    if not profile_tokens or not job_tokens:
        return 20
    overlap = profile_tokens & job_tokens
    title_bonus = 12 if tokenize(job.get("title") or "") & profile_tokens else 0
    score = int(min(92, 18 + (len(overlap) * 7) + title_bonus))
    return score


def rank_jobs(profile: dict[str, Any], jobs: list[dict[str, Any]], prefs: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    prelim = []
    job_type = (prefs or {}).get("job_type") or ""
    scoring_profile = profile
    if job_type:
        # O tipo de vaga pedido pesa mais que o cargo do currículo na pré-seleção.
        wanted = profile.get("search_queries") or [job_type]
        scoring_profile = {"headline": job_type, "roles": wanted, "search_queries": wanted}
    for job in jobs:
        item = dict(job)
        item["score"] = local_score(scoring_profile, job)
        item["reasons"] = ["Compatibilidade inicial por palavras-chave do currículo."]
        item["gaps"] = []
        prelim.append(item)
    prelim.sort(key=lambda item: item["score"], reverse=True)
    shortlist = prelim[:28]
    if not configured() or not shortlist:
        return shortlist

    compact_jobs = [
        {
            "id": f"{job['source']}:{job['source_id']}",
            "title": job["title"],
            "company": job.get("company"),
            "location": job.get("location"),
            "workplace": job.get("workplace"),
            "schedule": f"{job.get('schedule_start') or '?'} - {job.get('schedule_end') or '?'}",
            "hours_per_day": job.get("hours_per_day"),
            "description": (job.get("description") or "")[:700],
        }
        for job in shortlist
    ]
    safe_profile = dict(profile)
    if safe_profile.get("summary"):
        safe_profile["summary"] = without_contacts(str(safe_profile["summary"]))
    prompt = f"""
Você é um recrutador. Compare o perfil com as vagas e devolva JSON:
{{
  "rankings": [
    {{
      "id": "fonte:id",
      "score": 0-100,
      "reasons": ["motivo curto", "outro motivo"],
      "gaps": ["lacuna se houver"]
    }}
  ]
}}
Seja rigoroso. Score alto só quando a vaga combina de verdade com o currículo.
Se as preferências trouxerem job_type, a pessoa quer esse tipo de vaga: isso vale mais que a área do
currículo. Vaga de outro tipo recebe score baixo.
Perfil:
{safe_profile}

Preferências:
{prefs or {}}

Vagas:
{compact_jobs}
"""
    try:
        ranked = generate_json(prompt)
    except GeminiError:
        return shortlist

    by_id = {f"{job['source']}:{job['source_id']}": job for job in shortlist}
    ordered = []
    seen = set()
    for row in ranked.get("rankings") or []:
        job = by_id.get(row.get("id"))
        if not job:
            continue
        job["score"] = int(row.get("score") or job["score"])
        job["reasons"] = row.get("reasons") or job["reasons"]
        job["gaps"] = row.get("gaps") or []
        ordered.append(job)
        seen.add(row.get("id"))
    for job in shortlist:
        key = f"{job['source']}:{job['source_id']}"
        if key not in seen:
            ordered.append(job)
    ordered.sort(key=lambda item: item.get("score") or 0, reverse=True)
    return ordered


def write_cover_letter(profile: dict[str, Any], resume_text: str, job: dict[str, Any]) -> str:
    if not configured():
        return (
            f"Olá, tenho interesse na vaga {job['title']} na {job.get('company') or 'empresa'}. "
            f"Meu perfil: {profile.get('headline') or ''}."
        )
    safe_resume = without_contacts(resume_text)
    safe_profile = dict(profile)
    if safe_profile.get("summary"):
        safe_profile["summary"] = without_contacts(str(safe_profile["summary"]))
    prompt = f"""
Escreva uma carta de apresentação curta, em português do Brasil, para candidatura.
Tom profissional e direto. Sem inventar experiências que não estejam no currículo.
Máximo 180 palavras.

Perfil: {safe_profile}
Currículo:
{safe_resume[:8000]}

Vaga:
Título: {job.get('title')}
Empresa: {job.get('company')}
Local: {job.get('location')}
Descrição: {(job.get('description') or '')[:2000]}
"""
    try:
        return generate_text(prompt)
    except GeminiError:
        return (
            f"Olá, tenho interesse na vaga {job['title']} na {job.get('company') or 'empresa'}. "
            f"Meu perfil: {profile.get('headline') or ''}."
        )

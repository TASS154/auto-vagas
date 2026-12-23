from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app import db, gate
from app.access import limit, require_session
from app.config import ROOT, upload_dir
from app.gemini_client import configured
from app.matcher import write_cover_letter
from app.pipeline import is_running, start_search
from app.preferences import normalize
from app.resume import extract_text
from app.sources import SOURCE_LABELS


class PreferencesIn(BaseModel):
    location: str = ""
    workplaces: list[str] = ["remoto", "hibrido", "presencial"]
    start_time: str = "09:00"
    end_time: str = "18:00"
    hours_per_day: float | None = 8
    seniority: str = ""
    contracts: list[str] = []
    min_salary: float | None = None
    include_keywords: str = ""
    exclude_keywords: str = ""
    keep_unknown_schedule: bool = True

app = FastAPI(title="Vagas Auto")
app.mount("/static", StaticFiles(directory=ROOT / "web" / "static"), name="static")

MAX_RESUME_BYTES = 5 * 1024 * 1024
LOGIN_PAGE = ROOT / "web" / "templates" / "login.html"
APP_PAGE = ROOT / "web" / "templates" / "index.html"


@app.middleware("http")
async def reject_cross_site_writes(request: Request, call_next):
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        site = request.headers.get("sec-fetch-site")
        if site:
            if site not in {"same-origin", "none"}:
                return JSONResponse({"detail": "Origem não permitida."}, status_code=403)
        else:
            origin = request.headers.get("origin")
            if not origin or origin == "null":
                return JSONResponse({"detail": "Origem não permitida."}, status_code=403)
    return await call_next(request)


@app.on_event("startup")
def startup() -> None:
    try:
        db.init_db()
    except Exception:
        # A página inicial precisa abrir mesmo se o banco ainda não estiver disponível.
        return


@app.get("/og.jpg")
def link_preview() -> FileResponse:
    return FileResponse(ROOT / "web" / "static" / "og.jpg", media_type="image/jpeg")


@app.get("/")
def index(request: Request):
    try:
        signed_in = gate.session_valid(request)
    except Exception:
        signed_in = False
    if not signed_in:
        return _login_page()
    return FileResponse(APP_PAGE, headers={"Cache-Control": "private, no-store"})


@app.post("/login")
def login(password: str = Form("")):
    limit("login", max_calls=8, window_seconds=900)
    if not gate.password_ready():
        return _login_page("A senha ainda não foi configurada.", status_code=503)
    if not gate.password_matches(password):
        return _login_page("Senha incorreta.", status_code=401)
    try:
        db.ensure_ready()
        token = gate.open_session()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(503, "O banco de dados ainda não está disponível.") from exc
    response = RedirectResponse("/", status_code=303)
    gate.set_session_cookie(response, token)
    return response


@app.post("/logout")
def logout(request: Request):
    try:
        gate.close_session(request)
    except Exception:
        pass
    response = RedirectResponse("/", status_code=303)
    gate.clear_session_cookie(response)
    return response


def _login_page(error: str = "", status_code: int = 200) -> HTMLResponse:
    html = LOGIN_PAGE.read_text(encoding="utf-8")
    message = f'<p class="login-error">{_escape(error)}</p>' if error else ""
    return HTMLResponse(
        html.replace("<!--ERROR-->", message),
        status_code=status_code,
        headers={"Cache-Control": "no-store"},
    )


def _escape(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _ready() -> None:
    try:
        db.ensure_ready()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(503, "O banco de dados ainda não está disponível.") from exc


@app.get("/api/state")
def state(request: Request) -> dict:
    require_session(request)
    _ready()
    profile = db.get_profile()
    search = db.latest_search()
    jobs = db.list_jobs()
    return {
        "gemini": configured(),
        "running": is_running(),
        "profile": None
        if not profile
        else {
            "filename": profile["filename"],
            "updated_at": profile["updated_at"],
            "profile": profile["profile"],
        },
        "search": search,
        "preferences": normalize(db.get_preferences()),
        "jobs": jobs,
        "sources": SOURCE_LABELS,
        "counts": {
            "total": len(jobs),
            "nova": sum(1 for job in jobs if job["status"] == "nova"),
            "pronta": sum(1 for job in jobs if job["status"] == "pronta"),
            "candidatado": sum(1 for job in jobs if job["status"] == "candidatado"),
            "ignorada": sum(1 for job in jobs if job["status"] == "ignorada"),
        },
    }


@app.post("/api/resume")
async def upload_resume(request: Request, file: UploadFile = File(...)) -> dict:
    require_session(request)
    _ready()
    suffix = Path(file.filename or "curriculo.txt").suffix.lower()
    if suffix not in {".pdf", ".docx", ".txt", ".md"}:
        raise HTTPException(400, "Envie PDF, DOCX ou TXT.")
    payload = await file.read()
    if len(payload) > MAX_RESUME_BYTES:
        raise HTTPException(400, "O currículo precisa ter até 5 MB.")
    dest = upload_dir() / f"curriculo{suffix}"
    dest.write_bytes(payload)
    try:
        text = extract_text(dest)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    db.save_profile(file.filename or dest.name, text, {})
    return {"ok": True, "filename": file.filename, "chars": len(text)}


@app.post("/api/preferences")
def save_preferences(request: Request, payload: PreferencesIn) -> dict:
    require_session(request)
    _ready()
    prefs = normalize(payload.model_dump())
    db.save_preferences(prefs)
    return {"ok": True, "preferences": prefs}


@app.post("/api/search")
def search(request: Request) -> dict:
    require_session(request)
    limit("search", max_calls=4, window_seconds=3600)
    _ready()
    if not db.get_profile():
        raise HTTPException(400, "Envie um currículo primeiro.")
    search_id = start_search()
    return {"ok": True, "search_id": search_id}


@app.post("/api/jobs/{job_id}/prepare")
def prepare(job_id: int, request: Request) -> dict:
    require_session(request)
    limit("prepare", max_calls=12, window_seconds=3600)
    _ready()
    job = db.get_job(job_id)
    profile = db.get_profile()
    if not job or not profile:
        raise HTTPException(404, "Vaga ou currículo não encontrado.")
    letter = write_cover_letter(profile.get("profile") or {}, profile["resume_text"], job)
    db.update_job(job_id, cover_letter=letter, status="pronta")
    return {"ok": True, "cover_letter": letter, "url": job["url"]}


@app.post("/api/jobs/{job_id}/applied")
def mark_applied(job_id: int, request: Request) -> dict:
    require_session(request)
    _ready()
    if not db.get_job(job_id):
        raise HTTPException(404, "Vaga não encontrada.")
    db.update_job(job_id, status="candidatado")
    return {"ok": True}


@app.post("/api/jobs/{job_id}/ignore")
def ignore(job_id: int, request: Request) -> dict:
    require_session(request)
    _ready()
    if not db.get_job(job_id):
        raise HTTPException(404, "Vaga não encontrada.")
    db.update_job(job_id, status="ignorada")
    return {"ok": True}

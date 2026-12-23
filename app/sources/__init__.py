from app.sources.catho import search_catho
from app.sources.ciee import search_ciee
from app.sources.gupy import search_gupy
from app.sources.infojobs import search_infojobs
from app.sources.linkedin import search_linkedin
from app.sources.remote import search_remote
from app.sources.solides import search_solides
from app.sources.vagascom import search_vagascom

SOURCES = {
    "gupy": search_gupy,
    "linkedin": search_linkedin,
    "infojobs": search_infojobs,
    "catho": search_catho,
    "vagascom": search_vagascom,
    "ciee": search_ciee,
    "solides": search_solides,
    "remote": search_remote,
}

SOURCE_LABELS = {
    "gupy": "Gupy",
    "linkedin": "LinkedIn",
    "infojobs": "InfoJobs",
    "catho": "Catho",
    "vagascom": "Vagas.com",
    "ciee": "CIEE",
    "solides": "Sólides",
    "remote": "Remotas",
}

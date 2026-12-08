"""
Point d'entrée de l'API SanteOptim-TTA.
Lancement (depuis le dossier backend) :  uvicorn main:app --reload --port 8000
Documentation automatique : http://localhost:8000/docs
"""
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from routes.api import router
from routes.experimental import router as experimental_router
from routes.v3 import router as v3_router
from routes.twin import router as twin_router
from routes.joint import router as joint_router
from services.data_loader import DataValidationError

app = FastAPI(
    title="SanteOptim-TTA API",
    description="Aide à la décision pour l'implantation de sites sanitaires (MCLP). "
                "PROTOTYPE : toutes les données de simulation sont SYNTHÉTIQUES.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):517[0-9]",
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.exception_handler(DataValidationError)
def data_error(_: Request, exc: DataValidationError):
    return JSONResponse(status_code=500, content={"detail": f"Données incohérentes : {exc}"})


@app.exception_handler(Exception)
def unexpected_error(_: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"detail": f"Erreur interne : {type(exc).__name__}"})


app.include_router(router)
app.include_router(experimental_router)
app.include_router(v3_router)
app.include_router(twin_router)
app.include_router(joint_router)


@app.get("/")
def root():
    return {"message": "SanteOptim-TTA API — voir /docs"}

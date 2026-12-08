@echo off
REM Lance l'API FastAPI SanteOptim-TTA sur http://localhost:8000 (docs : /docs)
cd /d %~dp0backend
if not exist .venv (
  echo Creation de l'environnement virtuel Python...
  python -m venv .venv
  call .venv\Scripts\activate.bat
  python -m pip install --upgrade pip
  pip install -r requirements.txt
) else (
  call .venv\Scripts\activate.bat
)
uvicorn main:app --reload --port 8000

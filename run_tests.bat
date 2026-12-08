@echo off
REM Lance les tests du backend (modele MCLP, indicateurs, API)
cd /d %~dp0backend
call .venv\Scripts\activate.bat
python -m pytest -v
pause

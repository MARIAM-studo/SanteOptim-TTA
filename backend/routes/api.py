"""Routes REST de SanteOptim-TTA. Chaque route appelle les services Python (aucune valeur codée en dur)."""
from fastapi import APIRouter, HTTPException

from models.schemas import CompareRequest, OptimizeRequest
from services.data_loader import load_all, load_real_context
from services.indicators import dashboard_summary, priority_ranking
from services.optimizer import OptimizationError, solve_capacitated_mclp, solve_mclp
from services.scenarios import compare_scenarios, scenario_params, sensitivity
from services.statistics import statistics_summary

router = APIRouter(prefix="/api")


@router.get("/health")
def health():
    z, s, d, sc = load_all()
    return {"status": "ok", "zones": len(z), "sites": len(s), "scenarios": len(sc),
            "data_status": "reel_et_hypotheses"}


@router.get("/zones")
def zones():
    z, s, d, _ = load_all()
    df = priority_ranking(z, d, s)
    return {"data_status": "reel_et_hypotheses", "zones": df.to_dict(orient="records")}


@router.get("/sites")
def sites():
    _, s, _, _ = load_all()
    return {"data_status": "reel_et_hypotheses", "sites": s.to_dict(orient="records")}


@router.get("/dashboard")
def dashboard(seuil_minutes: float = 20):
    if seuil_minutes <= 0:
        raise HTTPException(422, "Le seuil doit être strictement positif.")
    z, s, d, _ = load_all()
    out = dashboard_summary(z, s, d, seuil_minutes)
    out["contexte_reel"] = load_real_context()
    return out


@router.get("/scenarios")
def scenarios():
    *_, sc = load_all()
    return {"data_status": "hypotheses_de_demonstration", "scenarios": sc.to_dict(orient="records")}


@router.post("/optimize")
def optimize(req: OptimizeRequest):
    z, s, d, sc = load_all()
    params = {"budget": None, "max_sites": None, "threshold": None, "include_existing": req.inclure_existants}
    if req.scenario_id:
        try:
            params = scenario_params(sc, req.scenario_id)
        except KeyError as e:
            raise HTTPException(404, str(e).strip("'"))
    if req.budget_mmad is not None: params["budget"] = req.budget_mmad
    if req.max_sites is not None: params["max_sites"] = req.max_sites
    if req.seuil_minutes is not None: params["threshold"] = req.seuil_minutes
    params["include_existing"] = req.inclure_existants
    missing = [k for k in ("budget", "max_sites", "threshold") if params[k] is None]
    if missing:
        raise HTTPException(422, f"Paramètres manquants : {missing}. Fournir scenario_id ou budget_mmad, max_sites et seuil_minutes.")
    unknown = set(req.sites_exclus) - set(s["site_id"])
    if unknown:
        raise HTTPException(422, f"Sites exclus inconnus : {sorted(unknown)}")
    solver = solve_capacitated_mclp if req.capacitaire else solve_mclp
    try:
        return solver(z, s, d, params["budget"], params["max_sites"], params["threshold"],
                      include_existing=params["include_existing"], ponderation=req.ponderation,
                      excluded_sites=req.sites_exclus)
    except OptimizationError as e:
        raise HTTPException(422, str(e))


@router.post("/compare-scenarios")
def compare(req: CompareRequest):
    z, s, d, sc = load_all()
    ids = req.scenario_ids or sc["scenario_id"].tolist()
    unknown = set(ids) - set(sc["scenario_id"])
    if unknown:
        raise HTTPException(404, f"Scénarios inconnus : {sorted(unknown)}")
    try:
        res = compare_scenarios(z, s, d, sc, ids, ponderation=req.ponderation, capacitaire=req.capacitaire)
    except OptimizationError as e:
        raise HTTPException(422, str(e))
    p = scenario_params(sc, ids[min(1, len(ids) - 1)])
    res["sensibilite"] = sensitivity(z, s, d, p["budget"], p["max_sites"])
    res["sensibilite"]["reference"] = ids[min(1, len(ids) - 1)]
    return res


_STATS_CACHE: dict = {}


@router.get("/statistics")
def statistics(seuil_minutes: float = 20, tirages: int = 500):
    """Analyse statistique : descriptives, corrélations, robustesse de l'indice, incertitude des temps (Monte Carlo)."""
    if seuil_minutes <= 0 or not (50 <= tirages <= 5000):
        raise HTTPException(422, "seuil_minutes > 0 et 50 <= tirages <= 5000 requis.")
    key = (seuil_minutes, tirages)
    if key not in _STATS_CACHE:
        z, s, d, sc = load_all()
        existing = s.loc[s.statut == "existant", "site_id"].tolist()
        cmp = compare_scenarios(z, s, d, sc.assign(seuil_minutes=seuil_minutes))
        sets = {"Actuel": existing, **{r["scenario_id"]: existing + r["sites_selectionnes"] for r in cmp["comparaison"]}}
        _STATS_CACHE[key] = statistics_summary(z, s, d, sets, seuil_minutes, n_draws=tirages)
    return _STATS_CACHE[key]

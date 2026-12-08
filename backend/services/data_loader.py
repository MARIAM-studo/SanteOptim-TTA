"""Chargement et validation des fichiers CSV (zones, sites, distances, scénarios)."""
from functools import lru_cache
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "processed"
EXTERNAL_DIR = Path(__file__).resolve().parents[2] / "data" / "external"

REQUIRED = {
    "zones": ["zone_id", "zone_name", "zone_type", "population", "ivs_demo", "demande_simulee", "x_km", "y_km"],
    "sites": ["site_id", "site_name", "statut", "type_site", "capacite_annuelle", "cout_installation_mmad", "x_km", "y_km"],
    "distances": ["zone_id", "site_id", "distance_km", "temps_min"],
    "scenarios": ["scenario_id", "nom", "budget_mmad", "max_sites", "seuil_minutes", "inclure_existants"],
}


class DataValidationError(ValueError):
    """Erreur levée lorsque les données sont incohérentes."""


def validate(zones: pd.DataFrame, sites: pd.DataFrame, distances: pd.DataFrame) -> None:
    """Contrôles de cohérence. Lève DataValidationError avec un message explicite."""
    for name, df in (("zones", zones), ("sites", sites), ("distances", distances)):
        missing = [c for c in REQUIRED[name] if c not in df.columns]
        if missing:
            raise DataValidationError(f"{name}.csv : colonnes manquantes {missing}")
        if df[REQUIRED[name]].isna().any().any():
            raise DataValidationError(f"{name}.csv : valeurs manquantes dans les colonnes obligatoires")
    if zones["zone_id"].duplicated().any():
        raise DataValidationError("zones.csv : identifiants zone_id dupliqués")
    if sites["site_id"].duplicated().any():
        raise DataValidationError("sites.csv : identifiants site_id dupliqués")
    if (zones["population"] < 0).any() or (zones["demande_simulee"] < 0).any():
        raise DataValidationError("zones.csv : population ou demande négative")
    if not zones["ivs_demo"].between(0, 1).all():
        raise DataValidationError("zones.csv : ivs_demo doit être compris entre 0 et 1")
    if (sites["cout_installation_mmad"] < 0).any() or (sites["capacite_annuelle"] < 0).any():
        raise DataValidationError("sites.csv : coût ou capacité négatif")
    if not set(sites["statut"]).issubset({"existant", "candidat"}):
        raise DataValidationError("sites.csv : statut doit valoir 'existant' ou 'candidat'")
    if (distances["temps_min"] < 0).any() or (distances["distance_km"] < 0).any():
        raise DataValidationError("distances.csv : distance ou temps négatif")
    unknown_z = set(distances["zone_id"]) - set(zones["zone_id"])
    unknown_s = set(distances["site_id"]) - set(sites["site_id"])
    if unknown_z or unknown_s:
        raise DataValidationError(f"distances.csv : identifiants inconnus zones={sorted(unknown_z)} sites={sorted(unknown_s)}")
    expected = len(zones) * len(sites)
    pairs = distances[["zone_id", "site_id"]].drop_duplicates()
    if len(pairs) != expected or len(distances) != expected:
        raise DataValidationError(
            f"distances.csv : la matrice doit contenir exactement {expected} couples zone-site uniques (trouvé {len(distances)})")


@lru_cache(maxsize=1)
def load_all(data_dir: str = str(DATA_DIR)):
    d = Path(data_dir)
    zones = pd.read_csv(d / "zones.csv")
    sites = pd.read_csv(d / "sites.csv")
    distances = pd.read_csv(d / "distances.csv")
    scenarios = pd.read_csv(d / "scenarios.csv")
    validate(zones, sites, distances)
    return zones, sites, distances, scenarios


def load_real_context() -> dict:
    """Contexte RÉEL : population RGPH 2024 des communes des deux provinces (source secondaire citant le HCP)."""
    ch, ou = EXTERNAL_DIR / "chefchaouen_communes_rgph2024.csv", EXTERNAL_DIR / "ouezzane_communes_rgph2024.csv"
    if not ch.exists() or not ou.exists():
        return {"available": False}
    a, b = pd.read_csv(ch), pd.read_csv(ou)
    return {
        "available": True,
        "provinces": ["Chefchaouen", "Ouezzane"],
        "annee": 2024,
        "nb_communes": int(len(a) + len(b)),
        "population_totale": int(a["population_2024"].sum() + b["population_2024"].sum()),
        "population_chefchaouen": int(a["population_2024"].sum()),
        "population_ouezzane": int(b["population_2024"].sum()),
        "source": "HCP, RGPH 2024, via citypopulation.de (source secondaire, à vérifier sur hcp.ma)",
        "data_status": "reel_source_secondaire",
    }

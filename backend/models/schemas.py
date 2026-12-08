"""Schémas Pydantic : validation des entrées de l'API."""
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class OptimizeRequest(BaseModel):
    scenario_id: Optional[str] = Field(None, description="Si fourni, sert de base ; les champs ci-dessous le remplacent.")
    budget_mmad: Optional[float] = Field(None, ge=0, le=10_000, description="Budget fictif (millions de dirhams)")
    max_sites: Optional[int] = Field(None, ge=0, le=50, description="Nombre maximal de nouveaux sites (K)")
    seuil_minutes: Optional[float] = Field(None, gt=0, le=600, description="Seuil d'accessibilité (minutes)")
    inclure_existants: bool = True
    ponderation: Literal["demande", "demande_x_vulnerabilite"] = "demande"
    capacitaire: bool = Field(False, description="Utiliser l'extension capacitaire")
    sites_exclus: List[str] = Field(default_factory=list)

    model_config = {"json_schema_extra": {"example": {
        "budget_mmad": 40, "max_sites": 4, "seuil_minutes": 20, "inclure_existants": True,
        "ponderation": "demande", "capacitaire": False}}}


class CompareRequest(BaseModel):
    scenario_ids: Optional[List[str]] = None
    ponderation: Literal["demande", "demande_x_vulnerabilite"] = "demande"
    capacitaire: bool = False

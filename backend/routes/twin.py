from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from services.data_loader import load_all
from services.health_twin_dynamic import SHOCKS, TwinSimulationError, simulate_annual_policies

router = APIRouter(prefix="/api/health-twin", tags=["SantéTwin"])


class AnnualTwinRequest(BaseModel):
    budget_lifecycle_mmad: float = Field(30.0, ge=0, le=500)
    lifecycle_years: int = Field(7, ge=1, le=15)
    population_growth_rate: float = Field(0.01, ge=-0.05, le=0.10)
    scenario: str = Field("baseline", description="Reproductible scenario shock")
    annual_opex_rate_assumed: float = Field(0.08, ge=0, le=1)
    mobile_unit_annual_cost_mmad_assumed: float = Field(0.65, ge=0, le=50)
    mobile_consultations_per_day_assumed: int = Field(90, ge=0, le=500)
    mobile_service_days_assumed: int = Field(180, ge=0, le=365)
    max_mobile_units: int = Field(4, ge=0, le=20)
    access_threshold_min: float = Field(45, gt=0, le=300)
    observations: list[dict] = Field(default_factory=list, max_length=500)


@router.get("/scenarios")
def available_twin_scenarios():
    return {"scenarios": SHOCKS, "policies": ["fixed_only", "mobile_only", "adaptive_mixed", "eclaireur_experimental"],
            "status": "scenario_assumptions_not_official_forecasts"}


@router.post("/annual-simulation")
def annual_twin_simulation(req: AnnualTwinRequest):
    zones, sites, distances, _ = load_all()
    try:
        return simulate_annual_policies(
            zones, sites, distances,
            budget_lifecycle_mmad=req.budget_lifecycle_mmad,
            lifecycle_years=req.lifecycle_years,
            population_growth_rate=req.population_growth_rate,
            scenario=req.scenario,
            annual_opex_rate_assumed=req.annual_opex_rate_assumed,
            mobile_unit_annual_cost_mmad_assumed=req.mobile_unit_annual_cost_mmad_assumed,
            mobile_consultations_per_day_assumed=req.mobile_consultations_per_day_assumed,
            mobile_service_days_assumed=req.mobile_service_days_assumed,
            max_mobile_units=req.max_mobile_units,
            access_threshold_min=req.access_threshold_min,
            observations=req.observations,
        )
    except TwinSimulationError as exc:
        raise HTTPException(422, str(exc)) from exc

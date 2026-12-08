"""API for the joint fixed-facility and mobile-route MILP."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
import pandas as pd

from services.data_loader import load_all
from services.joint_allocation import JointAllocationError, compare_joint_strategies, solve_joint_allocation

router = APIRouter(prefix="/api/joint", tags=["Allocation conjointe"])


class JointRequest(BaseModel):
    budget_lifecycle_mmad: float = Field(default=30, ge=0, le=500)
    horizon_years: int = Field(default=5, ge=1, le=30)
    threshold_minutes: float = Field(default=45, gt=0, le=300)
    max_facilities: int = Field(default=4, ge=0, le=20)
    max_routes: int | None = Field(default=8, ge=0, le=100)
    max_shift_minutes: float = Field(default=480, gt=0, le=1440)
    equity_gap_max: float | None = Field(default=None, ge=0, le=1)
    strategy: str = Field(default="mixed", pattern="^(fixed_only|mobile_only|mixed)$")
    vehicles: list[dict] = Field(default_factory=list, max_length=20)
    routes: list[dict] = Field(default_factory=list, max_length=200)
    compare: bool = False


@router.post("/allocation")
def joint_allocation(req: JointRequest):
    zones, sites, distances, _ = load_all()
    vehicles = pd.DataFrame(req.vehicles, columns=["vehicle_id", "capex_mmad", "annual_opex_mmad"])
    routes = pd.DataFrame(req.routes, columns=["route_id", "vehicle_id", "zone_ids", "annual_route_cost_mmad", "annual_consultation_capacity", "duration_minutes"])
    args = dict(horizon_years=req.horizon_years, budget_lifecycle_mmad=req.budget_lifecycle_mmad,
                threshold_minutes=req.threshold_minutes, max_facilities=req.max_facilities,
                max_routes=req.max_routes, max_shift_minutes=req.max_shift_minutes,
                equity_gap_max=req.equity_gap_max)
    try:
        if req.compare:
            return compare_joint_strategies(zones, sites, distances, vehicles, routes,
                req.budget_lifecycle_mmad, **{k:v for k,v in args.items() if k != "budget_lifecycle_mmad"})
        return solve_joint_allocation(zones, sites, distances, vehicles, routes,
            req.budget_lifecycle_mmad, strategy=req.strategy, **{k:v for k,v in args.items() if k != "budget_lifecycle_mmad"})
    except (JointAllocationError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc

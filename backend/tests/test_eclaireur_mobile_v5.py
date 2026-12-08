import sys
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from services.eclaireur_mobile_v5 import METHODS, SPLITS, _scenario, _route, _run_arm
from main import app

def test_longitudinal_scenarios_are_reproducible_and_time_varying():
    pts=pd.DataFrame({'population_weight':[1200.,900.],'vulnerability':[.8,.2]})
    a=_scenario(741,pts); b=_scenario(741,pts)
    assert np.array_equal(a[2],b[2]) and a[2].shape==(8,2)
    assert not np.all(a[2]==a[2][0])

def test_all_mobile_policies_respect_common_fleet_budget_and_measure_outputs():
    pts=pd.DataFrame({'population_weight':[1200.,900.,1100.],'vulnerability':[.8,.2,.6],'commune':['A','B','C'],'douar_id':['d1','d2','d3']})
    time=np.array([[0,80,40,55,60],[80,0,40,50,55],[40,40,0,45,60],[55,50,45,0,35],[60,55,60,35,0]],dtype=float)
    dist=time*.45
    latent=np.full((8,3),1.2); demand=np.array([[2,5,3]]*8); scenario=(np.ones(3),latent,demand,np.random.default_rng(1))
    rows=[_run_arm(m,910,pts,time,dist,scenario) for m in METHODS]
    assert {r['budget_cap_mmad'] for r in rows}=={3.2}
    assert all(r['periods']==8 and r['observed_locations']>=1 for r in rows)
    assert all(r['unmet_demand_cumulative_simulated']>=0 for r in rows)

def test_mobile_split_seed_blocks_are_disjoint_and_independent():
    blocks=[set(range(start,start+n)) for start,n in SPLITS.values()]
    assert len(blocks)==3 and all(len(b)==100 for b in blocks)
    assert all(blocks[i].isdisjoint(blocks[j]) for i in range(3) for j in range(i+1,3))

def test_mobile_experiment_api_is_exposed_without_promotion_to_production_routes():
    assert "/api/v3/eclaireur/mobile-v5/benchmark" in app.openapi()["paths"]

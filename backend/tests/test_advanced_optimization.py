from itertools import combinations
import pandas as pd
import pytest
from services.advanced_optimization import AdvancedOptimizationError, solve_p_center, solve_p_median

@pytest.fixture
def tiny_data():
    zones=pd.DataFrame([{'zone_id':'z1','province':'North','demande_simulee':10},{'zone_id':'z2','province':'North','demande_simulee':20},{'zone_id':'z3','province':'South','demande_simulee':15}])
    sites=pd.DataFrame([{'site_id':'E','statut':'existant','site_name':'Existing'},{'site_id':'A','statut':'candidat','site_name':'North candidate'},{'site_id':'B','statut':'candidat','site_name':'South candidate'},{'site_id':'C','statut':'candidat','site_name':'Central candidate'}])
    base=pd.DataFrame([('z1','E',10),('z2','E',9),('z3','E',12),('z1','A',1),('z2','A',2),('z3','A',14),('z1','B',13),('z2','B',8),('z3','B',1),('z1','C',5),('z2','C',5),('z3','C',5)],columns=['zone_id','site_id','temps_min'])
    adverse=base.copy(); adverse['temps_min']=adverse.temps_min.astype(float)
    adverse.loc[adverse.site_id.eq('A') & adverse.zone_id.eq('z1'),'temps_min']=18
    adverse.loc[adverse.site_id.eq('B') & adverse.zone_id.eq('z3'),'temps_min']=16
    adverse.loc[adverse.site_id.eq('C'),'temps_min']=7
    return zones,sites,base,adverse

def brute_force(zones,sites,matrices,p,problem,criterion,probabilities=None):
    probabilities=probabilities or {k:1/len(matrices) for k in matrices}
    existing=sites.loc[sites.statut.eq('existant'),'site_id'].tolist(); candidates=sites.loc[sites.statut.eq('candidat'),'site_id'].tolist(); best=float('inf')
    for chosen in combinations(candidates,p):
        values=[]
        for matrix in matrices.values():
            pivot=matrix.pivot(index='zone_id',columns='site_id',values='temps_min')
            nearest=[min(pivot.at[i,j] for j in existing+list(chosen)) for i in zones.zone_id]
            if problem=='p-median':
                demand=zones.set_index('zone_id').demande_simulee; values.append(sum(float(demand[i])*t for i,t in zip(zones.zone_id,nearest)))
            else: values.append(max(nearest))
        obj=sum(probabilities[s]*v for s,v in zip(matrices,values)) if criterion=='expected' else max(values)
        best=min(best,obj)
    return best

def test_p_median_expected_matches_brute_force_and_keeps_existing(tiny_data):
    zones,sites,base,adverse=tiny_data; matrices={'base':base,'adverse':adverse}; probs={'base':.7,'adverse':.3}
    result=solve_p_median(zones,sites,matrices,1,robust_criterion='expected',scenario_probabilities=probs)
    assert result['objective_value']==pytest.approx(brute_force(zones,sites,matrices,1,'p-median','expected',probs))
    assert result['existing_sites_fixed']==['E'] and result['new_sites_p']==1
    assert result['provenance'].startswith('Résultat simulé')

def test_p_median_worst_case_matches_brute_force(tiny_data):
    zones,sites,base,adverse=tiny_data; matrices={'base':base,'adverse':adverse}
    result=solve_p_median(zones,sites,matrices,1,robust_criterion='worst_case')
    assert result['objective_value']==pytest.approx(brute_force(zones,sites,matrices,1,'p-median','worst_case'))
    assert result['worst_scenario_objective']==pytest.approx(result['objective_value'])

def test_p_center_robust_worst_case_matches_enumeration(tiny_data):
    zones,sites,base,adverse=tiny_data; matrices={'base':base,'adverse':adverse}
    result=solve_p_center(zones,sites,matrices,1,robust_criterion='worst_case')
    expected=brute_force(zones,sites,matrices,1,'p-center','worst_case')
    assert result['objective_value']==pytest.approx(expected) and result['rayon_objectif']==pytest.approx(expected)
    assert result['province_equity_by_scenario']['base']['mean_travel_gap_minutes']>=0

def test_equity_limit_is_applied_in_each_scenario(tiny_data):
    zones,sites,base,adverse=tiny_data
    result=solve_p_median(zones,sites,{'base':base,'adverse':adverse},1,robust_criterion='worst_case',equity_gap_max=15)
    assert all(x['equity_constraint_enforced'] for x in result['province_equity_by_scenario'].values())
    assert all(x['mean_travel_gap_minutes']<=15+1e-6 for x in result['province_equity_by_scenario'].values())
    assert set(result['province_equity_by_scenario']['base']['provinces'])=={'North','South'}

def test_validation_rejects_missing_pairs_and_too_many_sites(tiny_data):
    zones,sites,base,_=tiny_data
    with pytest.raises(AdvancedOptimizationError,match='distances manquent'): solve_p_median(zones,sites,base.iloc[:-1],1)
    with pytest.raises(AdvancedOptimizationError,match='dépasse'): solve_p_center(zones,sites,base,4)
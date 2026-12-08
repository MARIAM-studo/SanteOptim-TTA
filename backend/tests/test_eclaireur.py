import pandas as pd
import pytest
from services.eclaireur import EclaireurInputError, MobileUnit, plan_mobile_fleet, plan_mobile_route, rank_information_sites, reoptimize_after_collection, update_beliefs

def test_information_gain_orders_uncertain_high_priority_sites():
    candidates=pd.DataFrame([{"site_id":"uncertain","prior_alpha":1,"prior_beta":1,"travel_time_min":5,"vulnerability":.9},{"site_id":"known","prior_alpha":80,"prior_beta":20,"travel_time_min":5,"vulnerability":.9}])
    result=rank_information_sites(candidates)
    assert result.iloc[0].site_id=="uncertain" and result.expected_variance_reduction.ge(0).all()
    assert result.evidence_status.str.contains("not_clinical").all()

def test_simulated_rows_do_not_change_observed_beliefs():
    priors=pd.DataFrame([{"site_id":"a","alpha":2.,"beta":3.}]); obs=pd.DataFrame([{"site_id":"a","outcome":1,"data_status":"simulated"}])
    result=update_beliefs(priors,obs)
    assert result.iloc[0].posterior_alpha==2 and result.iloc[0].posterior_beta==3 and result.iloc[0].synthetic_rows_ignored==1

def test_observed_collection_updates_and_reoptimizes_survey_queue():
    priors=pd.DataFrame([{"site_id":"a","alpha":1.,"beta":1.},{"site_id":"b","alpha":1.,"beta":1.}])
    obs=pd.DataFrame([{"site_id":"a","outcome":1,"data_status":"observed"}])
    candidates=pd.DataFrame([{"site_id":"a","travel_time_min":3,"vulnerability":.5},{"site_id":"b","travel_time_min":3,"vulnerability":.5}])
    result=reoptimize_after_collection(priors,obs,candidates,max_survey_stops=1)
    assert result["posterior"].set_index("site_id").loc["a","posterior_alpha"]==2
    assert result["next_survey_sites"].iloc[0].site_id=="b"

def test_mobile_route_respects_capacity_and_labels_uncertainty():
    stops=pd.DataFrame([{"stop_id":"a","latitude":35.,"longitude":-5.,"priority":1.,"service_minutes":30,"demand_scenario":3},{"stop_id":"b","latitude":35.1,"longitude":-5.1,"priority":.8,"service_minutes":30,"demand_scenario":3}])
    result=plan_mobile_route(stops,MobileUnit("U1",35.,-5.,daily_capacity=4,max_shift_minutes=120))
    assert result["demand_load_scenario"]<=4 and len(result["ordered_stop_ids"])==1
    assert "simulated" in result["status"] and result["unserved_stop_ids"]

def test_invalid_field_outcome_is_rejected():
    with pytest.raises(EclaireurInputError): update_beliefs(pd.DataFrame([{"site_id":"a","alpha":1.,"beta":1.}]),pd.DataFrame([{"site_id":"a","outcome":2,"data_status":"observed"}]))

def test_mobile_fleet_assigns_each_stop_at_most_once():
    stops=pd.DataFrame([
        {"stop_id":"a","latitude":35.,"longitude":-5.,"priority":1.,"service_minutes":20,"demand_scenario":2},
        {"stop_id":"b","latitude":35.1,"longitude":-5.1,"priority":.9,"service_minutes":20,"demand_scenario":2},
        {"stop_id":"c","latitude":35.2,"longitude":-5.2,"priority":.8,"service_minutes":20,"demand_scenario":2},
    ])
    units=[MobileUnit("U1",35.,-5.,daily_capacity=3,max_shift_minutes=180),MobileUnit("U2",35.,-5.,daily_capacity=3,max_shift_minutes=180)]
    result=plan_mobile_fleet(stops,units)
    assigned=[stop for route in result["routes"] for stop in route["ordered_stop_ids"]]
    assert len(assigned)==len(set(assigned))
    assert set(assigned).union(result["unassigned_stop_ids"])==set(stops.stop_id)
    assert len(result["routes"])==2

"""Additive API surface for reproducible V3 scenarios and mapped V3 data."""
from __future__ import annotations
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
import networkx as nx

from services.geospatial_v3 import DEMAND_FILE, MATRIX_FILE, load_v3_artifacts, shortest_path_geojson
from services.eclaireur_v3 import run_four_strategy_benchmark
from services.eclaireur_v4 import run_scientific_benchmark
from services.eclaireur_mobile_v5 import run_mobile_adaptive_benchmark
from services.health_twin_v3 import project_health_twin
from services.mobile_vrp import VRPInputError, solve_mobile_vrp
from services.data_loader import load_all

router=APIRouter(prefix="/api/v3",tags=["V3"])

class BenchmarkRequest(BaseModel):
    seeds:int=Field(default=100,ge=1,le=500)
    first_seed:int=1000
    mobile_units:int=Field(default=1,ge=1,le=2)

class ScientificBenchmarkRequest(BaseModel):
    replicates:int=Field(default=100,ge=100,le=500)
    mobile_units:int=Field(default=1,ge=1,le=2)

class MobileAdaptiveRequest(BaseModel):
    replicates:int=Field(default=100,ge=100,le=500)

class HealthTwinRequest(BaseModel):
    scenario:str="reference"
    annual_budget_mmad:float=Field(default=4.0,ge=0,le=100)
    observed_douars:list[dict]=Field(default_factory=list)

class MobileRouteRequest(BaseModel):
    douar_ids:list[str]=Field(min_length=1,max_length=60)
    units:int=Field(default=1,ge=1,le=4)
    depot_site_id:str|None=None
    max_route_time_min:float=Field(default=480,gt=0,le=1440)

class MobileVRPRequest(BaseModel):
    douar_ids:list[str]=Field(min_length=1,max_length=100)
    estimated_consultations:list[int]=Field(min_length=1,max_length=100)
    units:int=Field(default=2,ge=1,le=8)
    depot_site_ids:list[str]|None=None
    capacity_consultations:list[int]|None=None
    max_route_time_min:float=Field(default=480,gt=0,le=1440)
    service_min_per_consultation:float=Field(default=20,gt=0,le=240)
    vulnerability_weight:float=Field(default=1.0,ge=0,le=10)
    access_weight:float=Field(default=1.0,ge=0,le=10)
    time_limit_seconds:int=Field(default=3,ge=1,le=30)

@router.get("/health")
def health_v3():
    try:
        graph,douars,matrix,summary=load_v3_artifacts()
        return {"status":"ok","road_nodes":graph.number_of_nodes(),"douars":len(douars),"od_rows":len(matrix),"network_summary":summary}
    except Exception as exc: raise HTTPException(503,f"V3 spatial artifacts unavailable: {exc}")

@router.post("/eclaireur/benchmark")
def eclaireur_benchmark(req:BenchmarkRequest):
    try: return run_four_strategy_benchmark(req.seeds,req.first_seed,req.mobile_units)
    except Exception as exc: raise HTTPException(422,str(exc))

@router.post("/eclaireur/v4/benchmark")
def eclaireur_v4_benchmark(req:ScientificBenchmarkRequest):
    try: return run_scientific_benchmark(req.replicates,req.mobile_units)
    except Exception as exc: raise HTTPException(422,str(exc))

@router.post("/eclaireur/mobile-v5/benchmark")
def eclaireur_mobile_v5(req:MobileAdaptiveRequest):
    try: return run_mobile_adaptive_benchmark(req.replicates)
    except Exception as exc: raise HTTPException(422,str(exc))

@router.get("/map/douars")
def map_douars():
    try:
        _,douars,_,_=load_v3_artifacts()
        features=[]
        for r in douars.to_dict("records"):
            features.append({"type":"Feature","geometry":{"type":"Point","coordinates":[float(r["longitude"]),float(r["latitude"])]},
                "properties":{"douar_id":str(r["douar_id"]),"name":str(r.get("nom_douar_ar") or "Douar"),"commune":str(r["commune"]),
                "population":int(r["population_2024"]),"gps_status":str(r["coordinate_status_v3"]),"coordinate_method":str(r["coordinate_method_v3"]),
                "demand_entity_type":str(r["demand_entity_type"]),
                "population_status":str(r["population_status"]),"demand_status":str(r["demand_status"])}})
        return {"type":"FeatureCollection","features":features,"data_status":"1,301 HCP douars; 14 synthetic commune-residual proxy points; 416 unverified coordinate candidates; 885 generated douar coordinates"}
    except Exception as exc: raise HTTPException(503,str(exc))

@router.get("/map/roads")
def map_roads(limit:int=Query(default=5000,ge=1,le=20000)):
    try:
        graph,_,_,_=load_v3_artifacts()
        edge_rows=[(u,v,d) for u,v,d in graph.edges(data=True) if d.get("edge_kind")=="osm_road"]
        connector_rows=[(u,v,d) for u,v,d in graph.edges(data=True) if str(d.get("edge_kind","")).startswith("synthetic_")]
        step=max(1,(len(edge_rows)+limit-1)//limit)
        chosen=edge_rows[::step][:limit]+connector_rows[::max(1,(len(connector_rows)+max(1,limit//10)-1)//max(1,limit//10))][:max(1,limit//10)]
        features=[]
        for u,v,d in chosen:
            a,b=graph.nodes[u],graph.nodes[v]
            features.append({"type":"Feature","geometry":{"type":"LineString","coordinates":[[float(a["lon"]),float(a["lat"])],[float(b["lon"]),float(b["lat"])]]},
                "properties":{"edge_kind":str(d.get("edge_kind")),"fclass":str(d.get("fclass","")),"time_min_estimated":float(d["time_min"]),
                    "length_km":float(d["length_km"]),"geometry_status":"OSM feature endpoints; line simplified for rendering"}})
        return {"type":"FeatureCollection","features":features,"sampled_osm_arcs":min(len(edge_rows),limit),
            "synthetic_connector_arcs_included":len(features)-min(len(edge_rows),limit),"data_status":"OSM road features reduced to endpoint lines; synthetic arcs flagged"}
    except Exception as exc: raise HTTPException(503,str(exc))

@router.get("/isochrone/{site_id}")
def isochrone(site_id:str,threshold_min:float=30.0):
    if threshold_min<=0 or threshold_min>240: raise HTTPException(422,"threshold_min must be in (0,240]")
    try:
        _,douars,matrix,_=load_v3_artifacts()
        subset=matrix[(matrix.site_id.astype(str)==site_id)&(matrix.roundtrip_time_min_network<=threshold_min)]
        ids=set(subset.douar_id.astype(str))
        features=[]
        for r in douars[douars.douar_id.astype(str).isin(ids)].to_dict("records"):
            m=subset[subset.douar_id.astype(str)==str(r["douar_id"])].iloc[0]
            features.append({"type":"Feature","geometry":{"type":"Point","coordinates":[float(r["longitude"]),float(r["latitude"])]},
                "properties":{"douar_id":str(r["douar_id"]),"commune":r["commune"],"roundtrip_min":float(m.roundtrip_time_min_network),
                "coordinate_status":r["coordinate_status_v3"]}})
        return {"type":"FeatureCollection","features":features,"site_id":site_id,"threshold_roundtrip_min":threshold_min,
            "geometry":"reachable settlement points by estimated roundtrip network time; not a polygon isochrone",
            "data_status":"network shortest-path estimate with synthetic speeds, relief factors and connectors"}
    except Exception as exc: raise HTTPException(503,str(exc))

@router.post("/mobile-route")
def mobile_route(req:MobileRouteRequest):
    try:
        graph,douars,matrix,_=load_v3_artifacts()
        known=set(douars.douar_id.astype(str))
        unknown=set(req.douar_ids)-known
        if unknown: raise HTTPException(422,f"Unknown douar IDs: {sorted(unknown)[:10]}")
        if req.depot_site_id:
            sites={n for n,d in graph.nodes(data=True) if d.get("node_kind")=="site_commune_centre_proxy"}
            depot=f"site:{req.depot_site_id}"
            if depot not in sites: raise HTTPException(422,"Unknown depot site ID")
        else:
            depot=next((n for n,d in graph.nodes(data=True) if d.get("node_kind")=="site_commune_centre_proxy"),None)
            if depot is None: raise HTTPException(503,"No depot node is available")
        ordered=list(req.douar_ids)
        # Divide assigned service stops among units and use a nearest-next network-time ordering.
        units=[]
        for k in range(req.units):
            remaining=ordered[k::req.units].copy(); current=depot; route_coords=[]; legs=[]; total=0.0
            while remaining:
                choices=[]
                for did in remaining:
                    target=f"douar:{did}"
                    try: tm=nx.shortest_path_length(graph,current,target,weight="time_min")
                    except nx.NetworkXNoPath: continue
                    try: back_time=nx.shortest_path_length(graph,target,depot,weight="time_min")
                    except nx.NetworkXNoPath: continue
                    if total+float(tm)+float(back_time)>req.max_route_time_min: continue
                    choices.append((float(tm),did,target))
                if not choices: break
                tm,did,target=min(choices); geo=shortest_path_geojson(graph,current,target)
                route_coords.extend(geo["geometry"]["coordinates"] if not route_coords else geo["geometry"]["coordinates"][1:])
                legs.append({"to_douar_id":did,"travel_time_min_estimated":tm,
                    "distance_km_estimated":geo["properties"].get("distance_km_network_estimated",0.0)})
                total+=tm; current=target; remaining.remove(did)
            try:
                back=nx.shortest_path_length(graph,current,depot,weight="time_min"); geo=shortest_path_geojson(graph,current,depot)
                route_coords.extend(geo["geometry"]["coordinates"][1:] if route_coords else geo["geometry"]["coordinates"]); total+=float(back)
            except nx.NetworkXNoPath: back=None
            units.append({"unit":k+1,"legs":legs,"outbound_plus_return_time_min_estimated":total,
                "route_geojson":{"type":"Feature","geometry":{"type":"LineString","coordinates":route_coords},
                    "properties":{"status":"synthetic connectors and estimated speeds/relief"}}})
        assigned={leg["to_douar_id"] for unit in units for leg in unit["legs"]}
        return {"units":units,"depot_node":depot,"unassigned_douar_ids":sorted(set(ordered)-assigned),"max_route_time_min":req.max_route_time_min,
            "route_method":"nearest-next heuristic over NetworkX shortest-path travel time with roundtrip daily time limit",
            "data_status":"estimated travel; synthetic connectors, speeds and relief factors; no observed fleet telemetry"}
    except HTTPException: raise
    except Exception as exc: raise HTTPException(422,str(exc))

@router.post("/mobile-vrp")
def mobile_vrp(req:MobileVRPRequest):
    """Optimize a multi-unit prize-collecting CVRP over estimated road paths."""
    try:
        if len(req.douar_ids)!=len(req.estimated_consultations):
            raise HTTPException(422,"estimated_consultations must have one value per douar_id")
        if len(set(req.douar_ids))!=len(req.douar_ids):
            raise HTTPException(422,"douar_ids must be unique")
        if req.depot_site_ids and len(req.depot_site_ids)!=req.units:
            raise HTTPException(422,"depot_site_ids must contain exactly one depot per vehicle")
        capacities=req.capacity_consultations or [24]*req.units
        if len(capacities)!=req.units or any(x<=0 for x in capacities):
            raise HTTPException(422,"capacity_consultations must contain one positive capacity per vehicle")
        graph,douars,access_matrix,_=load_v3_artifacts()
        source=douars[douars.demand_entity_type.eq("source_douar")].copy()
        source.douar_id=source.douar_id.astype(str)
        by_id=source.set_index("douar_id",drop=False)
        unknown=set(req.douar_ids)-set(by_id.index)
        if unknown: raise HTTPException(422,f"Unknown source douar IDs (synthetic proxies are excluded): {sorted(unknown)[:10]}")

        site_nodes={str(n).split(":",1)[1]:n for n,d in graph.nodes(data=True)
                    if d.get("node_kind")=="site_commune_centre_proxy" and str(n).startswith("site:")}
        stop_nodes=[f"douar:{douar_id}" for douar_id in req.douar_ids]
        if any(node not in graph for node in stop_nodes):
            raise HTTPException(422,"One or more selected douars have no node in the road graph")
        if req.depot_site_ids:
            site_ids=req.depot_site_ids
        else:
            subset=access_matrix[
                access_matrix.site_id.astype(str).isin(site_nodes)
                & access_matrix.douar_id.astype(str).isin(req.douar_ids)
            ]
            depot_costs=subset.groupby(subset.site_id.astype(str)).roundtrip_time_min_network.mean().dropna().to_dict()
            ranked=sorted((site_id for site_id in site_nodes if site_id in depot_costs),
                          key=lambda site_id:(float(depot_costs[site_id]),site_id))
            if not ranked: ranked=sorted(site_nodes)
            site_ids=[ranked[k%len(ranked)] for k in range(req.units)] if ranked else []
        if any(site_id not in site_nodes for site_id in site_ids):
            raise HTTPException(422,"Unknown depot site ID")
        depot_ids=[site_nodes[site_id] for site_id in site_ids]
        if set(depot_ids)&set(stop_nodes):
            raise HTTPException(422,"A stop cannot also be a vehicle depot")

        all_node_ids=list(dict.fromkeys(depot_ids+stop_nodes))
        node_index={node:i for i,node in enumerate(all_node_ids)}
        count=len(all_node_ids)
        import numpy as np
        travel=np.full((count,count),np.inf,dtype=float)
        distance=np.full((count,count),np.inf,dtype=float)
        np.fill_diagonal(travel,0.0); np.fill_diagonal(distance,0.0)
        for source_node in all_node_ids:
            times,paths=nx.single_source_dijkstra(graph,source_node,weight="time_min")
            i=node_index[source_node]
            for target_node in all_node_ids:
                if target_node not in times: continue
                travel[i,node_index[target_node]]=float(times[target_node])
                path=paths[target_node]
                total_km=0.0
                for u,v in zip(path[:-1],path[1:]):
                    edges=graph.get_edge_data(u,v) or {}
                    lengths=[float(d.get("length_km",0)) for d in edges.values()]
                    total_km+=min(lengths) if lengths else 0.0
                distance[i,node_index[target_node]]=total_km

        zones,_,_,_=load_all()
        ivs={str(r.zone_name).strip().casefold():float(r.ivs_demo) for r in zones.itertuples()}
        vulnerabilities=[]; access_minutes=[]
        provider_nodes=[n for n,d in graph.nodes(data=True) if d.get("node_kind")=="site_commune_centre_proxy"]
        for douar_id in req.douar_ids:
            row=by_id.loc[douar_id]
            commune_key=str(row.commune).strip().casefold()
            if commune_key not in ivs or not np.isfinite(ivs[commune_key]):
                raise HTTPException(422,f"No non-missing commune vulnerability proxy for douar {douar_id}")
            vulnerabilities.append(float(np.clip(ivs[commune_key],0.0,1.0)))
            from_node=f"douar:{douar_id}"
            times=nx.single_source_dijkstra_path_length(graph,from_node,weight="time_min")
            reachable=[float(times[n]) for n in provider_nodes if n in times]
            if not reachable:
                raise HTTPException(422,f"No estimated network access time for douar {douar_id}")
            access_minutes.append(min(reachable))

        vehicles=[{"vehicle_id":f"M{k+1}","depot_id":depot_ids[k],
                   "capacity_consultations":int(capacities[k]),"max_route_minutes":req.max_route_time_min}
                  for k in range(req.units)]
        result=solve_mobile_vrp(node_ids=all_node_ids,stop_ids=stop_nodes,travel_time_min=travel,distance_km=distance,
            estimated_consultations=req.estimated_consultations,vulnerability=vulnerabilities,
            access_time_min=access_minutes,
            service_min_per_consultation=[req.service_min_per_consultation]*len(stop_nodes),vehicles=vehicles,
            vulnerability_weight=req.vulnerability_weight,access_weight=req.access_weight,
            time_limit_seconds=req.time_limit_seconds)
        id_by_node={f"douar:{did}":did for did in req.douar_ids}
        response_routes=[]
        for route in result["routes"]:
            route_nodes=route["route_node_ids"]
            coordinates=[]; legs=[]
            for a,b in zip(route_nodes[:-1],route_nodes[1:]):
                geo=shortest_path_geojson(graph,a,b)
                points=geo["geometry"]["coordinates"]
                coordinates.extend(points if not coordinates else points[1:])
                if b in id_by_node:
                    legs.append({"to_douar_id":id_by_node[b],"travel_time_min_estimated":round(float(travel[node_index[a],node_index[b]]),2),
                        "distance_km_estimated":round(float(distance[node_index[a],node_index[b]]),2),
                        "consultations_estimated":int(req.estimated_consultations[req.douar_ids.index(id_by_node[b])]),
                        "vulnerability_proxy":round(vulnerabilities[req.douar_ids.index(id_by_node[b])],3),
                        "access_time_min_estimated":round(access_minutes[req.douar_ids.index(id_by_node[b])],2)})
            if len(coordinates)==1:
                coordinates.append(coordinates[0])
            route["legs"]=legs
            route["route_geojson"]={"type":"Feature","geometry":{"type":"LineString","coordinates":coordinates},
                "properties":{"travel_time_status":"estimated from OSM-derived graph with synthetic connectors/speeds/relief"}}
            response_routes.append(route)
        result["routes"]=response_routes
        result["assumptions"]={"capacity_default_per_vehicle":24 if req.capacity_consultations is None else None,
            "default_depot_selection":"site node minimizing mean estimated source-douar network roundtrip time for requested stops" if req.depot_site_ids is None else "caller-specified depot IDs",
            "max_route_time_min":req.max_route_time_min,"service_min_per_consultation":req.service_min_per_consultation,
            "vulnerability_input":"commune IVS proxy from project table, not a clinical risk score",
            "access_input":"shortest estimated network time to any mapped health-site node",
            "demand_input":"estimated consultations supplied in request; not observed attendance",
            "budget":"not included in the routing solve; compare budgets at policy/benchmark layer"}
        result["data_status"]="source douar stops only; population/demand and road times are estimated or scenario inputs; synthetic commune residual proxies are excluded"
        return result
    except HTTPException: raise
    except (VRPInputError,ValueError) as exc: raise HTTPException(422,str(exc))
    except Exception as exc: raise HTTPException(422,f"VRP failed: {type(exc).__name__}: {exc}")

@router.post("/health-twin")
def health_twin(req:HealthTwinRequest):
    try: return project_health_twin(req.scenario,req.observed_douars,req.annual_budget_mmad)
    except Exception as exc: raise HTTPException(422,str(exc))

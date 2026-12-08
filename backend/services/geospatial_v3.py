from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any
import json
import math
import random

import geopandas as gpd
import networkx as nx
import numpy as np
import pandas as pd
from pyproj import Transformer
from scipy.spatial import cKDTree
from shapely.geometry import Point

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SOURCE_DIR = PROJECT_ROOT / "data" / "v3_sources"
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed" / "v3"
GRAPH_FILE = OUTPUT_DIR / "road_graph_v3.graphml"
DEMAND_FILE = OUTPUT_DIR / "douars_v3.csv"
MATRIX_FILE = OUTPUT_DIR / "accessibility_matrix_v3.csv.gz"
SUMMARY_FILE = OUTPUT_DIR / "road_network_summary_v3.json"
PROJECTED_CRS = "EPSG:32630"

SPEED_KMH = {
    "motorway": 85, "motorway_link": 55, "trunk": 70, "trunk_link": 45,
    "primary": 55, "primary_link": 40, "secondary": 40, "secondary_link": 32,
    "tertiary": 32, "tertiary_link": 25, "unclassified": 24,
    "residential": 22, "living_street": 15, "service": 15,
    "track": 12, "road": 18, "unknown": 18,
}
NON_MOTOR_CLASSES = {"footway", "path", "pedestrian", "steps", "cycleway", "bridleway"}


def _terrain_elevation_proxy(x: float, y: float, x0: float, y0: float) -> float:
    """Smooth synthetic relief surface in metres; no DEM/elevation observation is available."""
    return (350.0 + 160.0 * math.sin((x - x0) / 26000.0) * math.cos((y - y0) / 33000.0)
            + 80.0 * math.sin((y - y0) / 17000.0))


def _speed(fclass: Any) -> float:
    return float(SPEED_KMH.get(str(fclass).lower(), SPEED_KMH["unknown"]))


def _level(rec: dict) -> tuple[str, str, str]:
    def norm(value: Any, default: str) -> str:
        if value is None or pd.isna(value) or str(value).strip() == "":
            return default
        return str(value).strip()
    return norm(rec.get("layer"), "0"), norm(rec.get("bridge"), "F"), norm(rec.get("tunnel"), "F")


def _node_id(x: float, y: float, level: tuple[str, str, str]) -> str:
    return f"road:{round(x, 1)}:{round(y, 1)}:{level[0]}:{level[1]}:{level[2]}"


def _add_arc(graph: nx.MultiDiGraph, u: str, v: str, length_m: float, speed_kmh: float,
             relief_factor: float, edge_kind: str, osm_id: str = "", fclass: str = "",
             key: str = "") -> None:
    if u == v or length_m <= 0:
        return
    graph.add_edge(u, v, key=key or f"{edge_kind}:{graph.number_of_edges()}",
        length_m=float(length_m), length_km=float(length_m / 1000.0),
        speed_kmh_assumed=float(speed_kmh), relief_factor_synthetic=float(relief_factor),
        time_min=float(length_m / 1000.0 / speed_kmh * 60.0 * relief_factor),
        edge_kind=edge_kind, osm_id=str(osm_id), fclass=str(fclass))


def _connect_weak_components(graph: nx.MultiDiGraph) -> int:
    # Avoid materializing a second, full-size undirected graph.
    components = sorted(nx.weakly_connected_components(graph), key=len, reverse=True)
    if len(components) <= 1:
        return 0
    largest = list(components[0])
    largest_xy = np.asarray([(graph.nodes[n]["x_m"], graph.nodes[n]["y_m"]) for n in largest], dtype=float)
    tree = cKDTree(largest_xy)
    count = 0
    for component in components[1:]:
        nodes = list(component)
        xy = np.asarray([(graph.nodes[n]["x_m"], graph.nodes[n]["y_m"]) for n in nodes], dtype=float)
        distance, nearest = tree.query(xy, k=1)
        ix = int(np.argmin(distance))
        u, v = nodes[ix], largest[int(nearest[ix])]
        length = float(distance[ix])
        relief = 1.0 + min(0.75, abs(graph.nodes[u]["elevation_proxy_m"] - graph.nodes[v]["elevation_proxy_m"]) / max(length, 1.0) * 8.0)
        _add_arc(graph, u, v, length, 8.0, relief, "synthetic_component_connector", key=f"component:{count}:a")
        _add_arc(graph, v, u, length, 8.0, relief, "synthetic_component_connector", key=f"component:{count}:b")
        largest.extend(nodes)
        count += 1
    return count


def build_osm_road_graph(gpkg_path: Path | None = None) -> tuple[nx.MultiDiGraph, dict]:
    """Build a directed NetworkX graph from the copied OSM GeoPackage.

    OSM geometry and one-way tags are retained. Class speeds and relief are assumptions.
    Synthetic component/access links are tagged separately in edge_kind.
    """
    path = gpkg_path or SOURCE_DIR / "routes_osm_chefchaouen_ouezzane.gpkg"
    roads = gpd.read_file(path, layer="routes")
    if roads.crs is None:
        raise ValueError("The OSM road layer has no CRS")
    projected = roads.to_crs(PROJECTED_CRS)
    geoms = list(projected.geometry)
    # The source contains detailed polylines. For a routable topology, retain
    # each OSM part's endpoints as graph vertices and its full geometry length
    # as edge weight. This avoids expanding every shape vertex into a Python
    # graph node (multi-gigabyte overhead) while preserving feature-level links.
    good_xy = [coord for geom in geoms if geom is not None and not geom.is_empty
        for part in (list(geom.geoms) if geom.geom_type == "MultiLineString" else [geom])
        for coord in (part.coords[0], part.coords[-1])]
    if not good_xy:
        raise ValueError("The OSM road layer has no line coordinates")
    x0, y0 = min(c[0] for c in good_xy), min(c[1] for c in good_xy)
    to_geo = Transformer.from_crs(PROJECTED_CRS, "EPSG:4326", always_xy=True)
    graph = nx.MultiDiGraph(crs=PROJECTED_CRS, source="OSM GeoPackage roads with explicit synthetic connectors")
    excluded = 0
    arc_key = 0
    for rec, geom in zip(roads.to_dict("records"), geoms):
        if geom is None or geom.is_empty:
            continue
        fclass = str(rec.get("fclass", "unknown")).lower()
        if fclass in NON_MOTOR_CLASSES:
            excluded += 1
            continue
        speed = _speed(fclass)
        level = _level(rec)
        oneway = str(rec.get("oneway", "B")).strip().upper()
        parts = list(geom.geoms) if geom.geom_type == "MultiLineString" else [geom]
        for part_ix, part in enumerate(parts):
            a, b = part.coords[0], part.coords[-1]
            length = float(part.length)
            if length < 0.5:
                continue
            u, v = _node_id(float(a[0]), float(a[1]), level), _node_id(float(b[0]), float(b[1]), level)
            for node, coord in ((u, a), (v, b)):
                    if node not in graph:
                        lon, lat = to_geo.transform(float(coord[0]), float(coord[1]))
                        graph.add_node(node, x_m=float(coord[0]), y_m=float(coord[1]),
                            lon=float(lon), lat=float(lat), node_kind="osm_road_vertex",
                            elevation_proxy_m=_terrain_elevation_proxy(float(coord[0]), float(coord[1]), x0, y0),
                            layer=level[0], bridge=level[1], tunnel=level[2])
            grade = abs(graph.nodes[u]["elevation_proxy_m"] - graph.nodes[v]["elevation_proxy_m"]) / max(length, 1.0)
            relief = 1.0 + min(0.75, grade * 8.0)
            basekey = f"{rec.get('osm_id', '')}:{part_ix}"
            allow_forward = oneway not in {"T", "-1", "REVERSE"}
            allow_reverse = oneway not in {"F", "1", "YES", "TRUE"}
            if oneway in {"", "NAN", "NONE"}:
                allow_forward = allow_reverse = True
            if allow_forward:
                _add_arc(graph, u, v, length, speed, relief, "osm_road", str(rec.get("osm_id", "")), fclass, basekey + ":f")
            if allow_reverse:
                _add_arc(graph, v, u, length, speed, relief, "osm_road", str(rec.get("osm_id", "")), fclass, basekey + ":r")
    before = nx.number_weakly_connected_components(graph) if graph.number_of_nodes() else 0
    bridges = _connect_weak_components(graph)
    summary = {"source_file": str(path.relative_to(PROJECT_ROOT)), "source_layer": "routes",
        "source_crs": str(roads.crs), "road_features_source": int(len(roads)),
        "road_features_excluded_non_motor": int(excluded), "road_graph_nodes": int(graph.number_of_nodes()),
        "directed_arcs_including_connectors": int(graph.number_of_edges()),
        "weak_components_before_synthetic_bridges": int(before),
        "synthetic_component_bridge_pairs": int(bridges),
        "weak_components_after_bridges": int(nx.number_weakly_connected_components(graph)),
        "road_class_speed_profile_kmh_assumed": SPEED_KMH,
        "maxspeed_osm_tag_used": False,
        "relief_method": "smooth synthetic elevation surface in metres; factor 1 + min(0.75, abs(delta elevation)/length * 8)",
        "source_geometry_status": "OSM road geometry, not surveyed local travel time"}
    return graph, summary


def _normal_name(value: Any) -> str:
    import unicodedata
    value = unicodedata.normalize("NFKD", str(value or ""))
    return "".join(ch for ch in value if not unicodedata.combining(ch)).casefold().strip()


def _sample_point_in_polygon(poly, rng: random.Random, road_nodes: list[tuple[float, float, float, float]],
                             projected_to_geo: Transformer) -> tuple[float, float, str]:
    """Use a road vertex inside the commune polygon plus jitter; fall back to polygon sampling."""
    candidates = [(x, y) for x, y, lon, lat in road_nodes if poly.covers(Point(lon, lat))]
    if candidates:
        x, y = rng.choice(candidates)
        for _ in range(30):
            radius = rng.uniform(0, 650)
            angle = rng.uniform(0, 2 * math.pi)
            px, py = x + radius * math.cos(angle), y + radius * math.sin(angle)
            lon, lat = projected_to_geo.transform(px, py)
            if poly.covers(Point(lon, lat)):
                return float(lon), float(lat), "simulated_near_osm_vertex_within_osm_commune_polygon"
        lon, lat = projected_to_geo.transform(x, y)
        return float(lon), float(lat), "simulated_osm_vertex_within_osm_commune_polygon"
    minx, miny, maxx, maxy = poly.bounds
    for _ in range(5000):
        lon, lat = rng.uniform(minx, maxx), rng.uniform(miny, maxy)
        if poly.covers(Point(lon, lat)):
            return float(lon), float(lat), "simulated_uniform_point_within_osm_commune_polygon_no_local_road_vertex"
    point = poly.representative_point()
    return float(point.x), float(point.y), "simulated_polygon_representative_point_fallback"


def prepare_douar_locations(graph: nx.MultiDiGraph, seed: int = 2026) -> pd.DataFrame:
    # This provenance CSV is semicolon-delimited (French locale); specifying the
    # delimiter also prevents silently treating the whole header as one column.
    source = pd.read_csv(SOURCE_DIR / "douars_1301_consolides.csv", sep=";", encoding="utf-8-sig")
    boundaries = gpd.read_file(SOURCE_DIR / "communes_45_indicateurs.geojson")
    if "code_hcp" not in boundaries or boundaries.crs is None:
        raise ValueError("Commune polygons need code_hcp and a declared CRS")
    boundary_map = {str(r.code_hcp).strip(): r.geometry for r in boundaries.itertuples()}
    to_proj = Transformer.from_crs("EPSG:4326", PROJECTED_CRS, always_xy=True)
    to_geo = Transformer.from_crs(PROJECTED_CRS, "EPSG:4326", always_xy=True)
    road_nodes = [(float(d["x_m"]), float(d["y_m"]), float(d["lon"]), float(d["lat"]))
                  for _, d in graph.nodes(data=True) if d.get("node_kind") == "osm_road_vertex"]
    if not road_nodes:
        raise ValueError("No OSM road vertices available to place settlements")
    rng = random.Random(seed)
    to_geo_cached = Transformer.from_crs(PROJECTED_CRS, "EPSG:4326", always_xy=True)
    # Cache in-polygon road vertices once per commune. Re-scanning every road
    # node for every one of the 885 missing coordinates is needlessly quadratic.
    road_candidates_by_commune = {code: [(x, y, lon, lat) for x, y, lon, lat in road_nodes
        if poly.covers(Point(lon, lat))] for code, poly in boundary_map.items()}
    records = []
    for row in source.to_dict("records"):
        code = str(row["code_douar"]).split(".")[0]
        commune_code = str(row["code_hcp_commune"]).strip()
        original_status = str(row.get("statut_gps") or "sans_point")
        lat0, lon0 = row.get("latitude_candidate"), row.get("longitude_candidate")
        has_source_coord = pd.notna(lat0) and pd.notna(lon0) and -90 <= float(lat0) <= 90 and -180 <= float(lon0) <= 180
        poly = boundary_map.get(commune_code)
        if poly is None:
            raise ValueError(f"No commune polygon for HCP commune code {commune_code}")
        if has_source_coord:
            lon, lat = float(lon0), float(lat0)
            if original_status.startswith("OSM_"):
                geo_status = "osm_name_match_candidate_unverified_on_ground"
            elif original_status.startswith("GeoNames"):
                geo_status = "geonames_candidate_unverified"
            else:
                geo_status = "source_coordinate_candidate_unverified"
            coordinate_method = "source_candidate_coordinate"
        else:
            lon, lat, geo_status = _sample_point_in_polygon(poly, rng, road_candidates_by_commune[commune_code], to_geo_cached)
            coordinate_method = geo_status
        x, y = to_proj.transform(lon, lat)
        pop = float(pd.to_numeric(row.get("population_2024"), errors="coerce"))
        if not math.isfinite(pop) or pop < 0:
            raise ValueError(f"Invalid HCP population for douar {code}")
        records.append({**row, "douar_id": code, "demand_entity_type":"source_douar",
            "latitude_source_candidate": float(lat0) if has_source_coord else np.nan,
            "longitude_source_candidate": float(lon0) if has_source_coord else np.nan,
            "latitude": float(lat), "longitude": float(lon), "x_m": float(x), "y_m": float(y),
            "original_gps_status": original_status, "coordinate_status_v3": geo_status,
            "coordinate_method_v3": coordinate_method,
            "population_status": "real_hcp_rgph_2024", "population_input_source":"HCP_RGPH_2024_douar_table",
            "demand_status": "population_weight_proxy_not_observed_healthcare_use"})
    source_douar_count=len(records)
    source_pop_check=pd.DataFrame.from_records(records).groupby("code_hcp_commune").population_2024.sum()
    boundary_pop = boundaries.set_index(boundaries.code_hcp.astype(str).str.strip()).population_2024
    boundary_meta=boundaries.set_index(boundaries.code_hcp.astype(str).str.strip())
    pop_differences={}
    synthetic_residual_count=0
    # HCP source has 1,301 real rows in only 43 of the 45 project communes.
    # Where the commune-layer total exceeds summed source douar population,
    # represent only the residual as a flagged aggregate proxy point. The
    # source douar rows/populations are never altered; no proxy is called a douar.
    for code,bpop in boundary_pop.items():
        source_sum=float(source_pop_check.get(code,0.0))
        residual=float(bpop)-source_sum
        if residual>1.0:
            meta=boundary_meta.loc[code]; poly=boundary_map[code]
            lon,lat,method=_sample_point_in_polygon(poly,rng,road_candidates_by_commune[code],to_geo_cached)
            x,y=to_proj.transform(lon,lat)
            proxy_id=f"SYNTH-COMMUNE-{code}"
            records.append({"code_douar":proxy_id,"code_hcp_commune":code,"province":str(meta.province),
                "commune":str(meta.commune),"nom_douar_ar":"Proxy agregat communal (non-douar)",
                "population_2024":residual,"latitude_candidate":np.nan,"longitude_candidate":np.nan,
                "statut_gps":"synthetic_commune_residual_aggregate_not_douar","douar_id":proxy_id,
                "demand_entity_type":"synthetic_commune_residual_proxy","latitude_source_candidate":np.nan,
                "longitude_source_candidate":np.nan,"latitude":float(lat),"longitude":float(lon),"x_m":float(x),"y_m":float(y),
                "original_gps_status":"no_douar_source_for_commune_residual","coordinate_status_v3":"synthetic_commune_aggregate_proxy_point",
                "coordinate_method_v3":method,"population_status":"synthetic_commune_residual_from_aggregate_source",
                "population_input_source":"commune_boundary_population_minus_source_douar_sum",
                "demand_status":"synthetic_geographic_proxy_for_unallocated_commune_population_not_observed_douar"})
            synthetic_residual_count+=1
        if abs(residual)>1.0:
            pop_differences[code]={"source_douar_population_sum":source_sum,"commune_layer_population":float(bpop),"residual_proxy_added":max(0.0,residual)}
    douars=pd.DataFrame.from_records(records)
    if douars.douar_id.duplicated().any() or source_douar_count!=1301:
        raise ValueError("Expected 1,301 unique source douars plus separate synthetic aggregate proxies")
    douars.attrs["source_douar_count"]=source_douar_count
    douars.attrs["source_douar_population_sum"]=int(pd.DataFrame.from_records(records[:source_douar_count]).population_2024.sum())
    douars.attrs["synthetic_commune_residual_proxy_count"]=synthetic_residual_count
    douars.attrs["synthetic_commune_residual_population_sum"]=int(douars.loc[douars.demand_entity_type.eq("synthetic_commune_residual_proxy"),"population_2024"].sum())
    douars.attrs["commune_population_comparison"]=pop_differences
    return douars


def _attach_point(graph: nx.MultiDiGraph, node_id: str, lon: float, lat: float, kind: str,
                  tree: cKDTree, road_ids: list[str], road_xy: np.ndarray) -> dict:
    x, y = Transformer.from_crs("EPSG:4326", PROJECTED_CRS, always_xy=True).transform(lon, lat)
    distance, idx = tree.query([x, y], k=1)
    road_id = road_ids[int(idx)]
    if node_id in graph:
        raise ValueError(f"Duplicate graph point node {node_id}")
    graph.add_node(node_id, x_m=float(x), y_m=float(y), lon=float(lon), lat=float(lat), node_kind=kind,
                   elevation_proxy_m=graph.nodes[road_id]["elevation_proxy_m"])
    relief = 1.0 + min(0.75, abs(graph.nodes[node_id]["elevation_proxy_m"] - graph.nodes[road_id]["elevation_proxy_m"]) / max(float(distance), 1.0) * 8.0)
    _add_arc(graph, node_id, road_id, float(distance), 10.0, relief, "synthetic_access_connector", key=f"{node_id}:to-road")
    _add_arc(graph, road_id, node_id, float(distance), 10.0, relief, "synthetic_access_connector", key=f"road-to:{node_id}")
    return {"node_id": node_id, "snap_distance_m": float(distance), "nearest_road_node_id": road_id,
            "access_connector_status": "synthetic_connector_added"}


def _path_length_on_time_path(graph: nx.MultiDiGraph, path: list[str]) -> float:
    total = 0.0
    for u, v in zip(path[:-1], path[1:]):
        options = graph.get_edge_data(u, v) or {}
        if not options:
            continue
        edge = min(options.values(), key=lambda d: float(d.get("time_min", math.inf)))
        total += float(edge.get("length_km", 0.0))
    return total


def build_accessibility_matrix(graph: nx.MultiDiGraph, douars: pd.DataFrame, sites: pd.DataFrame,
                               zones: pd.DataFrame) -> pd.DataFrame:
    road_ids = [n for n, d in graph.nodes(data=True) if d.get("node_kind") == "osm_road_vertex"]
    road_xy = np.asarray([(graph.nodes[n]["x_m"], graph.nodes[n]["y_m"]) for n in road_ids], dtype=float)
    tree = cKDTree(road_xy)
    attachments = {}
    for r in douars.itertuples(index=False):
        attachments[str(r.douar_id)] = _attach_point(graph, f"douar:{r.douar_id}", float(r.longitude), float(r.latitude),
            "settlement_douar", tree, road_ids, road_xy)
    zone_lookup = {_normal_name(r.zone_name): r for r in zones.itertuples(index=False)}
    site_attached = {}
    for r in sites.itertuples(index=False):
        commune_key = _normal_name(getattr(r, "commune", ""))
        zone = zone_lookup.get(commune_key)
        if zone is None:
            raise ValueError(f"Cannot map site {r.site_id} to a commune-centre proxy: {r.commune}")
        site_attached[str(r.site_id)] = _attach_point(graph, f"site:{r.site_id}", float(zone.lon), float(zone.lat),
            "site_commune_centre_proxy", tree, road_ids, road_xy)
    demand_by_id = douars.set_index("douar_id")
    rows = []
    reverse = graph.reverse(copy=False)
    for site_id in sites.site_id.astype(str):
        source_id = site_attached[site_id]["node_id"]
        time_out, paths_out = nx.single_source_dijkstra(graph, source_id, weight="time_min")
        time_back, paths_back = nx.single_source_dijkstra(reverse, source_id, weight="time_min")
        # Distance values on the fastest route are traced from the corresponding path.
        for douar_id in douars.douar_id.astype(str):
            target_id = f"douar:{douar_id}"
            out = time_out.get(target_id, math.nan)
            back = time_back.get(target_id, math.nan)
            out_path = paths_out.get(target_id)
            back_path = paths_back.get(target_id)
            rows.append({"site_id": site_id, "douar_id": douar_id,
                "time_site_to_douar_min_network": float(out) if math.isfinite(out) else np.nan,
                "time_douar_to_site_min_network": float(back) if math.isfinite(back) else np.nan,
                "roundtrip_time_min_network": float(out + back) if math.isfinite(out) and math.isfinite(back) else np.nan,
                "distance_site_to_douar_km_fastest_path": _path_length_on_time_path(graph, out_path) if out_path else np.nan,
                "distance_douar_to_site_km_fastest_path": _path_length_on_time_path(reverse, back_path) if back_path else np.nan,
                "site_connector_m_synthetic": site_attached[site_id]["snap_distance_m"],
                "douar_connector_m_synthetic": attachments[douar_id]["snap_distance_m"],
                "route_status": "network_shortest_path_estimated" if math.isfinite(out) else "no_directed_path",
                "douar_coordinate_status": demand_by_id.loc[douar_id, "coordinate_status_v3"],
                "road_source_status": "osm_geopackage_with_synthetic_speed_relief_connectors"})
    return pd.DataFrame.from_records(rows)


def build_v3_artifacts(project_root: Path | None = None, seed: int = 2026) -> dict:
    root = project_root or PROJECT_ROOT
    output = root / "data" / "processed" / "v3"
    output.mkdir(parents=True, exist_ok=True)
    graph, summary = build_osm_road_graph(root / "data" / "v3_sources" / "routes_osm_chefchaouen_ouezzane.gpkg")
    douars = prepare_douar_locations(graph, seed=seed)
    sites = pd.read_csv(root / "data" / "processed" / "sites.csv")
    zones = pd.read_csv(root / "data" / "processed" / "zones.csv")
    matrix = build_accessibility_matrix(graph, douars, sites, zones)
    douars.to_csv(output / "douars_v3.csv", index=False, encoding="utf-8-sig")
    matrix.to_csv(output / "accessibility_matrix_v3.csv.gz", index=False, encoding="utf-8-sig", compression="gzip")
    nx.write_graphml(graph, output / "road_graph_v3.graphml")
    coord_counts = douars.coordinate_status_v3.value_counts().to_dict()
    summary.update({"seed_for_missing_coordinates": int(seed), "source_douar_count": int(douars.attrs.get("source_douar_count",1301)),
        "synthetic_commune_residual_proxy_count": int(douars.attrs.get("synthetic_commune_residual_proxy_count",0)),
        "demand_point_count": int(len(douars)),"douar_count":int(douars.demand_entity_type.eq("source_douar").sum()),
        "source_douar_population_sum": int(douars.attrs.get("source_douar_population_sum",0)),
        "synthetic_residual_population_sum":int(douars.attrs.get("synthetic_commune_residual_population_sum",0)),
        "population_2024_sum": int(douars.population_2024.sum()), "coordinate_status_counts": coord_counts,
        "synthetic_access_connector_edges": int(sum(1 for _, _, d in graph.edges(data=True) if d.get("edge_kind") == "synthetic_access_connector")),
        "synthetic_total_connector_arcs": int(sum(1 for _, _, d in graph.edges(data=True) if str(d.get("edge_kind", "")).startswith("synthetic_"))),
        "graph_components_after_points": int(nx.number_weakly_connected_components(graph)),
        "graph_nodes_after_points": int(graph.number_of_nodes()), "graph_arcs_after_points": int(graph.number_of_edges()),
        "access_matrix_rows": int(len(matrix)), "routable_od_pairs": int(matrix.time_site_to_douar_min_network.notna().sum()),
        "accessibility_thresholds_are_scenario_minutes": [30, 45, 60],
        "data_status": "1301_source_HCP_douars_plus_explicit_synthetic_commune_residual_proxies; candidate_unverified_GPS_for_416; synthetic_coordinates_for_885_and_residual_proxies; OSM_road_geometry; synthetic_speed_relief_and_connectors",
        "population_comparison_to_commune_layer_differences": douars.attrs.get("commune_population_comparison", {})})
    (output / "road_network_summary_v3.json").write_text(json.dumps(summary, ensure_ascii=True, indent=2), encoding="utf-8")
    return summary


@lru_cache(maxsize=1)
def load_v3_artifacts() -> tuple[nx.MultiDiGraph, pd.DataFrame, pd.DataFrame, dict]:
    if not GRAPH_FILE.exists() or not DEMAND_FILE.exists() or not MATRIX_FILE.exists() or not SUMMARY_FILE.exists():
        raise FileNotFoundError("V3 spatial artifacts are absent. Run scripts/build_v3_geospatial.py first.")
    graph = nx.read_graphml(GRAPH_FILE, force_multigraph=True)
    douars = pd.read_csv(DEMAND_FILE, encoding="utf-8-sig", dtype={"douar_id": str})
    matrix = pd.read_csv(MATRIX_FILE, encoding="utf-8-sig", dtype={"douar_id": str, "site_id": str})
    summary = json.loads(SUMMARY_FILE.read_text(encoding="utf-8"))
    return graph, douars, matrix, summary


def shortest_path_geojson(graph: nx.MultiDiGraph, source: str, target: str) -> dict:
    path = nx.shortest_path(graph, source, target, weight="time_min")
    coords = [[float(graph.nodes[n]["lon"]), float(graph.nodes[n]["lat"])] for n in path]
    total_time = 0.0
    synthetic = False
    for u, v in zip(path[:-1], path[1:]):
        attrs = min((graph.get_edge_data(u, v) or {}).values(), key=lambda d: float(d.get("time_min", math.inf)))
        total_time += float(attrs["time_min"])
        synthetic = synthetic or str(attrs.get("edge_kind", "")).startswith("synthetic_")
    return {"type": "Feature", "geometry": {"type": "LineString", "coordinates": coords},
        "properties": {"source": source, "target": target, "time_min_network_estimated": total_time,
                       "distance_km_network_estimated": _path_length_on_time_path(graph, path),
                       "contains_synthetic_connector": synthetic, "coordinate_status": "source_or_simulated_as_flagged"}}

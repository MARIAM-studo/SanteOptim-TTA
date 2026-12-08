"""Capacity and duration constrained multi-vehicle route planning.

This service solves a prize-collecting CVRP: stops can be skipped at a penalty
proportional to their estimated consultation need, vulnerability and access
barrier. All input quantities are scenario estimates; no observed trip times or
clinical visits are inferred here.
"""
from __future__ import annotations

from typing import Any, Sequence

import numpy as np

try:
    from ortools.constraint_solver import pywrapcp, routing_enums_pb2
except ImportError as exc:  # pragma: no cover - exercised in environments missing the declared extra
    pywrapcp = None
    routing_enums_pb2 = None
    _ORTOOLS_IMPORT_ERROR = exc
else:
    _ORTOOLS_IMPORT_ERROR = None


class VRPInputError(ValueError):
    """Raised when route inputs cannot describe a feasible routing problem."""


def _matrix(name: str, value: Any, expected: tuple[int, int]) -> np.ndarray:
    result = np.asarray(value, dtype=float)
    if result.shape != expected:
        raise VRPInputError(f"{name} must have shape {expected}, got {result.shape}")
    if np.isnan(result).any() or (result < 0).any():
        raise VRPInputError(f"{name} values must be non-negative and cannot be NaN")
    return result


def _normalized(values: Sequence[float]) -> np.ndarray:
    values = np.asarray(values, dtype=float)
    if len(values) == 0:
        return values
    span = float(values.max() - values.min())
    if span <= 0:
        return np.zeros_like(values)
    return (values - values.min()) / span


def solve_mobile_vrp(
    *,
    node_ids: Sequence[str],
    stop_ids: Sequence[str],
    travel_time_min: Any,
    distance_km: Any,
    estimated_consultations: Sequence[float],
    vulnerability: Sequence[float],
    access_time_min: Sequence[float],
    service_min_per_consultation: Sequence[float],
    vehicles: Sequence[dict[str, Any]],
    vulnerability_weight: float = 1.0,
    access_weight: float = 1.0,
    time_limit_seconds: int = 3,
) -> dict[str, Any]:
    """Route a fleet with capacity, shift, service-time and optional-stop constraints.

    ``node_ids`` contains depot nodes first or anywhere in the list; all stops
    must also appear. Each vehicle supplies ``vehicle_id``, ``depot_id``,
    ``capacity_consultations`` and ``max_route_minutes``. Matrices are directed,
    indexed by ``node_ids`` and expressed in minutes/km.

    Stop penalty (benefit of serving a stop) is proportional to consultation need
    and is increased for higher vulnerability and longer access time. Travel
    costs use estimated time and distance. The solver may leave stops unserved
    and reports them explicitly.
    """
    if pywrapcp is None:
        raise RuntimeError("OR-Tools is required; install backend/requirements.txt") from _ORTOOLS_IMPORT_ERROR
    node_ids = [str(x) for x in node_ids]
    stop_ids = [str(x) for x in stop_ids]
    vehicles = list(vehicles)
    if len(node_ids) < 2 or not stop_ids:
        raise VRPInputError("At least one stop and one depot/node are required")
    if len(set(node_ids)) != len(node_ids):
        raise VRPInputError("node_ids must be unique")
    if len(set(stop_ids)) != len(stop_ids) or not set(stop_ids).issubset(node_ids):
        raise VRPInputError("stop_ids must be unique and included in node_ids")
    if not vehicles or len(vehicles) > 20:
        raise VRPInputError("Fleet must contain between 1 and 20 vehicles")
    if time_limit_seconds < 1 or time_limit_seconds > 60:
        raise VRPInputError("time_limit_seconds must be in [1,60]")
    if vulnerability_weight < 0 or access_weight < 0:
        raise VRPInputError("priority weights must be non-negative")

    n_nodes, n_stops = len(node_ids), len(stop_ids)
    expected = (n_nodes, n_nodes)
    travel = _matrix("travel_time_min", travel_time_min, expected)
    distance = _matrix("distance_km", distance_km, expected)
    demand_raw = np.asarray(estimated_consultations, dtype=float)
    vuln = np.asarray(vulnerability, dtype=float)
    access = np.asarray(access_time_min, dtype=float)
    service_rate = np.asarray(service_min_per_consultation, dtype=float)
    for name, values in (("estimated_consultations", demand_raw), ("vulnerability", vuln),
                         ("access_time_min", access), ("service_min_per_consultation", service_rate)):
        if values.shape != (n_stops,) or not np.isfinite(values).all():
            raise VRPInputError(f"{name} must contain one finite value per stop")
        if (values < 0).any():
            raise VRPInputError(f"{name} values must be non-negative")
    if (vuln > 1).any():
        raise VRPInputError("vulnerability values must be in [0,1]")
    if (service_rate <= 0).any():
        raise VRPInputError("service_min_per_consultation values must be positive")
    demand = np.ceil(demand_raw).astype(int)
    if (demand <= 0).any():
        raise VRPInputError("estimated consultations must round to at least one")

    indexes = {node_id: index for index, node_id in enumerate(node_ids)}
    starts, ends, capacities, route_limits = [], [], [], []
    vehicle_ids = []
    for k, vehicle in enumerate(vehicles):
        depot_id = str(vehicle.get("depot_id", ""))
        if depot_id not in indexes:
            raise VRPInputError(f"vehicle depot_id is not in node_ids: {depot_id}")
        capacity = int(vehicle.get("capacity_consultations", 0))
        limit = float(vehicle.get("max_route_minutes", 0))
        vehicle_id = str(vehicle.get("vehicle_id", f"unit_{k + 1}"))
        if capacity <= 0 or not np.isfinite(limit) or limit <= 0:
            raise VRPInputError("each vehicle needs positive capacity and max_route_minutes")
        starts.append(indexes[depot_id])
        ends.append(indexes[depot_id])
        capacities.append(capacity)
        route_limits.append(int(np.floor(limit * 100)))
        vehicle_ids.append(vehicle_id)

    # The time dimension and objective use centi-minutes for stable integer costs.
    scale = 100
    travel_centi = np.full(expected, 10**8, dtype=np.int64)
    distance_centi = np.full(expected, 10**8, dtype=np.int64)
    finite_travel = np.isfinite(travel)
    finite_distance = np.isfinite(distance)
    travel_centi[finite_travel] = np.rint(travel[finite_travel] * scale).astype(np.int64)
    distance_centi[finite_distance] = np.rint(distance[finite_distance] * scale).astype(np.int64)
    node_demand = np.zeros(n_nodes, dtype=int)
    node_service = np.zeros(n_nodes, dtype=int)
    stop_position = {stop_id: i for i, stop_id in enumerate(stop_ids)}
    for node_id, i in stop_position.items():
        node_index = indexes[node_id]
        node_demand[node_index] = int(demand[i])
        node_service[node_index] = int(np.ceil(demand[i] * service_rate[i] * scale))

    manager = pywrapcp.RoutingIndexManager(n_nodes, len(vehicles), starts, ends)
    routing = pywrapcp.RoutingModel(manager)

    def arc_cost(from_index: int, to_index: int) -> int:
        a, b = manager.IndexToNode(from_index), manager.IndexToNode(to_index)
        # Travel time dominates, with a smaller distance term to prefer shorter
        # roads where estimated travel times are nearly equal.
        return int(travel_centi[a, b] + distance_centi[a, b] // 10)

    transit = routing.RegisterTransitCallback(arc_cost)
    routing.SetArcCostEvaluatorOfAllVehicles(transit)

    def time_transit(from_index: int, to_index: int) -> int:
        a, b = manager.IndexToNode(from_index), manager.IndexToNode(to_index)
        return int(travel_centi[a, b] + node_service[a])

    time_callback = routing.RegisterTransitCallback(time_transit)
    routing.AddDimensionWithVehicleCapacity(
        time_callback, 0, route_limits, True, "RouteTime"
    )

    def demand_callback(from_index: int) -> int:
        return int(node_demand[manager.IndexToNode(from_index)])

    demand_callback_index = routing.RegisterUnaryTransitCallback(demand_callback)
    routing.AddDimensionWithVehicleCapacity(
        demand_callback_index, 0, capacities, True, "Consultations"
    )

    benefit = demand_raw * (1.0 + vulnerability_weight * vuln + access_weight * _normalized(access))
    # One estimated consultation should normally outweigh a feasible route's
    # travel cost. Shift/capacity dimensions still prevent infeasible visits.
    priority_scale = 1_000_000
    for stop_id, score in zip(stop_ids, benefit):
        index = manager.NodeToIndex(indexes[stop_id])
        routing.AddDisjunction([index], max(1, int(round(float(score) * priority_scale))))

    params = pywrapcp.DefaultRoutingSearchParameters()
    params.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PARALLEL_CHEAPEST_INSERTION
    params.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    params.time_limit.FromSeconds(int(time_limit_seconds))
    params.log_search = False
    solution = routing.SolveWithParameters(params)
    if solution is None:
        raise VRPInputError("OR-Tools found no feasible route assignment for the supplied fleet and constraints")

    time_dimension = routing.GetDimensionOrDie("RouteTime")
    load_dimension = routing.GetDimensionOrDie("Consultations")
    routes, visited = [], set()
    total_time, total_distance, total_consultations = 0.0, 0.0, 0
    for vehicle_index, vehicle_id in enumerate(vehicle_ids):
        index = routing.Start(vehicle_index)
        route_nodes = [node_ids[manager.IndexToNode(index)]]
        route_stops = []
        while not routing.IsEnd(index):
            node = manager.IndexToNode(index)
            next_index = solution.Value(routing.NextVar(index))
            next_node = manager.IndexToNode(next_index)
            if node_ids[node] in stop_position:
                route_stops.append(node_ids[node])
                visited.add(node_ids[node])
            index = next_index
            route_nodes.append(node_ids[next_node])
        route_time = solution.Value(time_dimension.CumulVar(routing.End(vehicle_index))) / scale
        route_load = solution.Value(load_dimension.CumulVar(routing.End(vehicle_index)))
        route_distance = sum(
            distance[ indexes[a], indexes[b] ]
            for a, b in zip(route_nodes[:-1], route_nodes[1:])
            if np.isfinite(distance[indexes[a], indexes[b]])
        )
        routes.append({
            "vehicle_id": vehicle_id,
            "depot_id": route_nodes[0],
            "route_node_ids": route_nodes,
            "stop_ids": route_stops,
            "estimated_route_minutes": round(float(route_time), 2),
            "estimated_distance_km": round(float(route_distance), 2),
            "consultations_assigned": int(route_load),
            "consultations_capacity": int(capacities[vehicle_index]),
            "daily_time_limit_min": float(route_limits[vehicle_index] / scale),
            "feasible": route_time <= route_limits[vehicle_index] / scale + 1e-6 and route_load <= capacities[vehicle_index],
        })
        total_time += float(route_time)
        total_distance += float(route_distance)
        total_consultations += int(route_load)

    dropped = [stop_id for stop_id in stop_ids if stop_id not in visited]
    return {
        "solver": "OR-Tools RoutingModel prize-collecting CVRP",
        "status": "feasible",
        "routes": routes,
        "visited_stop_ids": [stop_id for stop_id in stop_ids if stop_id in visited],
        "unserved_stop_ids": dropped,
        "summary": {
            "vehicle_count": len(vehicles),
            "candidate_stop_count": len(stop_ids),
            "served_stop_count": len(visited),
            "unserved_stop_count": len(dropped),
            "consultations_assigned": total_consultations,
            "estimated_route_minutes_total": round(total_time, 2),
            "estimated_distance_km_total": round(total_distance, 2),
            "objective_value_scaled": int(solution.ObjectiveValue()),
            "all_routes_feasible": all(route["feasible"] for route in routes),
        },
        "priority_model": {
            "benefit": "estimated_consultations * (1 + vulnerability_weight*vulnerability + access_weight*normalized_access_minutes)",
            "vulnerability_weight": float(vulnerability_weight),
            "access_weight": float(access_weight),
            "travel_cost": "estimated_time_minutes + 0.1 * estimated_distance_km, centi-unit integer scaling",
            "dropped_stop_penalty_scale": priority_scale,
        },
        "data_status": "travel times/distances, demand, vulnerability and consultation durations are caller-provided; synthetic or estimated inputs must remain labelled as such",
    }

"""Spatial permutation diagnostics over documented commune polygons.

Boundary geometry comes from the project GeoJSON sourced to OSM / communes.pages.dev,
not an official HCP boundary product. Travel times remain model estimates.
"""
from __future__ import annotations
import json
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
from shapely.geometry import shape


def _key(value: str) -> str:
    text = unicodedata.normalize('NFKD', str(value)).encode('ascii', 'ignore').decode('ascii').casefold()
    return re.sub(r'[^a-z0-9]', '', text)


def _row_standardize(weights: np.ndarray) -> np.ndarray:
    sums = weights.sum(axis=1)
    out = weights.astype(float).copy()
    nonzero = sums > 0
    out[nonzero] /= sums[nonzero, None]
    return out


def moran_global(values, weights, permutations=999, seed=2026):
    x = np.asarray(values, dtype=float)
    w = np.asarray(weights, dtype=float)
    if x.ndim != 1 or w.shape != (len(x), len(x)) or len(x) < 3:
        raise ValueError('Moran requires a vector and a matching square weights matrix (n>=3).')
    if not np.isfinite(x).all() or np.allclose(x, x[0]):
        raise ValueError('Moran requires finite values with non-zero variance.')
    if permutations < 99:
        raise ValueError('Use at least 99 permutations for a useful diagnostic.')
    w = _row_standardize(w)
    z = x - x.mean()
    denom = float(z @ z)
    s0 = float(w.sum())
    if s0 <= 0 or denom <= 0:
        raise ValueError('The spatial weights have no connected pairs or values are constant.')
    scale = len(x) / s0
    observed = float(scale * (z @ w @ z) / denom)
    rng = np.random.default_rng(seed)
    null = np.empty(permutations, dtype=float)
    for i in range(permutations):
        zp = rng.permutation(z)
        null[i] = scale * float(zp @ w @ zp) / denom
    center = float(null.mean())
    p = (1 + int(np.count_nonzero(np.abs(null - center) >= abs(observed - center)))) / (permutations + 1)
    return {'moran_i': observed, 'permutation_p_two_sided': p, 'permutations': permutations,
            'permutation_null_mean': center, 'permutation_null_sd': float(null.std(ddof=1)),
            'n': len(x), 's0_row_standardized': s0}


def _bh_adjust(p_values):
    p = np.asarray(p_values, float)
    n = len(p)
    order = np.argsort(p)
    ranked = p[order] * n / np.arange(1, n + 1)
    adjusted = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(n, float)
    out[order] = np.minimum(adjusted, 1.0)
    return out


def local_moran_permutation(values, weights, permutations=999, seed=2026):
    x = np.asarray(values, dtype=float)
    w = _row_standardize(np.asarray(weights, dtype=float))
    z = (x - x.mean()) / x.std(ddof=1)
    n = len(x); rng = np.random.default_rng(seed)
    lag = w @ z
    observed = z * lag
    pvals = np.ones(n, dtype=float)
    for i in range(n):
        neighbors = np.flatnonzero(w[i] > 0)
        if not len(neighbors):
            continue
        pool = np.delete(z, i)
        draws = np.empty(permutations)
        for r in range(permutations):
            sample = rng.choice(pool, size=len(neighbors), replace=False)
            draws[r] = z[i] * sample.mean()
        pvals[i] = (1 + np.count_nonzero(np.abs(draws) >= abs(observed[i]))) / (permutations + 1)
    adjusted = _bh_adjust(pvals)
    output=[]
    for i in range(n):
        quadrant = 'haut-haut' if z[i] >= 0 and lag[i] >= 0 else 'bas-bas' if z[i] < 0 and lag[i] < 0 else 'haut-bas' if z[i] >= 0 else 'bas-haut'
        output.append({'moran_local': float(observed[i]), 'z_standardise': float(z[i]), 'retard_spatial_standardise': float(lag[i]),
            'quadrant': quadrant, 'p_permutation': float(pvals[i]), 'p_bh': float(adjusted[i]),
            'significatif_bh_05': bool(adjusted[i] <= .05), 'voisins': int(np.count_nonzero(w[i]))})
    return output


def spatial_association(zones: pd.DataFrame, sites: pd.DataFrame, distances: pd.DataFrame,
                        permutations=999, seed=2026, project_root: Path | None = None):
    root = project_root or Path(__file__).resolve().parents[2]
    geometry_path = root / 'data' / 'v3_sources' / 'communes_45_indicateurs.geojson'
    source = json.loads(geometry_path.read_text(encoding='utf-8'))
    features = source.get('features', [])
    geoms = {_key(f['properties']['commune']): shape(f['geometry']) for f in features}
    if len(geoms) != len(features):
        raise ValueError('Duplicate commune geometry names in source boundaries.')
    invalid = [key for key, geom in geoms.items() if not geom.is_valid]
    if invalid:
        raise ValueError(f'Invalid commune boundary geometries: {invalid[:5]}')
    z = zones.copy(); z['_key'] = z.zone_name.map(_key)
    z = z[z._key.isin(geoms)].sort_values('zone_id').reset_index(drop=True)
    if len(z) < 3:
        raise ValueError('Fewer than three commune polygons matched the modeled zones.')
    polygon = [geoms[k] for k in z._key]
    n = len(z); weights = np.zeros((n,n), dtype=float)
    for i in range(n):
        for j in range(i+1,n):
            if polygon[i].touches(polygon[j]): weights[i,j] = weights[j,i] = 1.0
    islands = [str(z.zone_id.iloc[i]) for i in range(n) if weights[i].sum() == 0]
    if not (weights.sum() > 0):
        raise ValueError('No Queen-contiguous commune neighbors found in boundary data.')
    existing = set(sites.loc[sites.statut.astype(str).str.casefold().eq('existant'), 'site_id'].astype(str))
    time = distances[distances.site_id.astype(str).isin(existing)].groupby('zone_id').temps_min.min()
    variables = {
        'indice_vulnerabilite_proxy': pd.to_numeric(z.ivs_demo, errors='coerce').to_numpy(float),
        'temps_min_estime_structure_existante': pd.to_numeric(z.zone_id.map(time), errors='coerce').to_numpy(float),
    }
    results={}
    locals_out={}
    for k, values in variables.items():
        finite = np.isfinite(values)
        if not finite.all():
            ids = np.flatnonzero(finite); w = weights[np.ix_(ids, ids)]; v = values[finite]
        else:
            ids = np.arange(n); w = weights; v = values
        global_result=moran_global(v,w,permutations,seed)
        local=local_moran_permutation(v,w,permutations,seed+1)
        global_result['n_islands'] = int(sum(w[i].sum() == 0 for i in range(len(v))))
        results[k]=global_result
        locals_out[k]=[{'zone_id':str(z.zone_id.iloc[int(ids[i])]),'zone_name':str(z.zone_name.iloc[int(ids[i])]),**local[i]} for i in range(len(ids))]
    return {'method':'Queen contiguity; row-standardized global and local Moran permutation diagnostics',
        'permutation_seed':seed,'permutations':permutations,'global':results,'local':locals_out,
        'isolated_communes':islands,'source':{'path':'data/v3_sources/communes_45_indicateurs.geojson',
        'boundary_provenance':source.get('name'),'boundary_status':'OSM-derived, not official administrative geometry',
        'vulnerability':'project ICV proxy; not official HCP IVS','travel_time':'minimum estimated time to existing sites; not observed'},
        'warning':'Exploratory ecological association only. Boundary geometry and access times are uncertain; permutation p-values do not establish causal effects. Local p-values are Benjamini-Hochberg adjusted.'}

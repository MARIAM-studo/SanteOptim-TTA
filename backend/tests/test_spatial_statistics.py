import numpy as np
from services.spatial_statistics import moran_global, local_moran_permutation
from fastapi.testclient import TestClient
from main import app


def test_moran_permutation_is_reproducible_and_local_tests_are_adjusted():
    values=np.array([0., 0.1, 0.2, 1., 1.1, 1.2])
    weights=np.zeros((6,6))
    for a,b in ((0,1),(1,2),(3,4),(4,5)):
        weights[a,b]=weights[b,a]=1
    one=moran_global(values,weights,permutations=199,seed=12)
    two=moran_global(values,weights,permutations=199,seed=12)
    assert one == two and np.isfinite(one['moran_i'])
    local=local_moran_permutation(values,weights,permutations=99,seed=12)
    assert len(local)==6 and all(0 < r['p_bh'] <= 1 for r in local)


def test_spatial_association_api_uses_flagged_data_status():
    response=TestClient(app).get('/api/statistics/spatial-association?permutations=99&seed=9')
    assert response.status_code==200, response.text
    data=response.json()
    assert data['source']['boundary_status'].startswith('OSM-derived')
    assert data['global']['indice_vulnerabilite_proxy']['n'] >= 40
    assert 'not observed' in data['source']['travel_time']

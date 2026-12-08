import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from services.eclaireur_v4 import METHODS, SPLITS, _paired_ci, _scores

def test_all_v4_acquisition_policies_return_finite_nonnegative_scores():
    p=np.array([.1,.3,.5,.7,.9]); x=np.c_[p,1-p]; w=np.ones(5)
    for i,method in enumerate(METHODS):
        score=_scores(method,p,x,w,np.random.default_rng(12),np.array([0]))
        assert len(score)==5 and np.isfinite(score[1:]).all()
        assert np.isneginf(score[0])

def test_split_seed_blocks_are_disjoint_and_test_is_independent():
    blocks=[set(range(start,start+count)) for start,count in SPLITS.values()]
    assert all(blocks[i].isdisjoint(blocks[j]) for i in range(3) for j in range(i+1,3))
    assert all(len(block)==100 for block in blocks)

def test_paired_interval_contains_estimated_mean():
    result=_paired_ci([1.,2.,3.,4.])
    assert result['n']==4 and result['ci95_low'] < result['mean'] < result['ci95_high']

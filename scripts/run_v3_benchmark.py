"""Reproduce the four-arm V3 ECLAIREUR benchmark."""
from __future__ import annotations
import argparse
from pathlib import Path
import sys

BACKEND=Path(__file__).resolve().parents[1]/"backend"
sys.path.insert(0,str(BACKEND))
from services.eclaireur_v3 import run_four_strategy_benchmark

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--seeds",type=int,default=100)
    parser.add_argument("--first-seed",type=int,default=1000)
    parser.add_argument("--mobile-units",type=int,default=1,choices=(1,2))
    args=parser.parse_args()
    result=run_four_strategy_benchmark(args.seeds,args.first_seed,args.mobile_units)
    print({"seeds":result["seeds"],"summary_path":"results/v3/eclaireur_4_strategies_summary.json",
        "per_seed_path":"results/v3/eclaireur_4_strategies_per_seed.csv"})

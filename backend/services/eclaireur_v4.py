"""V4 paired simulation and active-learning policies; synthetic labels only.

The legacy V3 simulator remains untouched. All policies share scenario seeds,
zone splits, outcome draws, service budget and fixed/mobile planning routines.
Acquisition scores are approximations; see ECLAIREUR_SCIENTIFIC_REPORT.md.
"""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import t
from sklearn.linear_model import LogisticRegression
from sklearn.isotonic import IsotonicRegression
from sklearn.preprocessing import StandardScaler
from services.eclaireur_v3 import (_sigmoid, _fit_predict, _fixed_choice,
    TOTAL_BUDGET_MMAD, MOBILE_LIFECYCLE_MMAD, _name_key)

METHODS = ["uncertainty", "entropy", "expected_model_change", "thompson",
           "upper_confidence_bound", "evsi", "decision_aware", "hybrid"]
SPLITS = {"development": (12000, 100), "validation": (22000, 100), "test": (32000, 100)}
ROOT = Path(__file__).resolve().parents[2]

def _fit(x, y, all_x, prior):
    if len(np.unique(y)) < 2:
        # Stable Bayesian shrinkage to baseline predictions when sample is one-class.
        prevalence=(float(np.sum(y))+2*float(np.mean(prior)))/(len(y)+2)
        return np.clip(0.5*prior+0.5*prevalence, .01, .99)
    scaler=StandardScaler().fit(x)
    model=LogisticRegression(C=.08,max_iter=500,solver="lbfgs",random_state=0)
    model.fit(scaler.transform(x),y)
    pred=model.predict_proba(scaler.transform(all_x))[:,1]
    # Empirical-Bayes shrinkage avoids extreme probabilities from six labels.
    return np.clip(.65*pred+.35*prior,.01,.99)

def _scores(method, p, x, weights, rng, selected):
    eps=1e-8; var=p*(1-p); ent=-(p*np.log(p+eps)+(1-p)*np.log(1-p+eps))
    # Approximate change in the regularized logistic score under either label.
    centered=x-x.mean(axis=0); grad=np.linalg.norm(centered,axis=1)*np.sqrt(var)
    # Expected value-of-information proxy: uncertainty times population-weighted
    # decision leverage (distance to 0.5, modulated by the strongest feature).
    leverage=np.abs(p-.5)+.25*np.max(np.abs(centered),axis=1)
    evsi=var*leverage*np.sqrt(np.maximum(weights,0)/max(float(np.mean(weights)),1e-9))
    if method=="uncertainty": score=var
    elif method=="entropy": score=ent
    elif method=="expected_model_change": score=grad
    elif method=="thompson": score=rng.beta(1+8*p,1+8*(1-p))
    elif method=="upper_confidence_bound": score=p+.75*np.sqrt(var)
    elif method=="evsi": score=evsi
    elif method=="decision_aware": score=evsi*(1+np.sqrt(np.maximum(weights,0)/max(float(np.mean(weights)),1e-9)))
    else:
        immediate=p*np.sqrt(np.maximum(weights,0)/max(float(np.mean(weights)),1e-9))
        score=.40*immediate+.30*var+.30*evsi
    score=np.asarray(score,float).copy(); score[selected]=-np.inf
    return score

def _paired_ci(values):
    a=np.asarray(values,float); n=len(a); mean=float(np.mean(a))
    h=float(t.ppf(.975,n-1)*np.std(a,ddof=1)/np.sqrt(n)) if n>1 else 0.
    return {"mean":mean,"ci95_low":mean-h,"ci95_high":mean+h,"n":n}

def _load():
    from services.geospatial_v3 import DEMAND_FILE, MATRIX_FILE
    from services.data_loader import load_all
    zones,sites,_,_=load_all(); dem=pd.read_csv(DEMAND_FILE,encoding="utf-8-sig",dtype={"douar_id":str})
    mat=pd.read_csv(MATRIX_FILE,encoding="utf-8-sig",dtype={"douar_id":str,"site_id":str})
    zones=zones.copy(); zones["_key"]=zones.zone_name.map(_name_key); dem["_key"]=dem.commune.map(_name_key)
    dem=dem.merge(zones[["zone_id","zone_name","population","ivs_demo","taux_pauvrete_pct","_key"]],on="_key",how="left")
    if dem.zone_id.isna().any(): raise ValueError("Douars commune join failed")
    cand=sites[sites.statut.astype(str).str.casefold().eq("candidat")].copy()
    cids=cand.site_id.astype(str).tolist(); existing=sites[sites.statut.astype(str).str.casefold().eq("existant")].site_id.astype(str).tolist()
    ca=mat[mat.site_id.astype(str).isin(cids)].pivot(index="douar_id",columns="site_id",values="roundtrip_time_min_network").reindex(index=dem.douar_id.astype(str),columns=cids).fillna(np.inf).le(60)
    ex=mat[mat.site_id.astype(str).isin(existing)].pivot(index="douar_id",columns="site_id",values="roundtrip_time_min_network").reindex(index=dem.douar_id.astype(str)).le(60).fillna(False).any(axis=1).to_numpy()
    dep=existing[0] if existing else ""
    eligible=mat[mat.site_id.astype(str).eq(dep)].set_index("douar_id").roundtrip_time_min_network.reindex(dem.douar_id.astype(str)).le(480).fillna(False).to_numpy().copy()
    eligible &= dem.demand_entity_type.eq("source_douar").to_numpy()
    iv=dem.ivs_demo.to_numpy(float); iv=(iv-np.nanmean(iv))/(np.nanstd(iv)+1e-9)
    pv=dem.taux_pauvrete_pct.to_numpy(float); pv=(pv-np.nanmean(pv))/(np.nanstd(pv)+1e-9)
    return dem,cand,ca,ex,eligible,np.c_[_sigmoid(iv),_sigmoid(pv)]

def run_scientific_benchmark(replicates=100, mobile_units=1):
    if replicates<100 or replicates>500: raise ValueError("replicates must be between 100 and 500")
    if mobile_units not in (1,2): raise ValueError("mobile_units must be 1 or 2")
    d,candidates,access,base,eligible,x=_load(); w=d.population_2024.to_numpy(float); w=np.nan_to_num(w); w=w/max(w.sum(),1)
    # Non-overlapping seed blocks ensure the method is selected only on validation.
    records=[]; calibration_store={split:{f"M_{method}":[] for method in METHODS} for split in ("validation","test")}; m=min(6,int(eligible.sum())); total_mobile=mobile_units*MOBILE_LIFECYCLE_MMAD
    for split,(start,n) in SPLITS.items():
      for seed in range(start,start+replicates):
        rng=np.random.default_rng(seed); noise=rng.normal(0,.45,len(d)); truth=_sigmoid(-1.15+1.6*x[:,0]+.6*x[:,1]+noise); y=rng.binomial(1,truth)
        split_rng=np.random.default_rng(seed+91337); order=split_rng.permutation(len(d)); test=order[:max(1,round(.2*len(d)))]; pool=order[max(1,round(.2*len(d))):]
        pool=pool[eligible[pool]]; prior=_sigmoid(-1.15+1.6*x[:,0]+.6*x[:,1]); methods={"random":rng.choice(pool,size=min(m,len(pool)),replace=False)}
        for method in METHODS:
            selected=[]
            for _ in range(min(m,len(pool))):
                pred=_fit(x[selected],y[selected],x,prior) if selected else prior.copy()
                score=_scores(method,pred,x,w,rng,np.asarray(selected,dtype=int)); score[~np.isin(np.arange(len(d)),pool)]=-np.inf
                selected.append(int(np.argmax(score)))
            methods[method]=np.asarray(selected,int)
        methods["legacy_eclaireur"]=pool[np.argsort((prior*(1-prior)*(1+2*(.5*x[:,0]+.5*x[:,1])))[pool])[-min(m,len(pool)):]]
        for arm,sel in [("A_fixed_only",np.array([],int)),("B_fixed_mobile_no_learning",np.array([],int)),("C_random_learning",methods["random"]),("D_legacy_eclaireur",methods["legacy_eclaireur"])] + [(f"M_{k}",v) for k,v in methods.items() if k!="random"]:
            learned=arm in ("C_random_learning","D_legacy_eclaireur") or arm.startswith("M_")
            pred=_fit(x[sel],y[sel],x,prior) if learned and len(sel) else prior.copy()
            # Optimize budgeted fixed sites; mobile survey visits also provide service.
            mobile=arm!="A_fixed_only"; fixed_budget=TOTAL_BUDGET_MMAD-(total_mobile if mobile else 0)
            risk=pred*(.7+x[:,0]); picked,remaining,covered=_fixed_choice(list(candidates.itertuples()),w,risk,access,fixed_budget,base.copy())
            served=covered.copy()
            if mobile:
                served[sel]=True; available=eligible.copy(); available[sel]=False
                slots=max(0,6*mobile_units-len(sel)); scores=w*risk*(~served)*available
                picks=np.argsort(np.where(available,scores,-1))[-min(slots,int(available.sum())):] if slots else []
                served[np.asarray(picks,dtype=int)]=True
            benefit=float(np.sum(w*truth*served)); cov=float(w[served].sum())
            # Proper held-out probability metrics and calibration summaries.
            br=float(np.average((pred[test]-y[test])**2,weights=w[test])); mae=float(np.average(abs(pred[test]-truth[test]),weights=w[test])); rmse=float(np.sqrt(np.average((pred[test]-truth[test])**2,weights=w[test])))
            if split in calibration_store and arm in calibration_store[split]:
                calibration_store[split][arm].append((pred[test].copy(),y[test].copy(),w[test].copy()))
            bins=np.minimum((pred[test]*10).astype(int),9); calib=float(np.average([abs(np.average(pred[test][bins==b])-np.average(y[test][bins==b])) for b in np.unique(bins)],weights=[np.sum(w[test][bins==b]) for b in np.unique(bins)]))
            beta_var=np.full(len(d),1/12,dtype=float)
            for idx in sel:
                aa=1+int(y[idx]); bb=2-int(y[idx]); beta_var[idx]=aa*bb/(((aa+bb)**2)*(aa+bb+1))
            records.append({"split":split,"seed":seed,"arm":arm,"brier":br,"mae_latent":mae,"rmse_latent":rmse,"calibration_error_ece":calib,"coverage":cov,"decision_benefit":benefit,"equity_q10":float(np.quantile([float(w[ix][served[ix]].sum()/max(w[ix].sum(),1e-12)) for _,ix in d.groupby("commune").groups.items()],.1)),"local_beta_variance_reduction_no_transfer":float(1/12-np.average(beta_var,weights=w)),"predictive_dispersion_change_not_epistemic":float(np.average(pred*(1-pred),weights=w)-np.average(prior*(1-prior),weights=w)),"total_cost_mmad":float(TOTAL_BUDGET_MMAD-remaining),"sampled_count":len(sel),"sites":"|".join(picked)})
    raw=pd.DataFrame(records)
    val=raw[raw.split.eq("validation")]; scores=val.groupby("arm").decision_benefit.mean(); candidates_method=[f"M_{m}" for m in METHODS]; selected_method=max(candidates_method,key=lambda a:float(scores.get(a,-np.inf)))
    # Post-hoc calibration is fit only on validation held-out predictions, then frozen for test.
    def concatenate(split,arm):
        rows=calibration_store[split][arm]
        return tuple(np.concatenate([row[i] for row in rows]) for i in range(3))
    pv,yv,wv=concatenate("validation",selected_method); pt,yt,wt=concatenate("test",selected_method)
    calibrators={"raw":lambda p:p}
    if len(np.unique(yv))>1:
        logit=lambda p:np.log(np.clip(p,1e-5,1-1e-5)/(1-np.clip(p,1e-5,1-1e-5)))
        platt=LogisticRegression(C=1.0,max_iter=500).fit(logit(pv).reshape(-1,1),yv,sample_weight=wv)
        calibrators["platt_validation_fit"]=lambda p:platt.predict_proba(logit(p).reshape(-1,1))[:,1]
        iso=IsotonicRegression(out_of_bounds="clip").fit(pv,yv,sample_weight=wv)
        calibrators["isotonic_validation_fit"]=lambda p:iso.predict(p)
    calibration_test={}
    for name,fn in calibrators.items():
        cp=np.clip(fn(pt),0,1); calibration_test[name]={"brier_binary":float(np.average((cp-yt)**2,weights=wt)),"calibration_error_ece":float(np.average([abs(np.average(cp[np.minimum((cp*10).astype(int),9)==b],weights=wt[np.minimum((cp*10).astype(int),9)==b])-np.average(yt[np.minimum((cp*10).astype(int),9)==b],weights=wt[np.minimum((cp*10).astype(int),9)==b])) for b in np.unique(np.minimum((cp*10).astype(int),9))],weights=[np.sum(wt[np.minimum((cp*10).astype(int),9)==b]) for b in np.unique(np.minimum((cp*10).astype(int),9))]))}
    # Paired test set: compare selected method with random, no learning, and legacy.
    test=raw[raw.split.eq("test")].pivot(index="seed",columns="arm",values="decision_benefit")
    comparisons={}
    for label,against in [("selected_vs_random","C_random_learning"),("selected_vs_no_learning","B_fixed_mobile_no_learning"),("selected_vs_legacy","D_legacy_eclaireur")]: comparisons[label]=_paired_ci((test[selected_method]-test[against]).to_numpy())
    test_rows=raw[(raw.split=="test")&raw.arm.isin([selected_method,"C_random_learning","B_fixed_mobile_no_learning","D_legacy_eclaireur","A_fixed_only"])]
    summary={"method":"paired V4 synthetic benchmark; independent seed blocks; same scenario outcomes and budget per arm","selected_method":selected_method,"replicates_per_split":replicates,"split_seed_ranges":{k:[v[0],v[0]+replicates-1] for k,v in SPLITS.items()},"budget_global_mmad":TOTAL_BUDGET_MMAD,"horizon_years":5,"mobile_units":mobile_units,"acquisition_methods":METHODS,"validation_mean_decision_benefit":{str(k):float(v) for k,v in scores.items()},"test_paired_decision_benefit_differences":comparisons,"test_metrics":test_rows.groupby("arm").mean(numeric_only=True).reset_index().to_dict("records"),"test_posthoc_calibration_selected_method":calibration_test,"selection_bias_diagnostics":{"random_sampling":"known uniform propensity within the eligible pool; inverse propensity is constant and cannot alter the fitted likelihood","deterministic_active_policies":"zero inclusion probability for many eligible points; positivity fails, so IPW/AIPW effects are not identifiable from this design and no fabricated correction is applied"},"test_site_change_frequency_vs_B":float(np.mean([a!=b for a,b in zip(test_rows[test_rows.arm==selected_method].sort_values("seed").sites,test_rows[test_rows.arm=="B_fixed_mobile_no_learning"].sort_values("seed").sites)])),"data_status":"covariates partly proxy-based; outcomes and latent risk synthetic; no clinical effectiveness inference","limits":["EVSI and decision-aware scores are transparent one-step proxies for expected decision leverage, not exact posterior integration over all future portfolios.","All acquisition arms use the same small sample size of six; six labels frequently produce weak or unstable classifiers.","Platt and isotonic calibrators are fit on validation held-out predictions and evaluated once on final test; these results are synthetic.","The reported local Beta variance only updates sampled units and assumes independent Bernoulli labels; it does not measure transferred model uncertainty.","MAE/RMSE compare predictions to synthetic latent probabilities; Brier compares predictions to held-out binary outcomes.","The old V3 benchmark remains unchanged and is the legacy comparator."]}
    out=ROOT/"results"/"v4"; out.mkdir(parents=True,exist_ok=True)
    raw.to_csv(out/"eclaireur_method_comparison_all.csv",index=False)
    raw[raw.split.eq("validation")].groupby("arm").mean(numeric_only=True).to_csv(out/"ECLAIREUR_METHOD_COMPARISON.csv")
    raw[raw.split.eq("test")].to_csv(out/"eclaireur_test_per_seed.csv",index=False)
    (out/"ECLAIREUR_FINAL_BENCHMARK.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
    return summary

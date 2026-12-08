"""Audit CSV avec détection de séparateur, statut des valeurs et validation croisée."""
from __future__ import annotations
import csv
import json
import sys
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'))
from services.data_loader import DataValidationError, validate

FILES={
 'data/external/chefchaouen_communes_rgph2024.csv':'observed_secondary_source',
 'data/external/ouezzane_communes_rgph2024.csv':'observed_secondary_source',
 'data/external/communes_coordonnees_wikidata.csv':'observed_source_wikidata',
 'data/external/hcp_pauvrete_multidim_2024_communes.csv':'observed_official_hcp_source',
 'data/external/etablissements_sante_essp2025_hopitaux2024.csv':'observed_msps_source',
 'data/processed/zones.csv':'observed_plus_calculated_plus_hypothetical',
 'data/processed/sites.csv':'observed_facilities_plus_hypothetical_upgrades',
 'data/processed/distances.csv':'calculated_from_coordinates_and_assumed_speeds',
 'data/processed/scenarios.csv':'hypothetical_scenarios',
 'data/processed/rgph2024_commune_demographics.csv':'official_hcp_rgph2024_derived_commune_table',
}

def read_csv(path:Path)->pd.DataFrame:
    """Infer comma/semicolon/tab separator instead of silently collapsing columns."""
    with path.open('r',encoding='utf-8-sig',newline='') as stream:
        sample=stream.read(8192)
    try: delimiter=csv.Sniffer().sniff(sample,delimiters=',;\t|').delimiter
    except csv.Error: delimiter=','
    return pd.read_csv(path,sep=delimiter,encoding='utf-8-sig',low_memory=False)

def audit()->dict:
    report=[]; tables={}; out=[]
    for rel,status in FILES.items():
        path=ROOT/rel; frame=read_csv(path); tables[rel]=frame
        key_candidates=[c for c in frame.columns if c.endswith('_id') or c in {'commune','code','code_hcp'}]
        duplicates={c:int(frame[c].duplicated().sum()) for c in key_candidates if frame[c].duplicated().any()}
        missing={str(c):int(n) for c,n in frame.isna().sum().items() if n}
        numeric=frame.select_dtypes(include='number')
        negatives={str(c):int((numeric[c]<0).sum()) for c in numeric if (numeric[c]<0).any()}
        record={'path':rel,'data_status':status,'rows':len(frame),'columns':len(frame.columns),
                'column_names':frame.columns.tolist(),'dtypes':{str(k):str(v) for k,v in frame.dtypes.items()},
                'missing_by_column':missing,'missing_cells':sum(missing.values()),
                'duplicate_full_rows':int(frame.duplicated().sum()),'duplicate_keys':duplicates,
                'negative_numeric_counts':negatives}
        out.append(record)
        report.append(f"\n== {rel} [{status}]\nrows={len(frame)} columns={len(frame.columns)}\ncolumns={frame.columns.tolist()}\nmissing={missing}\nduplicate_rows={record['duplicate_full_rows']} duplicate_keys={duplicates}\nnegative_numeric={negatives}")
    for fname,province,total in [('chefchaouen_communes_rgph2024.csv','Chefchaouen',412713),('ouezzane_communes_rgph2024.csv','Ouezzane',274577)]:
        df=tables[f'data/external/{fname}']; observed=int(pd.to_numeric(df.population_2024,errors='coerce').sum())
        report.append(f"\nRGPH {province}: {observed}; reference={total}; match={observed==total}")
    rgph=tables['data/processed/rgph2024_commune_demographics.csv']
    residence=rgph[['population_urbaine_legale_2024','population_rurale_legale_2024']]
    residence_by_commune=residence.sum(axis=1,min_count=1)
    legal=pd.to_numeric(rgph['population_legale_2024'],errors='coerce')
    hcp_checks={
        'rows_45':len(rgph)==45,
        'unique_hcp_code':not rgph['code_hcp'].duplicated().any(),
        'legal_total_687290':int(legal.sum())==687290,
        'residence_total_687290':int(residence.sum().sum())==687290,
        'residence_matches_legal_by_commune':bool(residence_by_commune.eq(legal).all()),
    }
    report.append(f"\nOfficial HCP RGPH 2024 commune checks: {hcp_checks}; "
                  f"population_municipale={int(rgph.population_municipale_2024.sum())}; "
                  f"urban_nulls={int(rgph.population_urbaine_legale_2024.isna().sum())}; "
                  f"rural_nulls={int(rgph.population_rurale_legale_2024.isna().sum())}")
    try:
        validate(tables['data/processed/zones.csv'],tables['data/processed/sites.csv'],tables['data/processed/distances.csv'])
        cross='OK'
    except DataValidationError as exc: cross=f'FAIL: {exc}'
    report.append(f"\nCross-table validation: {cross}")
    result={'project':'SanteOptim-TTA','csv_files':out,'cross_table_validation':cross,'hcp_rgph2024_checks':hcp_checks,
            'interpretation':'Missing values and zero/negative values are reported, never automatically imputed.'}
    (ROOT/'results').mkdir(exist_ok=True)
    (ROOT/'results/data_audit_report.txt').write_text('\n'.join(report),encoding='utf-8')
    (ROOT/'results/data_audit_report.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
    return result
if __name__=='__main__':
    result=audit(); print(f"Audited {len(result['csv_files'])} tables; cross-validation={result['cross_table_validation']}")
    for item in result['csv_files']:print(item['path'],item['rows'],item['columns'],'missing=',item['missing_cells'])

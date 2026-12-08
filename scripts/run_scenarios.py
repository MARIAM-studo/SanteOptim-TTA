"""
Exécute les 3 scénarios avec le MCLP (base + extension capacitaire) et enregistre les résultats.
Lancement : python scripts/run_scenarios.py  -> results/*.csv, results/*.json
Les résultats sont RECALCULÉS à chaque exécution (aucun résultat préenregistré dans l'application).
"""
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from services.data_loader import load_all  # noqa: E402
from services.indicators import dashboard_summary, priority_ranking  # noqa: E402
from services.scenarios import compare_scenarios, sensitivity  # noqa: E402

out = ROOT / "results"; out.mkdir(exist_ok=True)
z, s, d, sc = load_all()
dash = dashboard_summary(z, s, d)
json.dump(dash, open(out / "dashboard_indicators.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
cols = ["rang_priorite", "zone_id", "zone_name", "province", "zone_type", "population", "demande_simulee", "ivs_demo",
        "temps_structure_existante_min", "score_priorite", "forte_vulnerabilite"]
priority_ranking(z, d, s)[cols].to_csv(out / "priority_ranking.csv", index=False)
for cap, name in ((False, "base"), (True, "capacitaire")):
    r = compare_scenarios(z, s, d, sc, capacitaire=cap)
    df = pd.DataFrame(r["comparaison"])
    for c in ("sites_selectionnes", "zones_non_couvertes"):
        df[c] = df[c].apply(lambda v: " ".join(v))
    df.to_csv(out / f"scenarios_comparison_{name}.csv", index=False)
    json.dump(r, open(out / f"scenarios_{name}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2, default=float)
    print(f"\n=== MCLP {name} ===")
    print(df[["scenario_id", "nom", "sites_selectionnes", "cout_total_mmad", "taux_couverture_demande",
              "zones_couvertes", "zones_forte_vulnerabilite_couvertes"]].to_string(index=False))
    print("zones jamais couvertes :", r["zones_jamais_couvertes"])
sens = sensitivity(z, s, d, 40, 4)
json.dump(sens, open(out / "sensitivity.json", "w"), indent=2)
print("\nSensibilité :", sens)

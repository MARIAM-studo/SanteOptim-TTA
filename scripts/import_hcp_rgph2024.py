"""Extract the 45 target communes from the official HCP RGPH 2024 workbook.

Source files are read-only inputs. Output remains a separate, reproducible
derived table; non-applicable/unavailable symbols are preserved as nulls.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/external/hcp_rgph2024_tta_communes.xlsx"
COMMUNES = ROOT / "data/v3_sources/communes_45_indicateurs.geojson"
OUTPUT = ROOT / "data/processed/rgph2024_commune_demographics.csv"


def code_digits(value: object) -> str:
    return re.sub(r"\D", "", str(value)).lstrip("0")


def main() -> None:
    geo = json.loads(COMMUNES.read_text(encoding="utf-8"))
    targets = [f["properties"] for f in geo["features"]]
    if len(targets) != 45:
        raise ValueError(f"Expected 45 target communes, found {len(targets)}")
    target_codes = {code_digits(p["code_hcp"]): p for p in targets}
    if len(target_codes) != 45:
        raise ValueError("Target HCP commune codes are not unique")

    raw = pd.read_excel(SOURCE, sheet_name="Population", header=None, dtype=object)
    rows: dict[str, list[object]] = {}
    for _, row in raw.iterrows():
        code = code_digits(row.iloc[0])
        if code in target_codes:
            if code in rows:
                raise ValueError(f"Duplicate HCP code in workbook: {code}")
            rows[code] = row.tolist()
    missing = sorted(set(target_codes) - set(rows))
    if missing:
        raise ValueError(f"Unmatched target HCP codes: {missing}")

    def residence_values(sheet: str) -> dict[str, tuple[object, object]]:
        table = pd.read_excel(SOURCE, sheet_name=sheet, header=None, dtype=object)
        values: dict[str, tuple[object, object]] = {}
        for _, row in table.iterrows():
            code = code_digits(row.iloc[0])
            if code in target_codes:
                values[code] = (row[2], row[3])
        if set(values) != set(target_codes):
            raise ValueError(f"Incomplete commune codes in HCP sheet {sheet}")
        return values

    urban = residence_values("Population_Urbaine")
    rural = residence_values("Population_Rurale")

    records = []
    for code, props in target_codes.items():
        row = rows[code]
        # HCP columns 2-3 are legal/municipal population; 4-5 sex shares;
        # 6-21 are five-year age-band shares, all from the Population sheet.
        record: dict[str, object] = {
            "commune": props["commune"],
            "province": props["province"],
            "code_hcp": props["code_hcp"],
            "population_legale_2024": row[2],
            "population_municipale_2024": row[3],
            "population_urbaine_legale_2024": urban[code][0],
            "population_rurale_legale_2024": rural[code][0],
            "hommes_pct": row[4],
            "femmes_pct": row[5],
        }
        for col in range(6, 22):
            label = str(raw.iloc[2, col]).strip()
            record[f"age_{label.lower().replace(' ', '_').replace('-', '_')}_pct"] = row[col]
        record["statut_donnees"] = "source_officielle_HCP_RGPH2024"
        record["source_feuille"] = "Population"
        records.append(record)

    result = pd.DataFrame(records)
    # Excel's conventional markers are not numerical zeros. Preserve them as
    # null and let pandas serialize them as empty cells.
    markers = {".", "×", "-", "—", "…", "...", "X", ""}
    for col in result.columns:
        if col not in {"commune", "province", "code_hcp", "statut_donnees", "source_feuille"}:
            result[col] = result[col].map(lambda x: pd.NA if isinstance(x, str) and x.strip() in markers else x)
            result[col] = pd.to_numeric(result[col], errors="coerce")
    result["code_hcp_digits"] = result["code_hcp"].map(code_digits)
    if result["code_hcp_digits"].nunique() != 45:
        raise ValueError("Output HCP codes are not unique")
    if result["population_legale_2024"].isna().any():
        raise ValueError("Official legal population unexpectedly missing")
    by_residence = result[["population_urbaine_legale_2024", "population_rurale_legale_2024"]]
    if int(by_residence.sum().sum()) != int(result["population_legale_2024"].sum()):
        raise ValueError("Reported urban/rural totals do not reconcile to legal population")
    for _, row in result.iterrows():
        known = row["population_urbaine_legale_2024"] + row["population_rurale_legale_2024"]
        if pd.notna(known) and int(known) != int(row["population_legale_2024"]):
            raise ValueError(f"Urban/rural components do not reconcile for {row['commune']}")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    result.drop(columns="code_hcp_digits").to_csv(OUTPUT, index=False, encoding="utf-8")
    print(f"Wrote {len(result)} code-matched communes to {OUTPUT.relative_to(ROOT)}")
    print(f"Legal population sum={int(result['population_legale_2024'].sum())}; "
          f"municipal population sum={int(result['population_municipale_2024'].sum())}")
    print(f"Reported urban sum={int(result['population_urbaine_legale_2024'].sum())}; "
          f"rural sum={int(result['population_rurale_legale_2024'].sum())}")
    print(f"Source SHA256={hashlib.sha256(SOURCE.read_bytes()).hexdigest()}")
    print(f"Preserved null demographic cells={int(result.isna().sum().sum())}")


if __name__ == "__main__":
    main()

import hashlib
import importlib.util
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/import_hcp_rgph2024.py"
spec = importlib.util.spec_from_file_location("hcp_rgph_import", SCRIPT)
etl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(etl)


def test_official_rgph_extract_matches_communes_and_preserves_source(tmp_path, monkeypatch):
    source = ROOT / "data/external/hcp_rgph2024_tta_communes.xlsx"
    source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    output = tmp_path / "communes.csv"
    monkeypatch.setattr(etl, "SOURCE", source)
    monkeypatch.setattr(etl, "COMMUNES", ROOT / "data/v3_sources/communes_45_indicateurs.geojson")
    monkeypatch.setattr(etl, "OUTPUT", output)

    etl.main()

    data = pd.read_csv(output)
    assert len(data) == 45
    assert data["code_hcp"].nunique() == 45
    assert data["population_legale_2024"].sum() == 687290
    assert data["population_municipale_2024"].sum() == 684090
    assert data["population_urbaine_legale_2024"].sum() == 137158
    assert data["population_rurale_legale_2024"].sum() == 550132
    assert data[["population_urbaine_legale_2024", "population_rurale_legale_2024"]].isna().sum().sum() == 37
    assert hashlib.sha256(source.read_bytes()).hexdigest() == source_hash

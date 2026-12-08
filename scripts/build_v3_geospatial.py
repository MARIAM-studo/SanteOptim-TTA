from pathlib import Path
import sys
BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))
from services.geospatial_v3 import build_v3_artifacts
if __name__ == "__main__":
    result = build_v3_artifacts()
    print(result)

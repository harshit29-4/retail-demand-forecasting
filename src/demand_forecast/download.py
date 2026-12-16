"""Download both datasets if they are missing, and verify every checksum.

Run from the project folder: python src/demand_forecast/download.py
"""
import hashlib
import sys
import urllib.request
import zipfile
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from demand_forecast.config import RAW

HF = "https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K/resolve/main/data/"
# path inside data/raw, address, hash type, expected hash
FILES = [
    ("m5-forecasting-accuracy.zip",
     "https://zenodo.org/api/records/12636070/files/m5-forecasting-accuracy.zip/content",
     "md5", "86f57416a314197f40a17cc6fc60cbb4"),
    ("freshretailnet/train.parquet", HF + "train.parquet",
     "sha256", "6706832db892bbae4969c19d87e07975d2543d2ba7d7d4756360654785de5a3d"),
    ("freshretailnet/eval.parquet", HF + "eval.parquet",
     "sha256", "1b118840664280c6b88bffc84c80ee1f54c05d911e354b7599e5da10995e960e"),
]
M5_FILES = {
    "calendar.csv": "3ffeab2991b0c8e861d008b39ea4c95c",
    "sales_train_evaluation.csv": "b806dfc9f30a745102b708c09951f6aa",
    "sell_prices.csv": "08c591caa99e55daf3e0ccac913f7c85",
}


def file_hash(path: Path, kind: str) -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, kind).hexdigest()


def check(path: Path, kind: str, expected: str) -> None:
    if file_hash(path, kind) != expected:
        raise ValueError(f"{path} does not match its recorded checksum. Delete it and run again.")


def main() -> None:
    for name, url, kind, expected in FILES:
        path = RAW / name
        if not path.exists():
            print(f"Downloading {name}")
            path.parent.mkdir(parents=True, exist_ok=True)
            part = path.with_name(path.name + ".part")
            urllib.request.urlretrieve(url, part)
            part.replace(path)
        check(path, kind, expected)
    for name, expected in M5_FILES.items():
        path = RAW / "m5" / name
        if not path.exists():
            with zipfile.ZipFile(RAW / FILES[0][0]) as z:
                z.extract(name, RAW / "m5")
        check(path, "md5", expected)
    print("Raw data is present and matches the recorded checksums.")


if __name__ == "__main__":
    main()

"""Download the original public dataset without a paid API or credentials."""
from __future__ import annotations

import hashlib
import json
import shutil
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
DATASET = "https://www.kaggle.com/datasets/jiashenliu/515k-hotel-reviews-data-in-europe"
DOWNLOAD = "https://www.kaggle.com/api/v1/datasets/download/jiashenliu/515k-hotel-reviews-data-in-europe"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    target = RAW / "Hotel_Reviews.csv"
    provenance = RAW / "provenance.json"
    if target.exists():
        if not provenance.exists():
            raise SystemExit("CSV exists without provenance. Audit it as a manual import; do not claim it was downloaded by this script.")
        record = json.loads(provenance.read_text(encoding="utf-8"))
        if sha256(target) != record["csv_sha256"]:
            raise SystemExit("CSV changed since download. Preserve the raw data and investigate before proceeding.")
        print("Original CSV already present; SHA-256 verified.")
        return
    archive = RAW / "hotel_reviews.zip.part"
    request = urllib.request.Request(DOWNLOAD, headers={"User-Agent": "HotelOperationsLearningProject/0.1"})
    with urllib.request.urlopen(request, timeout=60) as response, archive.open("wb") as out:
        if "zip" not in response.headers.get("Content-Type", "").lower():
            raise SystemExit("Expected a ZIP file. Download the dataset from the dataset page; never save a login page as data.")
        shutil.copyfileobj(response, out)
    with zipfile.ZipFile(archive) as bundle:
        matches = [item for item in bundle.infolist() if Path(item.filename).name == "Hotel_Reviews.csv"]
        if len(matches) != 1:
            raise SystemExit("Expected exactly one Hotel_Reviews.csv in the archive.")
        partial = target.with_suffix(".csv.part")
        with bundle.open(matches[0]) as source, partial.open("wb") as out:
            shutil.copyfileobj(source, out)
        partial.replace(target)
    record = {
        "dataset_page": DATASET,
        "download_url": DOWNLOAD,
        "downloaded_at_utc": datetime.now(timezone.utc).isoformat(),
        "csv_sha256": sha256(target),
        "csv_bytes": target.stat().st_size,
        "license_note": "Microsoft's ML-For-Beginners curriculum describes this dataset as CC0. Retain the original dataset attribution and check its current data card before reuse.",
    }
    provenance.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    archive.unlink()
    print(f"Downloaded original CSV: {target.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()

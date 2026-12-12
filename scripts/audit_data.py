"""Profile the unmodified CSV. No sentiment labels or completeness guarantees."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = {
    "Hotel_Address", "Additional_Number_of_Scoring", "Review_Date", "Average_Score",
    "Hotel_Name", "Reviewer_Nationality", "Negative_Review", "Review_Total_Negative_Word_Counts",
    "Total_Number_of_Reviews", "Positive_Review", "Review_Total_Positive_Word_Counts",
    "Total_Number_of_Reviews_Reviewer_Has_Given", "Reviewer_Score", "Tags",
    "days_since_review", "lat", "lng",
}


def missing_text(series: pd.Series, placeholder: str) -> pd.Series:
    text = series.fillna("").astype(str).str.strip().str.casefold()
    return text.eq("") | text.eq(placeholder.casefold())


def profile(frame: pd.DataFrame) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    missing = EXPECTED.difference(frame.columns)
    if missing:
        raise ValueError(f"Required columns absent: {sorted(missing)}")
    dates = pd.to_datetime(frame["Review_Date"], format="%m/%d/%Y", errors="coerce")
    scores = pd.to_numeric(frame["Reviewer_Score"], errors="coerce")
    lat = pd.to_numeric(frame["lat"], errors="coerce")
    lng = pd.to_numeric(frame["lng"], errors="coerce")
    no_negative = missing_text(frame["Negative_Review"], "No Negative")
    no_positive = missing_text(frame["Positive_Review"], "No Positive")
    negative = frame["Negative_Review"].fillna("").astype(str).str.strip()
    # 'Nothing', 'none', 'all good' etc. are not reliably handled by placeholders.
    # This deliberately measures text availability, never complaint prevalence.
    working = frame.assign(
        parsed_date=dates, parsed_score=scores,
        has_negative_field_text=(~no_negative).astype(int),
        has_positive_field_text=(~no_positive).astype(int),
    )
    hotels = working.groupby(["Hotel_Name", "Hotel_Address"], dropna=False).agg(
        available_review_rows=("Hotel_Name", "size"),
        available_mean_score=("parsed_score", "mean"),
        first_review=("parsed_date", "min"), last_review=("parsed_date", "max"),
        negative_field_text_rows=("has_negative_field_text", "sum"),
        supplied_total_min=("Total_Number_of_Reviews", "min"),
        supplied_total_max=("Total_Number_of_Reviews", "max"),
    ).reset_index()
    hotels["negative_field_text_share"] = hotels["negative_field_text_rows"] / hotels["available_review_rows"]
    hotels["supplied_total_matches_available_rows"] = (
        hotels["supplied_total_min"].eq(hotels["available_review_rows"])
        & hotels["supplied_total_max"].eq(hotels["available_review_rows"])
    )
    hotels = hotels.sort_values(["available_review_rows", "Hotel_Name"], ascending=[False, True])
    monthly = working.assign(month=dates.dt.strftime("%Y-%m")).groupby("month", dropna=False).agg(
        available_review_rows=("Hotel_Name", "size"),
        available_mean_score=("parsed_score", "mean"),
    ).reset_index()
    report = {
        "source_rows": len(frame), "source_columns": len(frame.columns),
        "unexpected_columns": sorted(set(frame.columns).difference(EXPECTED)),
        "hotels_by_name_and_address": len(hotels),
        "unique_hotel_names": int(frame["Hotel_Name"].nunique()),
        "date_min": dates.min().date().isoformat() if dates.notna().any() else None,
        "date_max": dates.max().date().isoformat() if dates.notna().any() else None,
        "invalid_or_missing_dates": int(dates.isna().sum()),
        "score_min": float(scores.min()) if scores.notna().any() else None,
        "score_max": float(scores.max()) if scores.notna().any() else None,
        "missing_or_nonnumeric_scores": int(scores.isna().sum()),
        "scores_outside_zero_to_ten": int((scores.notna() & ~scores.between(0, 10)).sum()),
        "exact_duplicate_rows_after_first": int(frame.duplicated().sum()),
        "missing_negative_field_text_or_placeholder": int(no_negative.sum()),
        "missing_positive_field_text_or_placeholder": int(no_positive.sum()),
        "rows_without_either_review_text": int((no_negative & no_positive).sum()),
        "negative_field_literal_nothing_rows": int(negative.str.casefold().eq("nothing").sum()),
        "rows_missing_coordinates": int((lat.isna() | lng.isna()).sum()),
        "rows_with_out_of_range_coordinates": int(((lat.notna() & ~lat.between(-90, 90)) | (lng.notna() & ~lng.between(-180, 180))).sum()),
        "hotels_with_supplied_total_not_equal_to_available_rows": int((~hotels["supplied_total_matches_available_rows"]).sum()),
        "null_counts": {key: int(value) for key, value in frame.isna().sum().items()},
        "language_validation": "Not performed. Dataset is described as English; each selected review still needs language checking.",
        "deduplication_decision": "Raw rows retained. Exact duplicates flagged for a later documented cleaning decision; identical anonymous reviews are not necessarily the same guest.",
        "interpretation": [
            "Negative_Review is a source field, not a verified complaint label.",
            "Available rows are a historical sample, not all guests, bookings, or current hotel performance.",
            "Use Hotel_Name plus Hotel_Address as a provisional hotel key; no stable source hotel or reviewer ID is supplied.",
            "Compute review counts and means from available rows; keep scraped aggregate fields separate.",
        ],
    }
    return report, hotels, monthly


def main() -> None:
    source = ROOT / "data" / "raw" / "Hotel_Reviews.csv"
    if not source.exists():
        raise SystemExit("First run: python scripts/download_data.py")
    frame = pd.read_csv(source)
    report, hotels, monthly = profile(frame)
    output = ROOT / "reports"
    output.mkdir(parents=True, exist_ok=True)
    (output / "data_audit.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    hotels.to_csv(output / "hotel_summary.csv", index=False)
    monthly.to_csv(output / "monthly_coverage.csv", index=False)
    print(json.dumps({key: value for key, value in report.items() if key not in {"null_counts", "interpretation"}}, indent=2))


if __name__ == "__main__":
    main()

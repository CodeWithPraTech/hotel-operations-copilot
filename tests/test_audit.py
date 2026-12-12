"""Small artificial fixtures verify audit edge cases, not model accuracy."""
import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from audit_data import EXPECTED, missing_text, profile


def sample():
    row = dict.fromkeys(EXPECTED, 0)
    row.update(Hotel_Name="Example", Hotel_Address="Example address", Review_Date="07/15/2017",
               Reviewer_Score=8.0, Negative_Review=" No Negative ", Positive_Review="Helpful staff",
               Total_Number_of_Reviews=100, lat=51.5, lng=-0.1)
    return row


class AuditTests(unittest.TestCase):
    def test_placeholders_and_actual_text(self):
        result = missing_text(pd.Series([None, "", "  ", "NO NEGATIVE", "Nothing", "Dirty room"]), "No Negative")
        self.assertEqual(result.tolist(), [True, True, True, True, False, False])

    def test_exact_duplicates_flagged_but_preserved(self):
        row = sample()
        report, hotels, months = profile(pd.DataFrame([row, row]))
        self.assertEqual(report["exact_duplicate_rows_after_first"], 1)
        self.assertEqual(report["source_rows"], 2)
        self.assertEqual(int(hotels["available_review_rows"].sum()), 2)
        self.assertEqual(int(months["available_review_rows"].sum()), 2)
        self.assertEqual(report["hotels_with_supplied_total_not_equal_to_available_rows"], 1)

    def test_bad_dates_scores_and_coordinates_remain_visible(self):
        bad = sample()
        bad.update(Review_Date="not-a-date", Reviewer_Score=11, lat=95)
        report, _, months = profile(pd.DataFrame([sample(), bad]))
        self.assertEqual(report["invalid_or_missing_dates"], 1)
        self.assertEqual(report["scores_outside_zero_to_ten"], 1)
        self.assertEqual(report["rows_with_out_of_range_coordinates"], 1)
        self.assertEqual(int(months["available_review_rows"].sum()), 2)

    def test_incomplete_schema_fails_instead_of_silent_analysis(self):
        with self.assertRaisesRegex(ValueError, "Required columns absent"):
            profile(pd.DataFrame([{"Hotel_Name": "Example"}]))


if __name__ == "__main__":
    unittest.main()

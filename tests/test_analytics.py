"""Unit tests for analytics report generation using a fixture CSV."""

import unittest
import tempfile
import shutil
import csv
from pathlib import Path

from scraper.analytics import generate_report, AnalyticsError


FIXTURE_ROWS = [
    {"text": "Short one.", "author": "Alice", "tags": "wisdom",
     "scraped_at": "2026-06-01T10:00:00", "record_hash": "h1"},
    {"text": "A somewhat longer quote here.", "author": "Bob", "tags": "wisdom, life",
     "scraped_at": "2026-06-01T10:00:00", "record_hash": "h2"},
    {"text": "Another quote by Alice for testing top author counts.", "author": "Alice", "tags": "life",
     "scraped_at": "2026-06-02T10:00:00", "record_hash": "h3"},
]

NEWS_FIXTURE_ROWS = [
    {"headline": "Show HN: a cool new tool", "link": "https://example.com/a", "rank": "1",
     "points": "200", "comments": "50", "scraped_at": "2026-06-01T09:00:00", "record_hash": "n1"},
    {"headline": "Ask HN: best practices for data pipelines", "link": "https://example.com/b", "rank": "2",
     "points": "80", "comments": "120", "scraped_at": "2026-06-01T09:00:00", "record_hash": "n2"},
    {"headline": "Job posting with no engagement", "link": "https://example.com/c", "rank": "3",
     "points": "0", "comments": "0", "scraped_at": "2026-06-01T09:00:00", "record_hash": "n3"},
]


class TestAnalytics(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _write_fixture_csv(self, rows, filename="fixture.csv"):
        path = Path(self.tmpdir) / filename
        if rows:
            fieldnames = list(rows[0].keys())
            with open(path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)
        else:
            path.touch()
        return path

    def test_report_total_record_count(self):
        path = self._write_fixture_csv(FIXTURE_ROWS)
        report = generate_report(str(path))
        self.assertEqual(report["total_records"], 3)

    def test_report_top_authors(self):
        path = self._write_fixture_csv(FIXTURE_ROWS)
        report = generate_report(str(path))
        self.assertEqual(report["unique_authors"], 2)
        self.assertEqual(report["top_authors"]["Alice"], 2)
        self.assertEqual(report["top_authors"]["Bob"], 1)

    def test_report_runs_count(self):
        path = self._write_fixture_csv(FIXTURE_ROWS)
        report = generate_report(str(path))
        self.assertEqual(report["runs"], 2)

    def test_report_longest_shortest_text(self):
        path = self._write_fixture_csv(FIXTURE_ROWS)
        report = generate_report(str(path))
        self.assertEqual(report["shortest_text"], "Short one.")
        self.assertIn("Another quote by Alice", report["longest_text"])

    def test_report_top_tags(self):
        path = self._write_fixture_csv(FIXTURE_ROWS)
        report = generate_report(str(path))
        self.assertEqual(report["top_tags"]["wisdom"], 2)
        self.assertEqual(report["top_tags"]["life"], 2)

    def test_missing_file_raises(self):
        with self.assertRaises(AnalyticsError):
            generate_report(str(Path(self.tmpdir) / "does_not_exist.csv"))

    def test_empty_file_raises(self):
        path = self._write_fixture_csv([])
        with self.assertRaises(AnalyticsError):
            generate_report(str(path))

    def test_news_points_and_comments_stats(self):
        path = self._write_fixture_csv(NEWS_FIXTURE_ROWS, filename="news_fixture.csv")
        report = generate_report(str(path))

        self.assertEqual(report["avg_points"], round((200 + 80 + 0) / 3, 2))
        self.assertEqual(report["min_points"], 0)
        self.assertEqual(report["max_points"], 200)

        self.assertEqual(report["avg_comments"], round((50 + 120 + 0) / 3, 2))
        self.assertEqual(report["min_comments"], 0)
        self.assertEqual(report["max_comments"], 120)

    def test_news_top_stories_sorted_by_points(self):
        path = self._write_fixture_csv(NEWS_FIXTURE_ROWS, filename="news_fixture.csv")
        report = generate_report(str(path))

        top = report["top_stories"]
        self.assertEqual(top[0]["headline"], "Show HN: a cool new tool")
        self.assertEqual(top[0]["points"], 200)
        # Sorted descending by points
        self.assertGreaterEqual(top[0]["points"], top[1]["points"])
        self.assertGreaterEqual(top[1]["points"], top[2]["points"])


if __name__ == "__main__":
    unittest.main()

"""Offline SEEK adapter regressions: jobSearchV7 request, mapping and failures.

Every response is a handwritten synthetic fixture; no request leaves the process.
Run: PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/test_seek_source.py
"""
from __future__ import annotations

import io
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from jobs.sources import seek  # noqa: E402


def record(job_id="1001", **overrides):
    rec = {
        "id": job_id,
        "title": "Synthetic Engineer",
        "abstract": "  Build synthetic things.  ",
        "advertiser": {"name": "Synthetic Recruiting"},
        "organisation": {"name": "Synthetic Org"},
        "categories": [{"label": "Engineering - Software"},
                       {"label": "Information & Communication Technology"}],
        "location": {"displayName": {"text": "Melbourne VIC"}},
        "cjs": {"workTypes": [{"name": "Full time"}],
                "salary": {"displayValue": "$90,000 - $100,000"}},
        "listedAt": {"dateTimeUtc": "2026-01-02T03:04:05.000Z"},
        "workArrangements": [{"id": "2", "label": {"text": "Hybrid"}}],
    }
    rec.update(overrides)
    return rec


def results(jobs, total, page=1):
    return {"jobs": jobs, "pagination": {"page": page, "pageSize": seek.PAGE_SIZE,
                                         "resultCount": total}}


def http_error(code):
    return HTTPError(seek.GRAPHQL, code, "synthetic", {}, io.BytesIO(b""))


class NormalizeTests(unittest.TestCase):
    def test_maps_search_fields_to_the_stored_shape(self):
        job = seek._normalize(record(), "synthetic query")
        self.assertEqual(job["source"], "seek")
        self.assertEqual(job["source_id"], "1001")
        self.assertEqual(job["url"], "https://www.seek.com.au/job/1001")
        self.assertEqual(job["title"], "Synthetic Engineer")
        self.assertEqual(job["company"], "Synthetic Org")
        self.assertEqual(job["location"], "Melbourne VIC")
        self.assertEqual(job["salary"], "$90,000 - $100,000")
        self.assertEqual(job["work_type"], "Full time")
        self.assertEqual(job["classification"], "Engineering - Software")
        self.assertEqual(job["listing_date"], "2026-01-02T03:04:05Z")
        self.assertEqual(job["teaser"], "Build synthetic things.")
        self.assertIsNone(job["job_level"])
        self.assertEqual(job["raw"], {"query": "synthetic query", "workArrangements": {
            "data": [{"id": "2", "label": {"text": "Hybrid"}}]}})

    def test_categories_keep_only_subcategories_of_each_pair(self):
        rec = record(categories=[{"label": "Developers/Programmers"}, {"label": "ICT"},
                                 {"label": "Government - Federal"}, {"label": "Government & Defence"},
                                 {"label": "Developers/Programmers"}, {"label": "ICT"}])
        self.assertEqual(seek._normalize(rec, "q")["classification"],
                         "Developers/Programmers; Government - Federal")
        self.assertEqual(seek._normalize(record(categories=None), "q")["classification"], "")

    def test_company_falls_back_to_advertiser(self):
        for organisation in (None, {"name": None}, {"name": ""}):
            with self.subTest(organisation=organisation):
                job = seek._normalize(record(organisation=organisation), "q")
                self.assertEqual(job["company"], "Synthetic Recruiting")

    def test_missing_optional_fields_stay_empty(self):
        rec = record(cjs={"workTypes": [], "salary": {"displayValue": ""}}, listedAt=None,
                     abstract=None, workArrangements=None, location=None)
        job = seek._normalize(rec, "q")
        self.assertIsNone(job["salary"])
        self.assertEqual(job["work_type"], "")
        self.assertIsNone(job["listing_date"])
        self.assertIsNone(job["teaser"])
        self.assertIsNone(job["location"])
        self.assertEqual(job["raw"]["workArrangements"], {"data": []})

    def test_listing_date_without_fraction_is_unchanged(self):
        rec = record(listedAt={"dateTimeUtc": "2026-01-02T03:04:05Z"})
        self.assertEqual(seek._normalize(rec, "q")["listing_date"], "2026-01-02T03:04:05Z")


class SearchPageTests(unittest.TestCase):
    def call(self, daterange, response=None):
        response = response if response is not None else {"data": {"jobSearchV7": {"results": results([], 0)}}}
        with patch.object(seek, "_post_graphql", return_value=response) as post:
            value = seek.search_page("synthetic", "All Australia", 3, daterange, "visitor-1")
        return value, post.call_args.args[0]

    def test_request_carries_keywords_location_page_and_date_filter(self):
        value, payload = self.call(7)
        self.assertEqual(value, results([], 0))
        self.assertEqual(payload["operationName"], "jobSearchV7")
        self.assertIn("jobSearchV7(params: $params)", payload["query"])
        params = payload["variables"]["params"]
        intent = params["searchIntent"]
        self.assertEqual((intent["text"], intent["where"], intent["country"]),
                         ("synthetic", "All Australia", "AU"))
        self.assertEqual(intent["filter"], {"listedAt": "7d"})
        self.assertEqual(params["responseConfig"]["page"], 3)
        self.assertEqual(params["responseConfig"]["pageSize"], seek.PAGE_SIZE)
        self.assertEqual(params["responseConfig"]["representations"], ["uiV1"])
        self.assertEqual(params["searchContext"]["solVisitorId"], "visitor-1")

    def test_no_or_zero_daterange_sends_no_date_filter(self):
        for daterange in (None, 0):
            with self.subTest(daterange=daterange):
                self.assertEqual(self.call(daterange)[1]["variables"]["params"]["searchIntent"]["filter"], {})

    def test_graphql_errors_and_missing_results_raise(self):
        for response in ({"errors": [{"message": "synthetic rejection"}]},
                         {"data": {"jobSearchV7": None}}, {"data": None}, {}):
            with self.subTest(response=response), self.assertRaises(seek.SeekQueryError):
                self.call(7, response)


class FetchTests(unittest.TestCase):
    def config(self, pages=2):
        return {"seek": {"locations": ["All Australia"], "pages_per_query": pages, "daterange": 7},
                "_run_source_failures": {}}

    def run_fetch(self, config, queries, side_effect):
        with patch.object(seek, "search_page", side_effect=side_effect) as search, \
             patch.object(seek.time, "sleep"), patch("builtins.print"):
            jobs = seek.fetch(config, queries)
        return jobs, search

    def test_pages_until_result_count_and_dedupes_across_queries(self):
        first = [record(str(i)) for i in range(seek.PAGE_SIZE)]
        second = [record("19"), record("20")]
        pages = {("a", 1): results(first, 22), ("a", 2): results(second, 22, 2),
                 ("b", 1): results([record("5", title="Other title"), record("21")], 2)}
        config = self.config()
        jobs, search = self.run_fetch(config, ["a", "b"],
                                      lambda query, where, page, *_: pages[(query, page)])
        self.assertEqual(sorted(int(job["source_id"]) for job in jobs), list(range(22)))
        self.assertEqual(next(j for j in jobs if j["source_id"] == "5")["title"], "Synthetic Engineer")
        self.assertEqual(search.call_count, 3)
        visitors = {call.args[4] for call in search.call_args_list}
        self.assertEqual(len(visitors), 1)
        self.assertEqual(config["_run_source_failures"], {})

    def test_empty_page_stops_without_failure(self):
        config = self.config()
        jobs, search = self.run_fetch(config, ["a"], [results([], 0)])
        self.assertEqual(jobs, [])
        self.assertEqual(search.call_count, 1)
        self.assertEqual(config["_run_source_failures"], {})

    def test_request_failures_mark_source_failed_and_continue(self):
        for error in (http_error(403), http_error(400), URLError("synthetic offline"),
                      TimeoutError("synthetic"), seek.SeekQueryError("synthetic"),
                      ValueError("synthetic bad JSON")):
            with self.subTest(error=type(error).__name__):
                config = self.config()
                jobs, search = self.run_fetch(config, ["a", "b"],
                                              [error, results([record("7")], 1)])
                self.assertEqual([job["source_id"] for job in jobs], ["7"])
                self.assertEqual(search.call_count, 2)
                self.assertEqual(config["_run_source_failures"], {"seek": True})

    def test_records_without_id_are_skipped(self):
        config = self.config(pages=1)
        jobs, _ = self.run_fetch(config, ["a"], [results([record(""), "bad", record("8")], 3)])
        self.assertEqual([job["source_id"] for job in jobs], ["8"])


class DetailTests(unittest.TestCase):
    def test_detail_uses_shared_graphql_post(self):
        body = {"data": {"jobDetails": {"job": {"content": "<p>Synthetic body</p>", "abstract": "Short"}}}}
        with patch.object(seek, "_post_graphql", return_value=body) as post:
            self.assertEqual(seek.fetch_detail("1001"), "Synthetic body\n\nShort")
        self.assertEqual(post.call_args.args[0]["variables"], {"jobId": "1001"})
        with patch.object(seek, "_post_graphql", side_effect=http_error(403)):
            self.assertIsNone(seek.fetch_detail("1001"))


if __name__ == "__main__":
    unittest.main()

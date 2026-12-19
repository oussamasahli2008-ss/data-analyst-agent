import unittest

from main import _describe, _filter, _parse_csv, _sum_by_group

SAMPLE = """country,product,amount
مسؤول,لابتوب,1200
مسؤول,فأرة,25
ضيف,لابتوب,800
ضيف,شاشة,300
"""

TRAP = """country,amount
أ,10
ب,غير رقمي
,5
"""


class TestParse(unittest.TestCase):
    def test_parse_sample(self):
        columns, rows = _parse_csv(SAMPLE)
        self.assertEqual(columns, ["country", "product", "amount"])
        self.assertEqual(len(rows), 4)

    def test_parse_no_header(self):
        with self.assertRaises(ValueError):
            _parse_csv("")


class TestDescribe(unittest.TestCase):
    def test_types(self):
        columns, rows = _parse_csv(SAMPLE)
        result = _describe(columns, rows)
        types = {c["column"]: c["type"] for c in result["columns"]}
        self.assertEqual(types["amount"], "numeric")
        self.assertEqual(types["country"], "text")
        self.assertEqual(result["rows"], 4)

    def test_trap_non_numeric_column_is_text(self):
        columns, rows = _parse_csv(TRAP)
        result = _describe(columns, rows)
        types = {c["column"]: c["type"] for c in result["columns"]}
        self.assertEqual(types["amount"], "text")


class TestFilter(unittest.TestCase):
    def setUp(self):
        _, self.rows = _parse_csv(SAMPLE)

    def test_equals(self):
        result = _filter(self.rows, "country", "equals", "مسؤول", 50)
        self.assertEqual(result["total_matching"], 2)

    def test_contains(self):
        result = _filter(self.rows, "product", "contains", "لابتوب", 50)
        self.assertEqual(result["total_matching"], 2)

    def test_numeric_gt(self):
        result = _filter(self.rows, "amount", "gt", "100", 50)
        self.assertEqual(result["total_matching"], 3)

    def test_numeric_on_text_fails(self):
        with self.assertRaises(ValueError):
            _filter(self.rows, "country", "gt", "100", 50)

    def test_truncation(self):
        result = _filter(self.rows, "country", "contains", "", 1)
        self.assertEqual(result["total_matching"], 4)
        self.assertTrue(result["truncated"])
        self.assertEqual(len(result["rows"]), 1)


class TestSumByGroup(unittest.TestCase):
    def test_sum(self):
        _, rows = _parse_csv(SAMPLE)
        result = _sum_by_group(rows, "country", "amount")
        groups = {g["group"]: g for g in result["groups"]}
        self.assertEqual(groups["مسؤول"]["sum"], 1225.0)
        self.assertEqual(groups["ضيف"]["sum"], 1100.0)
        self.assertEqual(result["groups"][0]["group"], "مسؤول")

    def test_skips_non_numeric_and_blank_group(self):
        _, rows = _parse_csv(TRAP)
        result = _sum_by_group(rows, "country", "amount")
        self.assertEqual(result["rows_skipped_non_numeric"], 1)
        groups = {g["group"]: g for g in result["groups"]}
        self.assertEqual(groups["أ"]["sum"], 10.0)
        self.assertEqual(groups["(blank)"]["sum"], 5.0)


if __name__ == "__main__":
    unittest.main()

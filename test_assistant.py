import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from assistant import answer, parse


class AssistantTests(unittest.TestCase):
    def test_synonyms_and_parameters(self):
        intent = parse('show top 5 sales by countries in "France" since 2011-01-01')
        self.assertEqual((intent.metric, intent.dimension, intent.limit), ("revenue", "country", 5))
        self.assertEqual(intent.country, "France")

    def test_unsupported_question_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "unsupported question"):
            parse("summarize customer IDs")

    def test_read_only_answer_and_output_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test store.db"
            with closing(sqlite3.connect(path)) as db, db:
                db.execute(
                    "CREATE TABLE retail_lines "
                    "(country TEXT, quantity INTEGER, unit_price REAL, invoice_date TEXT)"
                )
                db.executemany(
                    "INSERT INTO retail_lines VALUES (?, ?, ?, ?)",
                    [("France", 2, 3, "2011-01-01"), ("France", -1, 3, "2011-01-02")],
                )
            before = path.read_bytes()
            result = answer(path, 'revenue by country in "France"')
            self.assertEqual(result["rows"], [{"category": "France", "value": 6}])
            self.assertEqual(result["parameters"], ("France", 20))
            self.assertEqual(path.read_bytes(), before)

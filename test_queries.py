import sqlite3
import unittest
from contextlib import closing

from queries import Intent, compile_query


class IntentTests(unittest.TestCase):
    def test_country_filter_is_bound_as_data(self):
        country = "Côte d'Ivoire"
        sql, params = compile_query(Intent("revenue", "country", country=country))
        self.assertNotIn(country, sql)
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute(
                "CREATE TABLE retail_lines (country TEXT, quantity INTEGER, unit_price REAL)"
            )
            db.execute("INSERT INTO retail_lines VALUES (?, 2, 3.5)", (country,))
            db.execute("INSERT INTO retail_lines VALUES (?, -1, 3.5)", (country,))
            self.assertEqual(db.execute(sql, params).fetchall(), [(country, 7.0)])

    def test_invalid_intents_are_rejected(self):
        for intent in (Intent("missing", "country"), Intent("units", "month", limit=0)):
            with self.subTest(intent=intent), self.assertRaises(ValueError):
                compile_query(intent)

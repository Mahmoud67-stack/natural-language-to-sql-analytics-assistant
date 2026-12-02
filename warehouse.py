"""Build a local retail warehouse from the official UCI workbook."""

import argparse
import hashlib
import io
import math
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

SOURCE = "https://archive.ics.uci.edu/static/public/352/online%2Bretail.zip"
LIMIT = 35_000_000
COLUMNS = ("InvoiceNo", "StockCode", "InvoiceDate", "Country", "Quantity", "UnitPrice")


def fetch():
    with urlopen(SOURCE, timeout=60) as response:
        data = response.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("archive exceeds download limit")
    with ZipFile(io.BytesIO(data)) as archive:
        sheet = archive.getinfo("Online Retail.xlsx")
        if sheet.file_size > LIMIT:
            raise ValueError("workbook exceeds size limit")
        return archive.read(sheet), hashlib.sha256(data).hexdigest()


def import_workbook(path, payload, digest):
    from openpyxl import load_workbook

    workbook = load_workbook(io.BytesIO(payload), read_only=True, data_only=True)
    try:
        rows = workbook.active.values
        headers = next(rows)
        indexes = [headers.index(name) for name in COLUMNS]
        count = 0
        skipped = 0

        def validated():
            nonlocal count, skipped
            for row in rows:
                invoice, stock, time, country, quantity, price = (row[i] for i in indexes)
                if (
                    None in (invoice, stock, country, quantity, price)
                    or not isinstance(time, datetime)
                    or not isinstance(quantity, int)
                    or not isinstance(price, (int, float))
                    or not math.isfinite(price)
                ):
                    skipped += 1
                    continue
                count += 1
                yield str(invoice), str(stock), time.isoformat(), str(country), quantity, price

        with closing(sqlite3.connect(path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DROP TABLE IF EXISTS retail_lines")
            db.execute(
                "CREATE TABLE retail_lines (invoice_no TEXT NOT NULL, stock_code TEXT NOT NULL, "
                "invoice_date TEXT NOT NULL, country TEXT NOT NULL, quantity INTEGER NOT NULL, "
                "unit_price REAL NOT NULL)"
            )
            db.executemany("INSERT INTO retail_lines VALUES (?, ?, ?, ?, ?, ?)", validated())
            if not count:
                raise ValueError("no valid retail rows")
            db.execute("CREATE INDEX retail_country_date ON retail_lines(country, invoice_date)")
            db.execute("CREATE TABLE IF NOT EXISTS provenance (source TEXT, sha256 TEXT)")
            db.execute("DELETE FROM provenance")
            db.execute("INSERT INTO provenance VALUES (?, ?)", (SOURCE, digest))
        return {"rows": count, "skipped": skipped, "source_sha256": digest}
    finally:
        workbook.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True, type=Path)
    args = parser.parse_args()
    print(import_workbook(args.db, *fetch()))

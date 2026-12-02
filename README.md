# Natural-Language-to-SQL Analytics Assistant

Ask scoped retail questions, inspect the generated parameterized SQL, and see the results and metric definition. The assistant parses a small, documented question grammar and normalizes aliases like “sales” and “countries.” Unsupported questions are rejected. No model account or API key is needed.

```powershell
python -m pip install -r requirements.txt
python -m unittest -v
python warehouse.py --db retail.db
python assistant.py schema
python assistant.py ask --db retail.db "show top 10 sales by country since 2011-01-01"
```

The grammar accepts a metric (revenue, units, orders), a grouping (country, product, month), and optional top-N, country, and date filters. Use double quotes around country names. The schema command lists a full example.

The compiler chooses SQL fragments from an allowlist, binds user values separately, reads through a read-only connection with a query deadline, and checks result types and limits. Gross revenue excludes nonpositive quantities and negative prices. Distinct invoice counts are computed separately per group. This is a bounded analytics assistant. It cannot answer unrestricted questions or infer unsupported fields.

The importer downloads the [UCI Online Retail dataset](https://doi.org/10.24432/C5BW33), licensed under CC BY 4.0. It records the archive hash and omits customer IDs. Downloaded data and SQLite files remain local.

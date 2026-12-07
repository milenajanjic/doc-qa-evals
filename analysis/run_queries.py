from pathlib import Path

import duckdb

con = duckdb.connect()  # in-memory: nothing is saved to disk
con.execute(Path("analysis/views.sql").read_text())

for statement in Path("analysis/queries.sql").read_text().split(";"):
    statement = statement.strip()
    if not statement:
        continue
    title = statement.splitlines()[0].lstrip("- ")
    print(f"\n=== {title} ===")
    con.sql(statement).show(max_width=200)
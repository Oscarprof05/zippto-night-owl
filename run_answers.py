"""Rebuild the clean tables and print the answer to every question.
Usage:  python run_answers.py"""
import re, duckdb

def statements(path):
    sql = re.sub(r'--[^\n]*', '', open(path).read())   # drop comments
    return [s.strip() for s in sql.split(';') if s.strip()]

con = duckdb.connect('zippto.duckdb')
for s in statements('sql/01_clean.sql'):
    con.execute(s)
for s in statements('sql/02_answers.sql'):
    res = con.execute(s)
    if s.upper().startswith('SELECT'):
        print(res.fetchdf().to_string(index=False), '\n')

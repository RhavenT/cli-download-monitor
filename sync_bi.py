"""唐若怀 | Update or check the fixed Power BI snapshot. No raw data required."""
import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "bi/Monitor.SemanticModel/model.bim"


def literal(value):
    if isinstance(value, int):
        if value < 0:
            raise ValueError("negative count")
        return str(value)
    if not value or any(c in value for c in ("#", chr(10), chr(13))):
        raise ValueError("unexpected dimension")
    return '"' + value.replace('"', '""') + '"'


def rows():
    with (ROOT / "daily.csv").open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            yield (r["tool"], r["day"], r["day"][:7], int(r["downloads"]),
                   {"True": 1, "False": 0}[r["flag"]])


def sync(check=True):
    model = json.loads(MODEL.read_text(encoding="utf-8"))
    source = model["model"]["tables"][0]["partitions"][0]["source"]
    records = list(rows())
    keys = {r[:2] for r in records}
    if not records or len(keys) != len(records):
        raise ValueError("empty data or duplicate dimension keys")
    body = ",".join("{" + ",".join(map(literal, r)) + "}" for r in records)
    expected = "#table(type table [Tool=text, Day=text, Month=text, Downloads=Int64.Type, Flag=Int64.Type], {" + body + "})"
    if source["expression"] != expected:
        if check:
            raise ValueError("Stale Power BI snapshot. Run python sync_bi.py")
        source["expression"] = expected
        MODEL.write_text(json.dumps(model, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    print(len(sync(parser.parse_args().check)), "rows")

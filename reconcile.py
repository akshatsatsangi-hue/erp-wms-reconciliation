"""Compare independent inventory snapshots; no Oracle connection or writes."""
import argparse
import csv
import json
import sys
from collections import defaultdict, Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path

KEY = ("warehouse", "item", "lot")
REQUIRED = (*KEY, "quantity")
REPORT = (*KEY, "status", "erp_qty", "wms_qty", "delta_wms_minus_erp",
          "erp_rows", "wms_rows")

def read_snapshot(path):
    records = defaultdict(list)
    with Path(path).open("r", encoding="utf-8-sig", newline="") as src:
        reader = csv.DictReader(src)
        if reader.fieldnames is None or tuple(reader.fieldnames) != REQUIRED:
            raise ValueError(f"{Path(path).name}: expected header {','.join(REQUIRED)}")
        for row in reader:
            if None in row or any(v is None for v in row.values()):
                raise ValueError(f"{Path(path).name} line {reader.line_num}: malformed row")
            key = tuple(row[k].strip() for k in KEY)
            if not all(key):
                raise ValueError(f"{Path(path).name} line {reader.line_num}: empty key")
            raw = row["quantity"].strip()
            try:
                qty = Decimal(raw)
            except InvalidOperation:
                raise ValueError(f"{Path(path).name} line {reader.line_num}: invalid quantity")
            if not qty.is_finite() or qty < 0 or qty > Decimal("999999999999.999999") or qty.as_tuple().exponent < -6:
                raise ValueError(f"{Path(path).name} line {reader.line_num}: quantity must be finite, non-negative, <= 999999999999.999999, and at most six fractional digits")
            records[key].append(qty)
    return records

def show(qty):
    return "" if qty is None else format(qty, "f")

def reconcile(erp, wms, tolerance=Decimal("0")):
    if not tolerance.is_finite() or tolerance < 0:
        raise ValueError("tolerance must be finite and non-negative")
    output = []
    for key in sorted(erp.keys() | wms.keys()):
        e, w = erp.get(key, []), wms.get(key, [])
        eq = e[0] if len(e) == 1 else None
        wq = w[0] if len(w) == 1 else None
        delta = None
        # Never silently aggregate duplicate snapshots or treat missing as zero.
        if len(e) > 1 or len(w) > 1:
            status = "duplicate_key"
        elif not e:
            status = "missing_in_erp"
        elif not w:
            status = "missing_in_wms"
        else:
            delta = wq - eq
            status = "match" if abs(delta) <= tolerance else "quantity_mismatch"
        output.append((*key, status, show(eq), show(wq), show(delta), len(e), len(w)))
    return output

def write_reports(rows, output, tolerance):
    root = Path(output)
    root.mkdir(parents=True, exist_ok=True)
    counts = Counter(row[3] for row in rows)
    summary = {"inventory_keys": len(rows),
               "matched": counts["match"],
               "exceptions": len(rows) - counts["match"],
               "by_status": dict(sorted(counts.items())),
               "quantity_tolerance": show(tolerance)}
    with (root / "reconciliation.csv").open("w", encoding="utf-8", newline="") as dest:
        writer = csv.writer(dest, lineterminator="\n")
        writer.writerow(REPORT)
        writer.writerows(rows)
    (root / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--erp", required=True, type=Path)
    parser.add_argument("--wms", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--tolerance", default="0", help="Absolute quantity tolerance (default strict equality)")
    args = parser.parse_args(argv)
    try:
        tolerance = Decimal(args.tolerance)
        if not tolerance.is_finite() or tolerance < 0:
            raise ValueError("tolerance must be finite and non-negative")
        destinations = {(args.out / "reconciliation.csv").resolve(), (args.out / "summary.json").resolve()}
        if any(path.resolve() in destinations for path in (args.erp, args.wms)):
            raise ValueError("output file would overwrite an input")
        rows = reconcile(read_snapshot(args.erp), read_snapshot(args.wms), tolerance)
        summary = write_reports(rows, args.out, tolerance)
    except (InvalidOperation, ValueError, OSError, csv.Error) as exc:
        print(f"Reconciliation failed: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(summary, sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

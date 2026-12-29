import csv
import json
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from reconcile import read_snapshot, reconcile

ROOT = Path(__file__).resolve().parents[1]

class ReconcileTests(unittest.TestCase):
    def test_example_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            command = [sys.executable, str(ROOT / "reconcile.py"), "--erp",
                       str(ROOT / "examples/erp.csv"), "--wms",
                       str(ROOT / "examples/wms.csv"), "--out", tmp]
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            report = Path(tmp)
            with (report / "reconciliation.csv").open(newline="") as stream:
                rows = {row["item"]: row for row in csv.DictReader(stream)}
            summary = json.loads((report / "summary.json").read_text())
            self.assertEqual((summary["inventory_keys"], summary["matched"], summary["exceptions"]), (6, 2, 4))
            self.assertEqual(rows["SKU-002"]["delta_wms_minus_erp"], "-2")
            self.assertEqual(rows["SKU-003"]["status"], "missing_in_wms")
            self.assertEqual(rows["SKU-004"]["status"], "missing_in_erp")
            self.assertEqual(rows["SKU-005"]["status"], "duplicate_key")
            self.assertEqual(rows["SKU-005"]["delta_wms_minus_erp"], "")
            self.assertEqual(rows["SKU-006"]["status"], "match")
            first = (report / "reconciliation.csv").read_bytes()
            subprocess.run(command, check=True, capture_output=True)
            self.assertEqual(first, (report / "reconciliation.csv").read_bytes())

    def test_decimal_tolerance(self):
        key = ("DEMO-A", "SKU-X", "LOT-X")
        erp, wms = {key: [Decimal("0.1")]}, {key: [Decimal("0.11")]}
        self.assertEqual(reconcile(erp, wms, Decimal("0.01"))[0][3], "match")
        self.assertEqual(reconcile(erp, wms)[0][3], "quantity_mismatch")

    def test_duplicate_wms(self):
        key = ("DEMO-A", "SKU-X", "LOT-X")
        row = reconcile({key: [Decimal("5")]},
                        {key: [Decimal("2"), Decimal("3")]})[0]
        self.assertEqual(row[3], "duplicate_key")
        self.assertEqual(row[6], "")

    def test_reject_bad_quantities(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "snapshot.csv"
            for value in ("NaN", "Inf", "-1", "x", "", "0.0000001"):
                p.write_text(f"warehouse,item,lot,quantity\nA,B,C,{value}\n")
                with self.subTest(value=value), self.assertRaises(ValueError):
                    read_snapshot(p)

    def test_malformed_row_and_missing_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "snapshot.csv"
            for row in ("A,B,C", "A,,C,2", "A,B,C,1,extra"):
                p.write_text("warehouse,item,lot,quantity\n" + row + "\n")
                with self.subTest(row=row), self.assertRaises(ValueError):
                    read_snapshot(p)

    def test_invalid_input_produces_no_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.csv"
            bad.write_text("warehouse,item,lot,quantity\nA,B,C,NaN\n")
            out = Path(tmp) / "out"
            result = subprocess.run([sys.executable, str(ROOT / "reconcile.py"),
                                     "--erp", str(bad), "--wms",
                                     str(ROOT / "examples/wms.csv"), "--out", str(out)],
                                     capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertFalse(out.exists())

if __name__ == "__main__":
    unittest.main()

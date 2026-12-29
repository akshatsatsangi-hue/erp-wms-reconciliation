# ERP–WMS Inventory Reconciliation

A **new, independent, AI-assisted portfolio demonstration** of inventory reconciliation controls. It uses synthetic CSV snapshots rather than connecting to Oracle EBS or a warehouse management system. No employer/client code, production records, proprietary schema, or credentials are included. It is not a production implementation or past-work artifact.

## Business problem
ERP and warehouse systems can report different quantities after failed or delayed integrations, retries, duplicate records, and timing differences. A reconciliation report identifies candidate exceptions for investigation without attempting automatic corrections.

## Architecture

```mermaid
flowchart LR
  E[Synthetic ERP snapshot] --> V[Validate CSV and quantity]
  W[Synthetic WMS snapshot] --> V
  V --> K[Group by warehouse / item / lot]
  K --> R[Compare unique snapshot keys]
  R --> A[Deterministic exception CSV]
  R --> S[Summary JSON]
  A --> H[Human review - no write-back]
```

## Technology and setup

Python 3.10+ standard library only; no API key, database, network, packages, or real credentials required. The command works from the repository root on Windows or Linux.

```sh
python reconcile.py --erp examples/erp.csv --wms examples/wms.csv --out out
python -m unittest discover -s tests -v
```

The default tolerance is strict equality; specify e.g. `--tolerance 0.01` for an explicitly approved absolute quantity tolerance. The example uses exact decimal comparison, not binary floating point.

## Synthetic schema

Each CSV must have the exact header `warehouse,item,lot,quantity`. Quantity is finite and non-negative, up to 12 integer and 6 fractional digits. The same key and unit of measure must be used on both sides. Obtain synchronized snapshots before applying such controls in real workflows.

One row per warehouse-item-lot is expected. Duplicate keys are flagged, not summed or silently discarded. Missing records are distinct from an explicit zero quantity. Invalid inputs fail with exit code 2 and no reports from that run.

## Expected example

| key | classification | WMS minus ERP |
|---|---|---:|
| SKU-001 | match | 0 |
| SKU-002 | quantity_mismatch | -2 |
| SKU-003 | missing_in_wms | n/a |
| SKU-004 | missing_in_erp | n/a |
| SKU-005 | duplicate_key | n/a |
| SKU-006 | match | 0 |

The example has six unique keys, two matches and four exceptions. Report files are `out/reconciliation.csv` and `out/summary.json`. The CSV includes the key, quantities, delta, and counts of contributing rows. Re-running identical inputs gives identical output; it does not mutate inputs or write to any remote system.

## Tests and limitations

Verified locally on Python 3.12.16: **6/6 tests passed** on 29 December 2026. The example CLI produced the expected six-key report (2 matches, 4 exceptions); exact generated outputs are checked in under `examples/expected/`. [GitHub Actions](https://github.com/akshatsatsangi-hue/erp-wms-reconciliation/actions/runs/52492150532) passed on Python 3.10 and 3.12. A fresh public checkout also reproduced both example reports byte-for-byte.

Tests execute the CLI against the fixture, confirm repeatability, check decimal tolerance and duplicate handling, reject malformed quantities/keys, and check failure behavior.

This is a local demonstration only. Snapshot timing, unit-of-measure conversions, subinventory/bin metadata, serial numbers, multi-organization business rules, negative stock handling, streaming volume, access controls, atomic multi-file publishing and regulated audit retention are beyond the scope. CSV export is intended for authorized operator review; do not open untrusted CSV in spreadsheet software.

## Roadmap

- Add explicit as-of timestamps, UOM conversion, and organization-level keys.
- Add streaming reconciliation and audit-event persistence for larger snapshots.
- Add interface replay/idempotency with a transactional synthetic staging ledger.
- Add an independent AI explanation layer on exception records only, with strict human approval and no adjustment rights.

Use synthetic or explicitly authorized data only. MIT license; no vendor affiliation implied.

# data-lineage-graph

Parses SQL SELECT statements and Python transform manifests into upstream/downstream column lineage and a topological transform DAG. Built with Python for data pipelines, data quality, and analytics, it is designed to run locally and be exercised entirely offline in tests.

## Problem

When a dashboard number looks wrong, the first question is lineage: which source columns fed it? This tool extracts column lineage from simple SELECTs and orders transform manifests into a DAG.

## Quickstart

1. Install:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

2. Parse one query:

```bash
data-lineage-graph sql "SELECT u.id AS user_id FROM users u"
```

3. Build a graph from a manifest:

```bash
data-lineage-graph manifest transforms.json --node fact_orders --json
```

## Architecture

SQL parsing handles aliased tables, JOINs, and `col AS alias` items via regex — enough for typical transform SELECTs, not a full SQL parser. Manifest graphs validate acyclicity and compute topological levels plus transitive upstream sets.

## Usage

```python
from data_lineage_graph import parse_sql_lineage

print(parse_sql_lineage("SELECT t.id FROM t"))
```

CLI commands: `sql QUERY [--json]` and `manifest PATH [--node NAME] [--json]`.

## License

Apache-2.0. See [LICENSE](LICENSE).

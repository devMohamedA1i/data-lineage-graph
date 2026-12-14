"""CLI for data-lineage-graph."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .core import build_graph, parse_sql_lineage, topological_levels, upstream


def build_parser():
    p = argparse.ArgumentParser(
        prog="data-lineage-graph", description="Build column lineage and transform DAGs."
    )
    sub = p.add_subparsers(dest="command", required=True)
    sql = sub.add_parser("sql", help="parse one SELECT statement")
    sql.add_argument("query")
    man = sub.add_parser("manifest", help="build a graph from a manifest JSON")
    man.add_argument("manifest", type=Path)
    man.add_argument("--node", default=None, help="also list upstream nodes for this node")
    for cmd in (sql, man):
        cmd.add_argument("--json", action="store_true")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        if args.command == "sql":
            result = parse_sql_lineage(args.query)
            print(
                json.dumps(result, indent=2)
                if args.json
                else "\n".join(
                    f"{col} <- {v['source_table']}.{v['source_column']}"
                    for col, v in result["columns"].items()
                )
            )
            return 0
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        transforms = (
            manifest.get("transforms", manifest) if isinstance(manifest, dict) else manifest
        )
        graph = build_graph(transforms)
        report = {"graph": graph, "levels": topological_levels(graph)}
        if args.node:
            report["upstream"] = upstream(graph, args.node)
        print(
            json.dumps(report, indent=2)
            if args.json
            else "order: " + " -> ".join(report["levels"]["order"])
        )
        return 0
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

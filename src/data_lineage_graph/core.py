"""Column-level lineage from SQL and transform manifests."""

from __future__ import annotations

import re
from collections import deque

SELECT_RE = re.compile(r"\bselect\b(.*?)\bfrom\b", re.I | re.S)
FROM_RE = re.compile(r"\b(?:from|join)\s+([\w.]+)(?:\s+(?:as\s+)?(\w+))?", re.I)
ITEM_RE = re.compile(
    r"(?:(?P<table>\w+)\s*\.\s*)?(?P<col>\*|\w+)(?:\s+(?:as\s+)?(?P<alias>\w+))?$", re.I
)


def parse_sql_lineage(sql):
    """Map output columns to source columns for a single simple SELECT."""
    text = " ".join(str(sql).split()).strip().rstrip(";")
    match = SELECT_RE.search(text)
    if not match:
        raise ValueError("no SELECT ... FROM found in SQL")
    select_list = match.group(1)
    tables = {}
    sources = []
    for table_match in FROM_RE.finditer(text):
        table = table_match.group(1)
        alias = table_match.group(2) or table.split(".")[-1]
        if alias.lower() in {
            "on",
            "where",
            "group",
            "order",
            "limit",
            "inner",
            "left",
            "right",
            "join",
        }:
            alias = table.split(".")[-1]
        tables[alias] = table
        sources.append(table)
    lineage = {}
    for raw_item in select_list.split(","):
        item = raw_item.strip()
        if not item:
            continue
        item_match = ITEM_RE.match(item)
        if not item_match:
            continue
        table_alias = item_match.group("table")
        column = item_match.group("col")
        output = item_match.group("alias") or column
        table = tables.get(table_alias, table_alias or (sources[0] if sources else ""))
        lineage[output] = {"source_table": table, "source_column": column}
    return {"sources": sources, "columns": lineage}


def build_graph(transforms):
    nodes = {}
    edges = set()
    producers = {}
    for transform in transforms or []:
        for output in transform.get("outputs", []) or []:
            producers[str(output)] = str(transform.get("name", ""))
    for transform in transforms or []:
        name = str(transform.get("name", ""))
        inputs = [str(x) for x in transform.get("inputs", [])]
        outputs = [str(x) for x in transform.get("outputs", [])]
        nodes[name] = {"inputs": inputs, "outputs": outputs}
        for source in inputs:
            edges.add((source, name))
            producer = producers.get(source)
            if producer and producer != name:
                edges.add((producer, name))
        for target in outputs:
            edges.add((name, target))
    return {"nodes": nodes, "edges": sorted(edges)}


def upstream(graph, node):
    parents = {}
    for source, target in graph.get("edges", []):
        parents.setdefault(target, set()).add(source)
    seen, stack = set(), [node]
    while stack:
        current = stack.pop()
        for parent in parents.get(current, set()):
            if parent not in seen:
                seen.add(parent)
                stack.append(parent)
    return sorted(seen)


def topological_levels(graph):
    nodes = list(graph.get("nodes", {}))
    children = {}
    indegree = {n: 0 for n in nodes}
    for source, target in graph.get("edges", []):
        if source in indegree and target in indegree:
            children.setdefault(source, []).append(target)
            indegree[target] += 1
    queue = deque(sorted(n for n, d in indegree.items() if d == 0))
    levels, level = {}, 0
    ordered = []
    remaining = dict(indegree)
    while queue:
        for _ in range(len(queue)):
            node = queue.popleft()
            ordered.append(node)
            levels[node] = level
            for child in sorted(children.get(node, [])):
                remaining[child] -= 1
                if remaining[child] == 0:
                    queue.append(child)
        level += 1
    if len(ordered) != len(nodes):
        raise ValueError("cycle detected in transform graph")
    return {"order": ordered, "levels": levels}

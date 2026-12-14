import json

from data_lineage_graph import build_graph, parse_sql_lineage, topological_levels, upstream
from data_lineage_graph.cli import main

SQL = (
    "SELECT u.id AS user_id, u.email, o.total AS amount "
    "FROM users u JOIN orders o ON o.user_id = u.id"
)


def test_sql_lineage():
    parsed = parse_sql_lineage(SQL)
    assert parsed["columns"]["user_id"] == {"source_table": "users", "source_column": "id"}
    assert parsed["columns"]["amount"]["source_table"] == "orders"
    assert parsed["sources"] == ["users", "orders"]


def test_graph_levels_and_upstream():
    graph = build_graph(
        [
            {"name": "extract", "inputs": ["raw_users"], "outputs": ["stg_users"]},
            {"name": "join_orders", "inputs": ["stg_users", "stg_orders"], "outputs": ["fact"]},
        ]
    )
    levels = topological_levels(graph)
    assert levels["order"][0] == "extract"
    assert levels["levels"]["join_orders"] == 1
    assert "extract" in upstream(graph, "join_orders")
    assert "raw_users" in upstream(graph, "fact")


def test_cycle_detected():
    graph = build_graph(
        [
            {"name": "a", "inputs": ["b"], "outputs": ["a_out"]},
            {"name": "b", "inputs": ["a"], "outputs": ["b_out"]},
        ]
    )
    # rename edge endpoints are node names a/b via inputs/outputs mismatch;
    # direct cycle through node names:
    graph = {"nodes": {"a": {}, "b": {}}, "edges": [("a", "b"), ("b", "a")]}
    try:
        topological_levels(graph)
        raise AssertionError("expected cycle error")
    except ValueError as exc:
        assert "cycle" in str(exc)


def test_cli(tmp_path, capsys):
    assert main(["sql", SQL, "--json"]) == 0
    assert '"user_id"' in capsys.readouterr().out
    manifest = tmp_path / "m.json"
    manifest.write_text(
        json.dumps({"transforms": [{"name": "t1", "inputs": ["src"], "outputs": ["mid"]}]})
    )
    assert main(["manifest", str(manifest), "--json"]) == 0

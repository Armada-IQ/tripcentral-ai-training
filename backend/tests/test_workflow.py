"""
Unit Tests for Workflow Engine Functions

These tests verify individual workflow engine functions in isolation.
They focus on the core logic without hitting the API layer.
"""

import json
from types import SimpleNamespace

import pytest
from main import parse_workflow_graph, execute_node, execute_node_recursive, WorkflowDefinition

from tests.factories import (
    edge,
    input_node,
    linear_nodes_and_edges,
    llm_node,
    output_node,
    workflow,
)


# ============================================================================
# Workflow Graph Parsing Tests
# ============================================================================

@pytest.mark.unit
def test_parse_workflow_graph_simple():
    """A linear Input → LLM → Output graph parses into lookup, adjacency and starts."""
    nodes, edges = linear_nodes_and_edges()

    node_lookup, adjacency_list, start_nodes = parse_workflow_graph(workflow(nodes, edges))

    assert set(node_lookup) == {"input_1", "llm_1", "output_1"}
    assert node_lookup["llm_1"].type == "llm"
    assert adjacency_list == {
        "input_1": ["llm_1"],
        "llm_1": ["output_1"],
        "output_1": [],
    }
    assert start_nodes == ["input_1"]


@pytest.mark.unit
def test_parse_workflow_graph_no_nodes():
    """An empty graph is rejected before anything else is checked."""
    with pytest.raises(ValueError, match="at least one node"):
        parse_workflow_graph(workflow([], []))


@pytest.mark.unit
def test_parse_workflow_graph_invalid_edge_source():
    """An edge from a node that isn't in the graph is rejected by name."""
    nodes = [input_node("input_1"), llm_node("llm_1")]
    edges = [edge("ghost", "llm_1")]

    with pytest.raises(ValueError, match="Edge source 'ghost' does not exist"):
        parse_workflow_graph(workflow(nodes, edges))


@pytest.mark.unit
def test_parse_workflow_graph_invalid_edge_target():
    """An edge to a node that isn't in the graph is rejected by name.

    This is the failure a canvas containing a wired Rule node produces today:
    the frontend drops nodes whose backendType is null but still sends their
    edges (NOTES.md #9), so the target is missing from the payload.
    """
    nodes = [input_node("input_1"), llm_node("llm_1")]
    edges = [edge("input_1", "ghost")]

    with pytest.raises(ValueError, match="Edge target 'ghost' does not exist"):
        parse_workflow_graph(workflow(nodes, edges))


@pytest.mark.unit
def test_parse_workflow_graph_no_start_nodes():
    """A graph where every node has an incoming edge has nowhere to begin."""
    nodes = [llm_node("llm_1"), llm_node("llm_2")]
    edges = [edge("llm_1", "llm_2"), edge("llm_2", "llm_1")]

    with pytest.raises(ValueError, match="at least one start node"):
        parse_workflow_graph(workflow(nodes, edges))


@pytest.mark.unit
def test_parse_workflow_graph_input_node_validation():
    """An input node with a blank fileId is caught at parse time, not mid-run."""
    nodes = [input_node("input_1", file_id=""), llm_node("llm_1")]
    edges = [edge("input_1", "llm_1")]

    with pytest.raises(ValueError, match="input_1' must have a fileId"):
        parse_workflow_graph(workflow(nodes, edges))


@pytest.mark.unit
def test_parse_workflow_graph_accepts_multiple_start_nodes():
    """Two Input nodes feeding one LLM node both count as starts."""
    nodes = [input_node("input_1"), input_node("input_2"), llm_node("llm_1")]
    edges = [edge("input_1", "llm_1"), edge("input_2", "llm_1")]

    _, adjacency_list, start_nodes = parse_workflow_graph(workflow(nodes, edges))

    assert sorted(start_nodes) == ["input_1", "input_2"]
    assert adjacency_list["input_1"] == ["llm_1"]
    assert adjacency_list["input_2"] == ["llm_1"]


@pytest.mark.unit
def test_parse_workflow_graph_allows_a_cycle_that_has_a_separate_start():
    """
    Parsing does not detect cycles — it only requires *some* start node.

    A self-loop on llm_1 survives validation because input_1 has no incoming
    edge. Nothing blows up at runtime because `execute_node_recursive` keeps a
    `visited` set, but the graph is accepted rather than rejected.
    """
    nodes = [input_node("input_1"), llm_node("llm_1")]
    edges = [edge("input_1", "llm_1"), edge("llm_1", "llm_1", edge_id="self")]

    _, adjacency_list, start_nodes = parse_workflow_graph(workflow(nodes, edges))

    assert start_nodes == ["input_1"]
    assert adjacency_list["llm_1"] == ["llm_1"]


@pytest.mark.unit
@pytest.mark.xfail(
    strict=True,
    reason="Duplicate node ids collapse silently in node_lookup — sibling of NOTES.md #21 "
           "(WorkflowCanvas can mint colliding ids at millisecond resolution)",
)
def test_parse_workflow_graph_rejects_duplicate_node_ids():
    """Two nodes sharing an id should be rejected, not silently merged."""
    nodes = [llm_node("dup", prompt="first"), output_node("dup")]

    with pytest.raises(ValueError, match="duplicate"):
        parse_workflow_graph(workflow(nodes, []))


# ============================================================================
# Node Execution Tests
# ============================================================================

@pytest.mark.unit
def test_execute_node_unknown_type():
    """
    A node type with no handler fails with a named error.

    Built as a SimpleNamespace rather than a Node: the `type` field is a
    Literal, so Pydantic makes this state unreachable through the API. The
    guard still matters for direct engine callers.
    """
    node = SimpleNamespace(id="mystery_1", type="unknown", data=SimpleNamespace())

    with pytest.raises(ValueError, match="Unknown node type: unknown"):
        execute_node(node, "exec-1")


@pytest.mark.unit
def test_execute_node_input_type(patched_dirs, write_pdf):
    """Dispatching an input node reads the file and returns its extracted text."""
    write_pdf(patched_dirs.uploads / "doc.pdf", ["hello from page one"])
    node = workflow([input_node("input_1", file_id="doc.pdf")], []).nodes[0]

    result = execute_node(node, "exec-1")

    assert "hello from page one" in result["text"]
    assert result["metadata"]["pages"] == 1
    assert result["metadata"]["filename"] == "doc.pdf"


@pytest.mark.unit
def test_execute_node_llm_type(wired_anthropic_client):
    """Dispatching an LLM node calls the injected client and returns its text."""
    node = workflow([llm_node("llm_1", prompt="Summarize:")], []).nodes[0]

    result = execute_node(node, "exec-1", "the document body")

    assert result == "mocked response"
    _, kwargs = wired_anthropic_client.messages.create.call_args
    assert kwargs["messages"][0]["content"] == "Summarize:\n\nthe document body"


@pytest.mark.unit
def test_execute_node_output_type(patched_dirs):
    """Dispatching an output node writes the file under outputs/{execution_id}/."""
    node = workflow([output_node("output_1", file_name="result.txt", fmt="txt")], []).nodes[0]

    result = execute_node(node, "exec-1", "final text")

    written = patched_dirs.outputs / "exec-1" / "result.txt"
    assert written.read_text() == "final text"
    assert result == {"file_path": str(written), "file_name": "result.txt"}


@pytest.mark.unit
def test_execute_node_injects_the_full_handler_context(monkeypatch, patched_dirs):
    """
    Every handler receives uploads_dir, outputs_dir and anthropic_client.

    Handlers pull what they need out of **kwargs, so a missing context key
    surfaces as a TypeError deep inside a run rather than at dispatch.
    """
    import main

    seen = {}

    def spy_handler(node, execution_id, input_data, **context):
        seen.update(context)
        return "ok"

    monkeypatch.setitem(main.NODE_HANDLERS, "llm", spy_handler)
    node = workflow([llm_node("llm_1")], []).nodes[0]

    assert execute_node(node, "exec-1", "input") == "ok"
    assert seen["uploads_dir"] == patched_dirs.uploads
    assert seen["outputs_dir"] == patched_dirs.outputs
    assert seen["anthropic_client"] is main.anthropic_client


# ============================================================================
# Workflow Execution Logic Tests
# ============================================================================

def _record_order(monkeypatch, outputs=None, failing=None):
    """
    Replace execute_node with a spy that records call order.

    Returns (order, inputs): the ids in execution order, and what each node
    was handed as input_data.
    """
    import main

    order = []
    inputs = {}
    outputs = outputs or {}

    def fake_execute_node(node, execution_id, input_data=None):
        order.append(node.id)
        inputs[node.id] = input_data
        if failing and node.id in failing:
            raise RuntimeError(f"{node.id} blew up")
        return outputs.get(node.id, f"output-of-{node.id}")

    monkeypatch.setattr(main, "execute_node", fake_execute_node)
    return order, inputs


@pytest.mark.unit
def test_execute_node_recursive_single_path(monkeypatch):
    """A linear graph runs start-to-end, each node fed the previous one's output."""
    order, inputs = _record_order(monkeypatch)
    nodes, edges = linear_nodes_and_edges()
    node_lookup, adjacency_list, start_nodes = parse_workflow_graph(workflow(nodes, edges))

    results = {}
    execute_node_recursive(start_nodes[0], node_lookup, adjacency_list, "exec-1", results, set())

    assert order == ["input_1", "llm_1", "output_1"]
    assert inputs["input_1"] is None
    assert inputs["llm_1"] == "output-of-input_1"
    assert inputs["output_1"] == "output-of-llm_1"
    assert results["output_1"] == "output-of-output_1"


def _registered_execution(node_lookup, execution_id="exec-1", total=None):
    """Seed `main.executions` the way the execute endpoint does."""
    import main

    main.executions[execution_id] = main.ExecutionStatus(
        execution_id=execution_id,
        status="processing",
        progress=main.ExecutionProgress(
            current_node=None,
            total_nodes=total if total is not None else len(node_lookup),
            completed_nodes=0,
        ),
        nodes={node_id: main.NodeStatus(status="pending") for node_id in node_lookup},
        started_at="now",
    )
    return main.executions[execution_id]


@pytest.mark.unit
def test_execute_node_recursive_handles_failure(monkeypatch):
    """
    A node that raises stops its branch: the error propagates to the caller and
    nothing downstream of the failure executes.
    """
    order, _ = _record_order(monkeypatch, failing={"llm_1"})
    nodes, edges = linear_nodes_and_edges()
    node_lookup, adjacency_list, start_nodes = parse_workflow_graph(workflow(nodes, edges))
    execution = _registered_execution(node_lookup)

    with pytest.raises(RuntimeError, match="llm_1 blew up"):
        execute_node_recursive(start_nodes[0], node_lookup, adjacency_list, "exec-1", {}, set())

    assert order == ["input_1", "llm_1"]
    assert execution.nodes["output_1"].status == "skipped"
    # Only input_1 ever completed, so the bar stops short of total_nodes
    # (NOTES.md #18 — a failed run never reaches 100%).
    assert execution.progress.completed_nodes == 1


@pytest.mark.unit
@pytest.mark.xfail(
    strict=True,
    reason="Recursion happens inside the parent's try block, so a child's exception "
           "re-marks every completed ancestor as failed and overwrites the real "
           "failure's status with 'skipped'. Nothing in the UI can then name the "
           "node that actually broke (compounds NOTES.md #25).",
)
def test_execute_node_recursive_records_which_node_actually_failed(monkeypatch):
    """
    After a mid-graph failure the statuses should identify the culprit:
    the node that raised is `failed`, its already-finished parent stays
    `completed`, and only genuinely-unreached nodes are `skipped`.

    Today the end state is instead input_1=failed / llm_1=skipped /
    output_1=skipped, with input_1 carrying llm_1's error message.
    """
    _record_order(monkeypatch, failing={"llm_1"})
    nodes, edges = linear_nodes_and_edges()
    node_lookup, adjacency_list, start_nodes = parse_workflow_graph(workflow(nodes, edges))
    execution = _registered_execution(node_lookup)

    with pytest.raises(RuntimeError):
        execute_node_recursive(start_nodes[0], node_lookup, adjacency_list, "exec-1", {}, set())

    statuses = execution.nodes
    assert statuses["input_1"].status == "completed"
    assert statuses["input_1"].error is None
    assert statuses["llm_1"].status == "failed"
    assert statuses["llm_1"].error == "llm_1 blew up"
    assert statuses["output_1"].status == "skipped"


@pytest.mark.unit
def test_execute_node_recursive_prevents_cycles(monkeypatch):
    """A self-loop runs its node exactly once instead of recursing forever."""
    order, _ = _record_order(monkeypatch)
    nodes = [input_node("input_1"), llm_node("llm_1")]
    edges = [edge("input_1", "llm_1"), edge("llm_1", "llm_1", edge_id="self")]
    node_lookup, adjacency_list, start_nodes = parse_workflow_graph(workflow(nodes, edges))

    execute_node_recursive(start_nodes[0], node_lookup, adjacency_list, "exec-1", {}, set())

    assert order == ["input_1", "llm_1"]


@pytest.mark.unit
def test_execute_node_recursive_runs_without_a_registered_execution(monkeypatch):
    """
    Status bookkeeping is guarded by `execution_id in executions`, so the
    traversal is usable on its own — which is what every test here relies on.
    """
    order, _ = _record_order(monkeypatch)
    nodes, edges = linear_nodes_and_edges()
    node_lookup, adjacency_list, start_nodes = parse_workflow_graph(workflow(nodes, edges))

    execute_node_recursive(start_nodes[0], node_lookup, adjacency_list, "not-registered", {}, set())

    assert order == ["input_1", "llm_1", "output_1"]

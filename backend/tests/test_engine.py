"""
Tests for the workflow execution engine.

`execute_workflow_engine` is the orchestrator behind the execute endpoint: it
flips the execution's status, walks the graph from every start node, stores the
per-node results and — importantly — swallows any exception so a failed run is
reported through the status endpoint rather than crashing a background task.

Nodes are stubbed at `main.execute_node` throughout. The point here is
traversal and bookkeeping, not what any individual handler does; the handlers
have their own tests in test_node_handlers.py.
"""

import pytest

import main
from main import execute_workflow_engine

from tests.factories import (
    edge,
    input_node,
    linear_nodes_and_edges,
    llm_node,
    output_node,
    workflow,
)


@pytest.fixture
def stub_nodes(monkeypatch):
    """
    Replace execute_node with a recorder.

    Returns a namespace with `.order` (ids in execution order), `.inputs`
    (what each node received) and `.fail` (a set of ids that should raise).
    """
    from types import SimpleNamespace

    state = SimpleNamespace(order=[], inputs={}, fail=set(), outputs={})

    def fake_execute_node(node, execution_id, input_data=None):
        state.order.append(node.id)
        state.inputs[node.id] = input_data
        if node.id in state.fail:
            raise RuntimeError(f"{node.id} blew up")
        return state.outputs.get(node.id, f"output-of-{node.id}")

    monkeypatch.setattr(main, "execute_node", fake_execute_node)
    return state


def register(workflow_def, execution_id="exec-1"):
    """Seed `main.executions` exactly as the execute endpoint does."""
    main.executions[execution_id] = main.ExecutionStatus(
        execution_id=execution_id,
        status="queued",
        progress=main.ExecutionProgress(
            current_node=None,
            total_nodes=len(workflow_def.nodes),
            completed_nodes=0,
        ),
        nodes={node.id: main.NodeStatus(status="pending") for node in workflow_def.nodes},
        started_at="now",
    )
    return main.executions[execution_id]


# ============================================================================
# Happy path
# ============================================================================

@pytest.mark.unit
def test_engine_runs_a_linear_workflow_to_completion(stub_nodes):
    """queued → processing → completed, with every node marked done."""
    definition = workflow(*linear_nodes_and_edges())
    execution = register(definition)

    execute_workflow_engine("exec-1", definition)

    assert stub_nodes.order == ["input_1", "llm_1", "output_1"]
    assert execution.status == "completed"
    assert execution.completed_at
    assert execution.error is None
    assert [node.status for node in execution.nodes.values()] == ["completed"] * 3
    assert execution.progress.completed_nodes == 3


@pytest.mark.unit
def test_engine_stores_every_node_result(stub_nodes):
    """`node_results` keeps each node's output, keyed by execution then node id."""
    definition = workflow(*linear_nodes_and_edges())
    register(definition)

    execute_workflow_engine("exec-1", definition)

    assert main.node_results["exec-1"] == {
        "input_1": "output-of-input_1",
        "llm_1": "output-of-llm_1",
        "output_1": "output-of-output_1",
    }


@pytest.mark.unit
def test_engine_records_a_preview_of_each_nodes_output(stub_nodes):
    """
    The status endpoint's `output_preview` is the first 200 chars, and unwraps
    the input node's bundle so the preview shows document text rather than a
    stringified dict.
    """
    definition = workflow(*linear_nodes_and_edges())
    stub_nodes.outputs["input_1"] = {"text": "extracted document body", "pages": []}
    stub_nodes.outputs["llm_1"] = "x" * 500
    execution = register(definition)

    execute_workflow_engine("exec-1", definition)

    assert execution.nodes["input_1"].output_preview == "extracted document body"
    assert execution.nodes["llm_1"].output_preview == "x" * 200


@pytest.mark.unit
def test_engine_runs_every_start_node(stub_nodes):
    """Two disconnected branches both execute."""
    nodes = [input_node("input_1"), llm_node("llm_1"), input_node("input_2"), llm_node("llm_2")]
    edges = [edge("input_1", "llm_1"), edge("input_2", "llm_2")]
    definition = workflow(nodes, edges)
    register(definition)

    execute_workflow_engine("exec-1", definition)

    assert stub_nodes.order == ["input_1", "llm_1", "input_2", "llm_2"]


@pytest.mark.unit
def test_engine_tracks_the_current_node(stub_nodes):
    """`progress.current_node` ends on the last node it touched."""
    definition = workflow(*linear_nodes_and_edges())
    execution = register(definition)

    execute_workflow_engine("exec-1", definition)

    assert execution.progress.current_node == "output_1"


# ============================================================================
# Failure handling
# ============================================================================

@pytest.mark.unit
def test_engine_swallows_node_failures_and_reports_them(stub_nodes):
    """
    A failing node must not escape the background task — it becomes a `failed`
    status with the message attached, which is all the frontend ever sees.
    """
    definition = workflow(*linear_nodes_and_edges())
    stub_nodes.fail = {"llm_1"}
    execution = register(definition)

    execute_workflow_engine("exec-1", definition)  # must not raise

    assert execution.status == "failed"
    assert execution.error == "llm_1 blew up"
    assert execution.completed_at


@pytest.mark.unit
def test_engine_rejects_an_invalid_graph_without_raising(stub_nodes):
    """
    The engine re-validates the graph it was handed.

    That is redundant with the endpoint's own call (NOTES.md #17), but it is
    what keeps a direct engine caller from walking a malformed graph.
    """
    definition = workflow([input_node("input_1")], [edge("input_1", "ghost")])
    execution = register(definition)

    execute_workflow_engine("exec-1", definition)

    assert execution.status == "failed"
    assert "Edge target 'ghost' does not exist" in execution.error
    assert stub_nodes.order == []


@pytest.mark.unit
def test_engine_abandons_remaining_start_nodes_after_a_failure(stub_nodes):
    """
    Start nodes are executed in a plain loop with no per-branch try, so a
    failure in the first branch skips every later branch entirely.

    `input_2`'s branch is independent of `input_1`'s and could have succeeded.
    """
    nodes = [input_node("input_1"), llm_node("llm_1"), input_node("input_2"), llm_node("llm_2")]
    edges = [edge("input_1", "llm_1"), edge("input_2", "llm_2")]
    definition = workflow(nodes, edges)
    stub_nodes.fail = {"llm_1"}
    execution = register(definition)

    execute_workflow_engine("exec-1", definition)

    assert stub_nodes.order == ["input_1", "llm_1"]
    assert execution.nodes["input_2"].status == "pending"
    assert execution.nodes["llm_2"].status == "pending"


@pytest.mark.unit
def test_engine_leaves_no_results_for_a_failed_run(stub_nodes):
    """`node_results` is only written after every start node finished."""
    definition = workflow(*linear_nodes_and_edges())
    stub_nodes.fail = {"llm_1"}
    register(definition)

    execute_workflow_engine("exec-1", definition)

    assert "exec-1" not in main.node_results


@pytest.mark.unit
def test_engine_tolerates_an_unregistered_execution_id(stub_nodes):
    """
    Every status write is guarded by `execution_id in executions`, so a run
    whose record was wiped (e.g. by a --reload restart) still executes rather
    than raising KeyError.
    """
    definition = workflow(*linear_nodes_and_edges())

    execute_workflow_engine("ghost-exec", definition)

    assert stub_nodes.order == ["input_1", "llm_1", "output_1"]
    assert main.node_results["ghost-exec"]["output_1"] == "output-of-output_1"


# ============================================================================
# Fan-in — NOTES.md #2
# ============================================================================

def _diamond():
    """Input → {LLM B, LLM C} → Output, the graph NOTES.md #2 reproduces."""
    nodes = [
        input_node("input_1"),
        llm_node("llm_b", prompt="Branch B"),
        llm_node("llm_c", prompt="Branch C"),
        output_node("output_1"),
    ]
    edges = [
        edge("input_1", "llm_b"),
        edge("input_1", "llm_c"),
        edge("llm_b", "output_1"),
        edge("llm_c", "output_1"),
    ]
    return workflow(nodes, edges)


@pytest.mark.unit
def test_diamond_graph_runs_the_output_node_too_early(stub_nodes):
    """
    Characterises today's traversal so the fix below has a baseline.

    Depth-first from the single start node reaches Output through llm_b before
    llm_c has run, and the `visited` set then blocks Output from ever running
    again — so the run is reported completed having used one branch.
    """
    definition = _diamond()
    execution = register(definition)

    execute_workflow_engine("exec-1", definition)

    assert stub_nodes.order == ["input_1", "llm_b", "output_1", "llm_c"]
    assert stub_nodes.inputs["output_1"] == "output-of-llm_b"
    assert execution.status == "completed"


@pytest.mark.unit
@pytest.mark.xfail(
    strict=True,
    reason="NOTES.md #2 — traversal is a recursive DFS with no in-degree check, so a "
           "node fires on its first parent and the other parent's output is dropped",
)
def test_diamond_graph_waits_for_every_parent(stub_nodes):
    """
    A node with two parents should run only once both have produced a result,
    and should see both of them.
    """
    definition = _diamond()
    register(definition)

    execute_workflow_engine("exec-1", definition)

    assert stub_nodes.order.index("llm_b") < stub_nodes.order.index("output_1")
    assert stub_nodes.order.index("llm_c") < stub_nodes.order.index("output_1")


@pytest.mark.unit
@pytest.mark.xfail(
    strict=True,
    reason="NOTES.md #2 — the input lookup takes the first source with a result and "
           "breaks, silently discarding every other parent's output",
)
def test_fan_in_node_receives_every_parents_output(stub_nodes):
    """The Output node should be able to see both branches, not just one."""
    definition = _diamond()
    register(definition)

    execute_workflow_engine("exec-1", definition)

    received = str(stub_nodes.inputs["output_1"])
    assert "output-of-llm_b" in received
    assert "output-of-llm_c" in received


@pytest.mark.unit
@pytest.mark.xfail(
    strict=True,
    reason="NOTES.md #18 — completed_nodes only counts successes while total_nodes "
           "counts every node, so a partially-failed run reports a fraction forever",
)
def test_progress_reaches_its_total_even_when_a_node_fails(stub_nodes):
    """
    A finished run should report progress that has stopped moving in a way the
    UI can render as terminal, rather than a bar frozen at 33%.
    """
    definition = workflow(*linear_nodes_and_edges())
    stub_nodes.fail = {"llm_1"}
    execution = register(definition)

    execute_workflow_engine("exec-1", definition)

    assert execution.progress.completed_nodes == execution.progress.total_nodes

"""
Integration Tests for API Endpoints

These tests verify that the API endpoints work correctly end-to-end.
They test the actual HTTP interface of the application.

Two behaviours of the test harness drive the fixtures used here:

- Starlette's TestClient runs BackgroundTasks *inline*, before `client.post()`
  returns. Tests that post a valid workflow but only care about the response
  take `no_background_engine`; the lifecycle test lets the engine really run,
  against a temp directory and a mocked Anthropic client.
- The execute endpoint 500s when ANTHROPIC_API_KEY is unset, and `main.py`
  loads a real one from .env at import. The autouse fixture in conftest.py
  replaces it with a dummy for every test.
"""

import json

import pytest

from tests.factories import (
    edge,
    input_node,
    linear_nodes_and_edges,
    llm_node,
    output_node,
    workflow_dict,
)


def _seed_completed_execution(outputs_dir, execution_id="exec-done", file_name="output.txt", content="hello"):
    """Register a finished execution with one output file, as a real run would leave it."""
    import main

    main.executions[execution_id] = main.ExecutionStatus(
        execution_id=execution_id,
        status="completed",
        progress=main.ExecutionProgress(current_node=None, total_nodes=1, completed_nodes=1),
        nodes={"output_1": main.NodeStatus(status="completed")},
        started_at="now",
        completed_at="later",
    )
    run_dir = outputs_dir / execution_id
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / file_name).write_text(content)
    return execution_id


# ============================================================================
# Health Check Endpoint Tests
# ============================================================================

def test_root_endpoint(client):
    """The root endpoint identifies the service and reports it running."""
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {
        "service": "ETL Anything API",
        "status": "running",
        "version": "1.0.0",
    }


# ============================================================================
# Workflow Execution Endpoint Tests
# ============================================================================

@pytest.mark.integration
def test_execute_workflow_success(client, sample_workflow, no_background_engine):
    """A valid workflow is accepted, queued, and given an execution id."""
    response = client.post("/api/workflows/execute", json={"workflow": sample_workflow})

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "queued"
    assert body["message"] == "Workflow execution started"
    assert body["execution_id"]

    # The engine was scheduled with that id and the parsed workflow.
    assert len(no_background_engine) == 1
    queued_id, queued_workflow = no_background_engine[0]
    assert queued_id == body["execution_id"]
    assert [node.id for node in queued_workflow.nodes] == ["input_1", "llm_1", "output_1"]


@pytest.mark.integration
def test_execute_workflow_seeds_every_node_as_pending(client, sample_workflow, no_background_engine):
    """The execution record is fully populated before the engine starts."""
    import main

    execution_id = client.post(
        "/api/workflows/execute", json={"workflow": sample_workflow}
    ).json()["execution_id"]

    execution = main.executions[execution_id]
    assert execution.status == "queued"
    assert execution.progress.total_nodes == 3
    assert execution.progress.completed_nodes == 0
    assert {node_id: status.status for node_id, status in execution.nodes.items()} == {
        "input_1": "pending",
        "llm_1": "pending",
        "output_1": "pending",
    }


@pytest.mark.integration
def test_execute_workflow_with_empty_nodes(client):
    """An empty graph is a 400 with the validator's message, not a 500."""
    response = client.post("/api/workflows/execute", json={"workflow": workflow_dict([], [])})

    assert response.status_code == 400
    assert "at least one node" in response.json()["detail"]


@pytest.mark.integration
def test_execute_workflow_with_invalid_edges(client):
    """An edge pointing at a node that isn't in the payload is a 400."""
    body = workflow_dict([input_node("input_1"), llm_node("llm_1")], [edge("input_1", "ghost")])

    response = client.post("/api/workflows/execute", json={"workflow": body})

    assert response.status_code == 400
    assert "Edge target 'ghost' does not exist" in response.json()["detail"]


@pytest.mark.integration
def test_execute_workflow_without_start_node(client):
    """A graph in which every node has a parent is a 400."""
    body = workflow_dict(
        [llm_node("llm_1"), llm_node("llm_2")],
        [edge("llm_1", "llm_2"), edge("llm_2", "llm_1")],
    )

    response = client.post("/api/workflows/execute", json={"workflow": body})

    assert response.status_code == 400
    assert "at least one start node" in response.json()["detail"]


@pytest.mark.integration
def test_execute_workflow_rejects_unknown_node_type_as_422(client):
    """
    Schema violations fail Pydantic and come back 422 — a different contract
    from the 400s above, which come from `parse_workflow_graph`.
    """
    body = workflow_dict(
        [{"id": "x", "type": "nitrous", "position": {"x": 0, "y": 0}, "data": {}}], []
    )

    response = client.post("/api/workflows/execute", json={"workflow": body})

    assert response.status_code == 422


@pytest.mark.integration
def test_execute_workflow_without_api_key_is_a_500(client, monkeypatch, sample_workflow):
    """A missing credential is reported before any validation work happens."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    response = client.post("/api/workflows/execute", json={"workflow": sample_workflow})

    assert response.status_code == 500
    assert "ANTHROPIC_API_KEY not configured" in response.json()["detail"]


# ============================================================================
# Execution Status Endpoint Tests
# ============================================================================

@pytest.mark.integration
def test_get_execution_status_exists(client, sample_workflow, no_background_engine):
    """Status for a known execution returns the full record."""
    execution_id = client.post(
        "/api/workflows/execute", json={"workflow": sample_workflow}
    ).json()["execution_id"]

    response = client.get(f"/api/executions/{execution_id}/status")

    assert response.status_code == 200
    body = response.json()
    assert body["execution_id"] == execution_id
    assert body["status"] == "queued"
    assert body["progress"] == {"current_node": None, "total_nodes": 3, "completed_nodes": 0}
    assert set(body["nodes"]) == {"input_1", "llm_1", "output_1"}
    assert body["started_at"]


@pytest.mark.integration
def test_get_execution_status_not_found(client):
    """An unknown execution id is a 404."""
    response = client.get("/api/executions/00000000-0000-0000-0000-000000000000/status")

    assert response.status_code == 404
    assert response.json()["detail"] == "Execution not found"


# ============================================================================
# Download Output Endpoint Tests
# ============================================================================

@pytest.mark.integration
def test_download_output_success(client, patched_dirs):
    """A completed run streams its output file back with a download header."""
    execution_id = _seed_completed_execution(
        patched_dirs.outputs, file_name="result.txt", content="the final text"
    )

    response = client.get(f"/api/executions/{execution_id}/download")

    assert response.status_code == 200
    assert response.text == "the final text"
    assert response.headers["content-type"].startswith("text/plain")
    assert 'filename="result.txt"' in response.headers["content-disposition"]


@pytest.mark.integration
@pytest.mark.parametrize(
    "file_name, expected_type",
    [
        ("result.txt", "text/plain"),
        ("result.json", "application/json"),
        ("result.md", "text/markdown"),
        ("result.csv", "text/csv"),
        ("result.bin", "application/octet-stream"),
    ],
)
def test_download_output_sets_content_type_from_extension(client, patched_dirs, file_name, expected_type):
    """The extension drives the Content-Type, with a binary fallback."""
    execution_id = _seed_completed_execution(patched_dirs.outputs, file_name=file_name)

    response = client.get(f"/api/executions/{execution_id}/download")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith(expected_type)


@pytest.mark.integration
def test_download_output_execution_not_found(client):
    """Downloading an unknown execution is a 404."""
    response = client.get("/api/executions/does-not-exist/download")

    assert response.status_code == 404
    assert response.json()["detail"] == "Execution not found"


@pytest.mark.integration
def test_download_output_execution_not_completed(client, sample_workflow, no_background_engine):
    """Downloading before the run finishes is a 400 naming the current status."""
    execution_id = client.post(
        "/api/workflows/execute", json={"workflow": sample_workflow}
    ).json()["execution_id"]

    response = client.get(f"/api/executions/{execution_id}/download")

    assert response.status_code == 400
    assert response.json()["detail"] == "Execution not completed yet. Current status: queued"


@pytest.mark.integration
def test_download_output_missing_directory(client, patched_dirs):
    """A completed run whose output directory vanished is a 404, not a crash."""
    execution_id = _seed_completed_execution(patched_dirs.outputs)
    import shutil

    shutil.rmtree(patched_dirs.outputs / execution_id)

    response = client.get(f"/api/executions/{execution_id}/download")

    assert response.status_code == 404
    assert response.json()["detail"] == "Output directory not found"


@pytest.mark.integration
def test_download_output_empty_directory(client, patched_dirs):
    """A completed run that wrote nothing is a 404, not a crash."""
    execution_id = _seed_completed_execution(patched_dirs.outputs)
    (patched_dirs.outputs / execution_id / "output.txt").unlink()

    response = client.get(f"/api/executions/{execution_id}/download")

    assert response.status_code == 404
    assert response.json()["detail"] == "No output files found"


# ============================================================================
# Advanced Integration Tests
# ============================================================================

@pytest.mark.integration
@pytest.mark.slow
def test_full_workflow_execution_lifecycle(client, patched_dirs, write_pdf, wired_anthropic_client):
    """
    The whole contract, end to end: submit → execute → poll → download.

    Everything is real except the Anthropic call and the directories. Note
    there is no upload endpoint on this service — the frontend's Next route
    writes into the shared uploads dir — so the input file is placed directly.

    This is the most important integration test in the suite: it is the only
    one that exercises the engine, the handlers and all three endpoints
    against each other.
    """
    write_pdf(patched_dirs.uploads / "contract.pdf", ["Party A agrees to terms."])
    nodes, edges = linear_nodes_and_edges(file_id="contract.pdf", output_name="summary.txt")
    nodes[-1]["data"]["format"] = "txt"

    # TestClient drains background tasks before returning, so by the time this
    # POST comes back the run has already finished.
    submit = client.post("/api/workflows/execute", json={"workflow": workflow_dict(nodes, edges)})
    assert submit.status_code == 200
    execution_id = submit.json()["execution_id"]

    status = client.get(f"/api/executions/{execution_id}/status")
    assert status.status_code == 200
    body = status.json()
    assert body["status"] == "completed"
    assert body["progress"]["completed_nodes"] == 3
    assert body["progress"]["total_nodes"] == 3
    assert [node["status"] for node in body["nodes"].values()] == ["completed"] * 3
    assert body["completed_at"]

    # The input node's extracted text reached the LLM call.
    _, kwargs = wired_anthropic_client.messages.create.call_args
    assert "Party A agrees to terms." in kwargs["messages"][0]["content"]

    download = client.get(f"/api/executions/{execution_id}/download")
    assert download.status_code == 200
    assert download.text == "mocked response"
    assert 'filename="summary.txt"' in download.headers["content-disposition"]


@pytest.mark.integration
@pytest.mark.slow
def test_failed_run_is_reported_through_the_status_endpoint(client, patched_dirs):
    """
    A run whose input file is missing finishes as `failed` with the reason
    attached, and the engine swallows the exception rather than crashing.
    """
    nodes, edges = linear_nodes_and_edges(file_id="nope.pdf")

    execution_id = client.post(
        "/api/workflows/execute", json={"workflow": workflow_dict(nodes, edges)}
    ).json()["execution_id"]

    body = client.get(f"/api/executions/{execution_id}/status").json()
    assert body["status"] == "failed"
    assert "Input file not found: nope.pdf" in body["error"]
    assert body["progress"]["completed_nodes"] == 0

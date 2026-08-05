"""
Pytest Configuration and Shared Fixtures

This file contains fixtures that can be used across all test files.
Fixtures are reusable setup code that pytest automatically provides to tests.

Three things about `main.py` shape everything here:

1. It runs `load_dotenv(override=True)` at import, which loads the developer's
   real ANTHROPIC_API_KEY and overrides anything the environment already set.
2. `executions` and `node_results` are module-level dicts that nothing ever
   clears, so state leaks between tests.
3. `UPLOADS_DIR` / `OUTPUTS_DIR` are resolved once at import, so setting the
   env vars in a test does nothing — the module attributes have to be patched.

The `_isolate_backend_state` autouse fixture handles (1) and (2) for every
test in the suite; `patched_dirs` handles (3) for the tests that need it.
"""

import shutil
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from tests.factories import linear_nodes_and_edges, workflow_dict, write_pdf as _write_pdf


class _OfflineAnthropicClient:
    """
    Stands in for the module-level Anthropic client during tests.

    `main.py` builds a real client at import time from whatever key `.env`
    supplies, and `execute_node` injects that module global into every handler.
    Without this, any test that reaches the engine would issue a billable API
    call. Failing loudly beats failing silently — a test that needs a client
    should ask for `mock_anthropic_client` or `wired_anthropic_client`.
    """

    _MESSAGE = (
        "A test reached the live Anthropic API. Use the `mock_anthropic_client` "
        "or `mock_anthropic_stream_client` double, and wire it into the engine "
        "with `wired_anthropic_client` if the call goes through execute_node()."
    )

    class _Messages:
        def create(self, **kwargs):
            raise AssertionError(_OfflineAnthropicClient._MESSAGE)

        def stream(self, **kwargs):
            raise AssertionError(_OfflineAnthropicClient._MESSAGE)

    def __init__(self):
        self.messages = self._Messages()


@pytest.fixture(autouse=True)
def _isolate_backend_state(monkeypatch):
    """
    Give every test a clean, offline backend.

    Autouse on purpose: forgetting it in one test file would let that file's
    executions leak into another's status assertions, and would let a stray
    engine call hit the real API.
    """
    import main

    main.executions.clear()
    main.node_results.clear()

    # The endpoint 500s without a key; tests exercising that branch delenv it.
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-a-real-credential")
    monkeypatch.setattr(main, "anthropic_client", _OfflineAnthropicClient())

    yield

    main.executions.clear()
    main.node_results.clear()


@pytest.fixture
def client():
    """
    Provides a TestClient for making API requests to the FastAPI app.

    Note: TestClient runs BackgroundTasks inline, before `client.post()`
    returns. Any test posting a *valid* workflow should also request the
    `no_background_engine` fixture, or the engine will really run.

    Usage in tests:
        def test_something(client):
            response = client.get("/")
            assert response.status_code == 200
    """
    from main import app
    return TestClient(app)


@pytest.fixture
def temp_uploads_dir():
    """
    Creates a temporary directory for upload files during testing.
    Automatically cleans up after the test completes.

    Usage in tests:
        def test_file_upload(temp_uploads_dir):
            file_path = temp_uploads_dir / "test.txt"
            file_path.write_text("test content")
    """
    temp_dir = Path(tempfile.mkdtemp())
    yield temp_dir
    # Cleanup after test
    shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture
def temp_outputs_dir():
    """
    Creates a temporary directory for output files during testing.
    Automatically cleans up after the test completes.
    """
    temp_dir = Path(tempfile.mkdtemp())
    yield temp_dir
    # Cleanup after test
    shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture
def patched_dirs(monkeypatch, temp_uploads_dir, temp_outputs_dir):
    """
    Point the engine at throwaway upload/output directories.

    Patches the module attributes rather than the env vars, because `main.py`
    reads those env vars once at import and never again.

    Returns a namespace with `.uploads` and `.outputs`.
    """
    import main

    monkeypatch.setattr(main, "UPLOADS_DIR", temp_uploads_dir)
    monkeypatch.setattr(main, "OUTPUTS_DIR", temp_outputs_dir)
    return SimpleNamespace(uploads=temp_uploads_dir, outputs=temp_outputs_dir)


@pytest.fixture
def no_background_engine(monkeypatch):
    """
    Stop the execute endpoint from really running the workflow.

    Returns the list of (execution_id, workflow) tuples the endpoint queued, so
    a test can assert the background task was scheduled with the right args
    without executing a single node.
    """
    import main

    calls = []

    def _record(execution_id, workflow):
        calls.append((execution_id, workflow))

    monkeypatch.setattr(main, "execute_workflow_engine", _record)
    return calls


@pytest.fixture
def write_pdf():
    """Factory that writes a real multi-page PDF: write_pdf(path, ["page one"])."""
    return _write_pdf


@pytest.fixture
def sample_workflow():
    """
    A valid Input → LLM → Output workflow, as the execute endpoint's JSON body.

    Deliberately a *passing* graph: it names a fileId, wires every node, and
    leaves exactly one start node, so it exercises the success path rather
    than tripping validation.
    """
    nodes, edges = linear_nodes_and_edges()
    return workflow_dict(nodes, edges)


@pytest.fixture
def mock_anthropic_stream_client():
    """
    Mock Anthropic client for streaming, forced-tool-use requests.

    The Partition node streams (the SDK refuses non-streaming requests at the
    max_tokens it uses) and forces a tool call, so it needs a different shape of
    double from `mock_anthropic_client`, which only covers messages.create().

    Answers each request based on which tool was forced, so a multi-pass handler
    can be driven end to end offline. Configure it by assigning to
    `client.tool_responses[tool_name]`; every request is recorded in
    `client.calls` so tests can assert on what was sent.
    """
    from types import SimpleNamespace

    class _StreamStub:
        def __init__(self, message):
            self._message = message

        def __enter__(self):
            return self

        def __exit__(self, *exc_info):
            return False

        def get_final_message(self):
            return self._message

    class _StreamingClientStub:
        def __init__(self):
            self.calls = []
            self.tool_responses = {}
            self.stop_reason = "tool_use"
            self.messages = SimpleNamespace(stream=self._stream)

        def _stream(self, **params):
            self.calls.append(params)
            tool_name = params["tools"][0]["name"]
            block = SimpleNamespace(
                type="tool_use",
                name=tool_name,
                input=self.tool_responses.get(tool_name, {}),
            )
            return _StreamStub(
                SimpleNamespace(
                    content=[block],
                    stop_reason=self.stop_reason,
                    usage=SimpleNamespace(input_tokens=0, output_tokens=0),
                )
            )

    return _StreamingClientStub()


@pytest.fixture
def mock_anthropic_client():
    """
    Mock Anthropic client whose messages.create() returns a canned text
    response and records call kwargs, so tests can assert exactly what
    gets sent to the API (e.g. that `temperature` is omitted for models
    that reject it).
    """
    from unittest.mock import MagicMock

    content_block = MagicMock(type="text", text="mocked response")
    message = MagicMock(content=[content_block])

    client = MagicMock()
    client.messages.create.return_value = message
    return client


@pytest.fixture
def wired_anthropic_client(monkeypatch, mock_anthropic_client):
    """
    `mock_anthropic_client`, installed as the module-level client.

    Handler tests pass the double in directly. Tests going through
    `execute_node` or the engine can't — the context dict is built from
    `main.anthropic_client` — so they use this instead.
    """
    import main

    monkeypatch.setattr(main, "anthropic_client", mock_anthropic_client)
    return mock_anthropic_client

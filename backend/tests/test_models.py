"""
Tests for the request models in main.py.

`Node.data` is a bare `Union[InputNodeData, LLMNodeData, OutputNodeData,
PartitionNodeData]`, which Pydantic would otherwise resolve purely by shape —
a partition node carrying a `prompt` parses cleanly as LLMNodeData and only
fails much later, mid-run, when a handler reaches for a field that isn't there.

`_match_data_to_type` closes that by parsing `data` with the model that belongs
to `type`. These tests pin that coupling, because the alternative failure mode
is a 500 from deep inside a background task instead of a 422 at the edge.
"""

import pytest
from pydantic import ValidationError

from main import (
    InputNodeData,
    LLMNodeData,
    Node,
    OutputNodeData,
    PartitionNodeData,
    WorkflowDefinition,
)

from tests.factories import input_node, llm_node, node, output_node, partition_node, workflow_dict


@pytest.mark.unit
@pytest.mark.parametrize(
    "payload, expected_model",
    [
        (input_node(), InputNodeData),
        (llm_node(), LLMNodeData),
        (output_node(), OutputNodeData),
        (partition_node(), PartitionNodeData),
    ],
)
def test_node_data_is_parsed_with_the_model_named_by_type(payload, expected_model):
    """Each node type coerces `data` into its own model, not a shape-alike."""
    parsed = Node.model_validate(payload)

    assert isinstance(parsed.data, expected_model)


@pytest.mark.unit
def test_node_rejects_data_that_does_not_match_its_type():
    """
    An LLM node carrying output-shaped data is rejected at the edge.

    Without the validator this is NOTES.md #10: the Union would happily accept
    it as OutputNodeData and the run would die later on `data.prompt`.
    """
    payload = node("llm_1", "llm", {"fileName": "out.json", "format": "json"})

    with pytest.raises(ValidationError) as exc_info:
        Node.model_validate(payload)

    missing = {error["loc"][-1] for error in exc_info.value.errors()}
    assert {"prompt", "model"} <= missing


@pytest.mark.unit
def test_node_rejects_an_input_node_missing_its_file_fields():
    """InputNodeData requires both fileId and fileName."""
    with pytest.raises(ValidationError):
        Node.model_validate(node("input_1", "input", {"fileId": "doc.pdf"}))


@pytest.mark.unit
def test_node_rejects_an_unknown_type():
    """`type` is a Literal, so an unregistered node type never reaches a handler."""
    with pytest.raises(ValidationError, match="type"):
        Node.model_validate(node("x", "nitrous", {}))


@pytest.mark.unit
def test_partition_node_data_has_working_defaults():
    """Partition nodes may omit both fields; the defaults match the handler's."""
    parsed = Node.model_validate(node("partition_1", "partition", {}))

    assert parsed.data.model == "claude-sonnet-5"
    assert parsed.data.temperature == 0.2


@pytest.mark.unit
def test_llm_node_temperature_defaults_but_model_and_prompt_do_not():
    """Only `temperature` is optional on an LLM node."""
    parsed = Node.model_validate(llm_node(temperature=None))
    assert parsed.data.temperature is None

    with pytest.raises(ValidationError):
        Node.model_validate(node("llm_1", "llm", {"prompt": "hi"}))


@pytest.mark.unit
def test_node_validator_passes_through_non_dict_input():
    """
    The validator bails out on anything that isn't a dict, leaving Pydantic's
    normal handling in place — that guard is what makes it safe to run in
    `mode="before"`.
    """
    with pytest.raises(ValidationError):
        Node.model_validate(["not", "a", "node"])


@pytest.mark.unit
def test_node_validator_leaves_already_parsed_data_alone():
    """A `data` that is already a model instance is not re-validated."""
    payload = {
        "id": "input_1",
        "type": "input",
        "position": {"x": 0, "y": 0},
        "data": InputNodeData(fileId="doc.pdf", fileName="doc.pdf"),
    }

    parsed = Node.model_validate(payload)

    assert parsed.data.fileId == "doc.pdf"


@pytest.mark.unit
def test_workflow_definition_requires_both_collections():
    """`nodes` and `edges` are both required, even when empty."""
    assert WorkflowDefinition.model_validate(workflow_dict([], [])).nodes == []

    with pytest.raises(ValidationError):
        WorkflowDefinition.model_validate({"nodes": []})


@pytest.mark.unit
def test_edge_requires_id_source_and_target():
    """An edge without an id is rejected — the engine keys on it."""
    with pytest.raises(ValidationError):
        WorkflowDefinition.model_validate(
            {"nodes": [], "edges": [{"source": "a", "target": "b"}]}
        )

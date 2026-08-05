"""
Workflow graph builders shared across the test suite.

The engine takes `WorkflowDefinition` objects while the HTTP endpoint takes the
equivalent JSON, so every builder here returns a plain dict and `workflow()`
validates a set of them into the real Pydantic model. That keeps one definition
of "what a valid input node looks like" for both layers.
"""

from typing import Any, Dict, List

from main import WorkflowDefinition


def node(node_id: str, node_type: str, data: Dict[str, Any], x: float = 0.0, y: float = 0.0) -> Dict[str, Any]:
    return {
        "id": node_id,
        "type": node_type,
        "position": {"x": x, "y": y},
        "data": data,
    }


def input_node(node_id: str = "input_1", *, file_id: str = "doc.pdf", file_name: str = "doc.pdf") -> Dict[str, Any]:
    return node(node_id, "input", {"fileId": file_id, "fileName": file_name})


def llm_node(
    node_id: str = "llm_1",
    *,
    prompt: str = "Summarize this:",
    model: str = "claude-haiku-4-5",
    temperature: float = 0.7,
) -> Dict[str, Any]:
    return node(node_id, "llm", {"prompt": prompt, "model": model, "temperature": temperature})


def output_node(node_id: str = "output_1", *, file_name: str = "output.json", fmt: str = "json") -> Dict[str, Any]:
    return node(node_id, "output", {"fileName": file_name, "format": fmt})


def partition_node(
    node_id: str = "partition_1",
    *,
    model: str = "claude-sonnet-5",
    temperature: float = 0.2,
) -> Dict[str, Any]:
    return node(node_id, "partition", {"model": model, "temperature": temperature})


def edge(source: str, target: str, edge_id: str = None) -> Dict[str, Any]:
    return {"id": edge_id or f"e_{source}_{target}", "source": source, "target": target}


def workflow_dict(nodes: List[Dict[str, Any]], edges: List[Dict[str, Any]]) -> Dict[str, Any]:
    """The shape the HTTP endpoint expects under the `workflow` key."""
    return {"nodes": nodes, "edges": edges}


def workflow(nodes: List[Dict[str, Any]], edges: List[Dict[str, Any]]) -> WorkflowDefinition:
    """The shape the engine functions expect."""
    return WorkflowDefinition.model_validate(workflow_dict(nodes, edges))


def linear_nodes_and_edges(file_id: str = "doc.pdf", output_name: str = "output.json"):
    """The canonical Input → LLM → Output run, as (nodes, edges)."""
    nodes = [
        input_node("input_1", file_id=file_id, file_name=file_id),
        llm_node("llm_1"),
        output_node("output_1", file_name=output_name),
    ]
    edges = [edge("input_1", "llm_1"), edge("llm_1", "output_1")]
    return nodes, edges


def write_pdf(path, pages: List[str]) -> None:
    """Write a real multi-page PDF so file-reading handlers can be tested for real."""
    import fitz

    doc = fitz.open()
    for text in pages:
        page = doc.new_page()
        page.insert_text((72, 72), text)
    doc.save(str(path))
    doc.close()

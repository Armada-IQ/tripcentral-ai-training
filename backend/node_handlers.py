# node_handlers.py
"""
Individual node execution handlers.
Each function handles a specific node type.
"""
from typing import Any, Optional, Dict, List
from pathlib import Path
import logging
import json
import fitz
from anthropic import Anthropic

from scripts.word_count import measure_sections

logger = logging.getLogger("workflow_engine")

# Anthropic models that reject the `temperature` param outright, responding
# 400 "`temperature` is deprecated for this model". Verified against the API:
# opus-5 and sonnet-5 both refuse it, haiku-4-5 still accepts it.
MODELS_WITHOUT_TEMPERATURE = {"claude-opus-5", "claude-sonnet-5"}

# Models the Partition node accepts, and each one's real output ceiling as
# confirmed against the API. The Partition node deliberately keeps its own map
# rather than sharing handle_llm_node's, so that expanding the Reasoning node's
# model support stays available as a standalone exercise.
PARTITION_MODEL_MAX_TOKENS = {
    "claude-opus-5": 128000,
    "claude-sonnet-5": 128000,
    "claude-haiku-4-5": 64000,
}
DEFAULT_PARTITION_MODEL = "claude-sonnet-5"

# Section text sent to the summarizer per request. Far below the models'
# context windows, so a long document simply splits into several calls.
SUMMARY_BATCH_CHARS = 120_000

# How much of the document opening the final summary call sees, so it can name
# the parties and dates that live in the preamble — text which precedes the
# first heading and therefore belongs to no section.
PREAMBLE_CHARS = 8_000


def handle_input_node(
    node: Any,
    execution_id: str,
    input_data: Optional[Any],
    uploads_dir: Path,
    **kwargs
) -> Dict[str, Any]:
    """
    Handle INPUT node: Read and extract text from uploaded files.
    
    Args:
        node: The input node
        execution_id: Current execution ID
        input_data: Input from previous node (unused for input nodes)
        uploads_dir: Directory where uploaded files are stored
        **kwargs: Additional context (unused)
    
    Returns:
        Dict with 'text', 'pages' and 'metadata' keys. 'pages' carries each
        page's text along with its character span in 'text', which is what
        lets downstream nodes (the Partition node) map an offset back to a
        page number. 'text' and 'metadata' are unchanged from before.
    """
    data = node.data
    file_path = uploads_dir / data.fileId
    logger.info(f"[{node.id}] Reading file: {file_path}")

    if not file_path.exists():
        logger.error(f"[{node.id}] File not found: {file_path}")
        raise FileNotFoundError(f"Input file not found: {data.fileId}")

    # Extract text from PDF using PyMuPDF
    pdf_doc = None
    try:
        pdf_doc = fitz.open(str(file_path))
        num_pages = pdf_doc.page_count
        logger.info(f"[{node.id}] PDF opened successfully: {num_pages} pages")

        # Page spans are accumulated in the same loop that concatenates the
        # text, so the offsets can never drift out of sync with `pdf_text`.
        page_texts = []
        pages = []
        offset = 0
        for page_num in range(num_pages):
            page = pdf_doc.load_page(page_num)
            page_text = page.get_text()
            page_texts.append(page_text)
            pages.append({
                "page": page_num + 1,
                "text": page_text,
                "start_offset": offset,
                "end_offset": offset + len(page_text),
            })
            offset += len(page_text)
            logger.info(f"[{node.id}] Extracted text from page {page_num + 1}/{num_pages}")

        pdf_text = "".join(page_texts)

        if not pdf_text or pdf_text.strip() == "":
            logger.error(f"[{node.id}] No text could be extracted from PDF")
            raise ValueError("Could not extract text from PDF")

        logger.info(f"[{node.id}] Successfully extracted {len(pdf_text)} characters from PDF")

        return {
            "text": pdf_text,
            "pages": pages,
            "metadata": {
                "pages": num_pages,
                "length": len(pdf_text),
                "filename": data.fileName
            }
        }
    finally:
        if pdf_doc:
            pdf_doc.close()
            logger.info(f"[{node.id}] PDF document closed")


def handle_llm_node(
    node: Any,
    execution_id: str,
    input_data: Optional[Any],
    anthropic_client: Anthropic,
    **kwargs
) -> str:
    """
    Handle LLM node: Process text using Claude AI.
    
    Args:
        node: The LLM node
        execution_id: Current execution ID
        input_data: Input text/data from previous node
        anthropic_client: Initialized Anthropic client
        **kwargs: Additional context (unused)
    
    Returns:
        Processed text string
    """
    data = node.data
    
    if not input_data:
        logger.error(f"[{node.id}] No input data provided")
        raise ValueError(f"LLM node {node.id} requires input from previous node")
    
    # Extract text from input
    input_text = ""
    if isinstance(input_data, dict) and "text" in input_data:
        input_text = input_data["text"]
    elif isinstance(input_data, str):
        input_text = input_data
    else:
        input_text = str(input_data)
    
    logger.info(f"[{node.id}] Input text length: {len(input_text)} characters")
    logger.info(f"[{node.id}] Prompt: {data.prompt[:100]}{'...' if len(data.prompt) > 100 else ''}")
    
    # Build prompt
    full_prompt = f"{data.prompt}\n\n{input_text}"
    
    # Map model names to Anthropic model identifiers
    model_map = {
        "claude-haiku-4-5": "claude-haiku-4-5",
        "claude-sonnet-5": "claude-sonnet-5",
    }
    anthropic_model = model_map.get(data.model, "claude-haiku-4-5")
    logger.info(f"[{node.id}] Using model: {anthropic_model} (requested: {data.model})")

    # `temperature` is rejected outright by some models (e.g. claude-sonnet-5),
    # so only include it in the request for models that accept it.
    api_params = {
        "model": anthropic_model,
        "max_tokens": 4096,
        "messages": [
            {
                "role": "user",
                "content": full_prompt,
            }
        ],
    }
    if anthropic_model not in MODELS_WITHOUT_TEMPERATURE:
        api_params["temperature"] = data.temperature or 0.7
        logger.info(f"[{node.id}] Temperature: {api_params['temperature']}")
    else:
        logger.info(f"[{node.id}] Temperature not supported by {anthropic_model}, omitting")

    logger.info(f"[{node.id}] Calling Anthropic API...")

    # Call Anthropic API
    message = anthropic_client.messages.create(**api_params)
    
    logger.info(f"[{node.id}] API call successful")
    
    # Extract response text
    response_text = ""
    if message.content and len(message.content) > 0:
        if message.content[0].type == "text":
            response_text = message.content[0].text
    
    logger.info(f"[{node.id}] Response length: {len(response_text)} characters")
    logger.info(f"[{node.id}] Response preview: {response_text[:150]}{'...' if len(response_text) > 150 else ''}")
    
    return response_text


# ---------------------------------------------------------------------------
# Partition node
#
# Splits a PDF into its sections and reports, for each one, a summary, the page
# range it covers, and its word count.
#
# The division of labour is the whole point: the model is asked only to say
# *where* sections begin and what they say. Every number in the output — page
# numbers and word counts alike — is computed from character offsets by
# scripts/word_count.py, because models cannot count reliably.
# ---------------------------------------------------------------------------

_OUTLINE_TOOL = {
    "name": "record_outline",
    "description": "Record the top-level section headings found in the document.",
    "input_schema": {
        "type": "object",
        "properties": {
            "headings": {
                "type": "array",
                "items": {"type": "string"},
                "description": (
                    "Every top-level section heading, in the order they appear. "
                    "Copy each heading exactly as it is written in the document."
                ),
            }
        },
        "required": ["headings"],
    },
}

_SECTION_SUMMARY_TOOL = {
    "name": "record_section_summaries",
    "description": "Record a summary for each numbered section supplied.",
    "input_schema": {
        "type": "object",
        "properties": {
            "sections": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "index": {
                            "type": "integer",
                            "description": "The index label given with the section.",
                        },
                        "section_summary": {
                            "type": "string",
                            "description": "A concise summary of that section's content.",
                        },
                    },
                    "required": ["index", "section_summary"],
                },
            }
        },
        "required": ["sections"],
    },
}

_DOCUMENT_SUMMARY_TOOL = {
    "name": "record_document_summary",
    "description": "Record a summary of the document as a whole.",
    "input_schema": {
        "type": "object",
        "properties": {
            "summary": {
                "type": "string",
                "description": (
                    "One paragraph describing the document overall: what kind of "
                    "document it is, who the parties are, and its key terms."
                ),
            }
        },
        "required": ["summary"],
    },
}


def _call_tool(
    client: Anthropic,
    model: str,
    temperature: Optional[float],
    prompt: str,
    tool: Dict[str, Any],
    node_id: str,
    label: str,
) -> Dict[str, Any]:
    """
    Run one forced tool-use request and return the tool input.

    Always streams. `max_tokens` is set to the model's full ceiling rather than
    an arbitrary cap so output is never silently truncated, and the SDK refuses
    non-streaming requests at that size anyway (it raises above ~21k tokens).

    Forcing tool_choice means the response arrives already shaped to the schema,
    so there is no JSON to parse out of prose and no half-written object to
    recover from.
    """
    params: Dict[str, Any] = {
        "model": model,
        "max_tokens": PARTITION_MODEL_MAX_TOKENS[model],
        "tools": [tool],
        "tool_choice": {"type": "tool", "name": tool["name"]},
        "messages": [{"role": "user", "content": prompt}],
    }
    if model in MODELS_WITHOUT_TEMPERATURE:
        logger.info(f"[{node_id}] {label}: temperature not supported by {model}, omitting")
    else:
        params["temperature"] = temperature if temperature is not None else 0.2

    logger.info(f"[{node_id}] {label}: calling {model} ({len(prompt)} chars in)")

    with client.messages.stream(**params) as stream:
        message = stream.get_final_message()

    usage = getattr(message, "usage", None)
    if usage:
        logger.info(
            f"[{node_id}] {label}: usage in={usage.input_tokens} out={usage.output_tokens}"
        )

    if message.stop_reason == "max_tokens":
        raise ValueError(
            f"Partition node {node_id}: {label} response hit the model's output limit "
            f"and would be incomplete. Try a smaller document."
        )

    # Scan every block rather than assuming the tool call is first.
    for block in message.content:
        if getattr(block, "type", None) == "tool_use" and block.name == tool["name"]:
            return block.input

    raise ValueError(
        f"Partition node {node_id}: {label} returned no '{tool['name']}' tool call "
        f"(stop_reason={message.stop_reason})"
    )


def _tool_list(result: Dict[str, Any], key: str) -> List[Any]:
    """
    Pull a list out of a tool response, tolerating a serialized one.

    Forcing tool_choice guarantees the model is *called* with a schema, not that
    every field arrives in the declared shape. On real documents this one comes
    back as a JSON string holding the whole object again —
    {"sections": "{\\"sections\\": [...]}"} — which iterates as characters and
    fails much further downstream. Unwrap a bounded number of those layers and
    give up quietly rather than guessing.
    """
    value: Any = result.get(key)

    for _ in range(4):
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except (ValueError, TypeError):
                return []
            continue
        if isinstance(value, dict):
            if key in value:
                value = value[key]
                continue
            return []
        break

    return value if isinstance(value, list) else []


def _tool_str(result: Dict[str, Any], key: str) -> str:
    """Pull a string out of a tool response, unwrapping the same encoding."""
    value: Any = result.get(key)

    for _ in range(4):
        if isinstance(value, dict):
            value = value.get(key)
            continue
        if isinstance(value, str):
            stripped = value.strip()
            # Only try to decode something that actually looks like JSON, so
            # ordinary prose starting with a brace is left alone.
            if stripped.startswith("{") and key in stripped:
                try:
                    value = json.loads(stripped)
                    continue
                except (ValueError, TypeError):
                    return value
            return value
        break

    return value if isinstance(value, str) else ""


def _extract_outline(
    client: Anthropic, model: str, temperature: Optional[float],
    full_text: str, node_id: str,
) -> List[str]:
    """Pass 1 — ask only for section headings, copied verbatim."""
    prompt = (
        "Below is the complete text of a document, extracted from a PDF.\n\n"
        "Identify its top-level sections — the main structural divisions, not "
        "every sub-clause or paragraph.\n\n"
        "For each one, record its heading copied EXACTLY as it appears in the "
        "text below, character for character. Do not correct spelling, fix "
        "apparent typos, change capitalisation, or reformat numbering, even if "
        "the text looks wrong — the headings are matched against the document "
        "verbatim, so any edit will cause the section to be missed.\n\n"
        "List them in the order they appear.\n\n"
        "--- DOCUMENT ---\n"
        f"{full_text}"
    )
    result = _call_tool(
        client, model, temperature, prompt, _OUTLINE_TOOL, node_id, "outline"
    )
    return [h for h in _tool_list(result, "headings") if isinstance(h, str) and h.strip()]


def _summarize_sections(
    client: Anthropic, model: str, temperature: Optional[float],
    sections: List[Dict[str, Any]], full_text: str, node_id: str,
) -> Dict[int, str]:
    """
    Pass 2 — summarize each section from the text that was actually sliced for
    it, so a summary cannot drift onto a neighbouring section's content.

    Batched by character budget: long documents split across several calls.
    """
    summaries: Dict[int, str] = {}
    batch: List[int] = []
    batch_chars = 0

    def flush(indices: List[int]) -> None:
        if not indices:
            return
        parts = []
        for i in indices:
            body = full_text[sections[i]["start_offset"]:sections[i]["end_offset"]]
            parts.append(f"--- SECTION index={i} ---\n{body}")
        prompt = (
            "Summarize each of the following document sections.\n\n"
            "Write ONE sentence per section — two at the very most, and no more "
            "than 50 words. Capture what the section actually provides for, "
            "naming the specific obligations, figures, dates or parties that "
            "matter, rather than restating the heading. Do not use bullet points "
            "or headings. Return a summary for every index given.\n\n"
            + "\n\n".join(parts)
        )
        result = _call_tool(
            client, model, temperature, prompt, _SECTION_SUMMARY_TOOL, node_id,
            f"summaries[{indices[0]}-{indices[-1]}]",
        )

        for position, entry in enumerate(_tool_list(result, "sections")):
            if isinstance(entry, dict):
                index = entry.get("index")
                text = entry.get("section_summary") or entry.get("summary") or ""
            elif isinstance(entry, str):
                # Positional fallback: summaries returned without their labels,
                # in the order the sections were given.
                index = indices[position] if position < len(indices) else None
                text = entry
            else:
                continue

            if isinstance(index, int) and 0 <= index < len(sections):
                summaries[index] = str(text).strip()

    for i, section in enumerate(sections):
        size = section["end_offset"] - section["start_offset"]
        if batch and batch_chars + size > SUMMARY_BATCH_CHARS:
            flush(batch)
            batch, batch_chars = [], 0
        batch.append(i)
        batch_chars += size
    flush(batch)

    return summaries


def _summarize_document(
    client: Anthropic, model: str, temperature: Optional[float],
    sections: List[Dict[str, Any]], full_text: str, node_id: str,
) -> str:
    """
    Final pass — the document-level summary.

    Sees the section summaries plus the opening of the document, because the
    parties, dates and recitals usually sit above the first heading and so are
    part of no section.
    """
    outline = "\n".join(
        f"- {s['section_name']}: {s.get('section_summary', '')}" for s in sections
    )
    prompt = (
        "Write a single-sentence summary of the document below — two at the "
        "very most, and no more than 60 words. Say what kind of document it is, "
        "who the parties are, and the handful of terms that matter most. Be "
        "specific rather than generic.\n\n"
        "--- OPENING OF THE DOCUMENT ---\n"
        f"{full_text[:PREAMBLE_CHARS]}\n\n"
        "--- ITS SECTIONS ---\n"
        f"{outline}"
    )
    result = _call_tool(
        client, model, temperature, prompt, _DOCUMENT_SUMMARY_TOOL, node_id,
        "document summary",
    )
    return _tool_str(result, "summary").strip()


def handle_partition_node(
    node: Any,
    execution_id: str,
    input_data: Optional[Any],
    anthropic_client: Anthropic,
    **kwargs
) -> Dict[str, Any]:
    """
    Handle PARTITION node: split a PDF into sections and measure each one.

    Args:
        node: The partition node
        execution_id: Current execution ID
        input_data: Output of an upstream Input node (needs its 'pages' key)
        anthropic_client: Initialized Anthropic client
        **kwargs: Additional context (unused)

    Returns:
        Dict with 'summary' and 'sections' keys, where each section carries
        section_name, section_summary, word_count, start_page and end_page.
    """
    data = node.data

    if input_data is None:
        logger.error(f"[{node.id}] No input data provided")
        raise ValueError(f"Partition node {node.id} requires input from previous node")

    if not isinstance(input_data, dict) or "pages" not in input_data:
        logger.error(f"[{node.id}] Input is missing page data")
        raise ValueError(
            f"Partition node {node.id} must be connected directly to an Input node "
            f"reading a PDF — it needs per-page text, which other nodes do not pass on."
        )

    pages = input_data["pages"]
    full_text = input_data.get("text") or "".join(p.get("text", "") for p in pages)
    if not full_text.strip():
        raise ValueError(f"Partition node {node.id}: the document has no extractable text")

    requested = getattr(data, "model", None) or DEFAULT_PARTITION_MODEL
    model = requested if requested in PARTITION_MODEL_MAX_TOKENS else DEFAULT_PARTITION_MODEL
    if model != requested:
        logger.warning(f"[{node.id}] Unknown model '{requested}', falling back to {model}")
    temperature = getattr(data, "temperature", None)

    logger.info(
        f"[{node.id}] Partitioning {len(pages)} page(s), "
        f"{len(full_text)} characters, using {model}"
    )

    # Pass 1: where do the sections start?
    headings = _extract_outline(anthropic_client, model, temperature, full_text, node.id)
    logger.info(f"[{node.id}] Outline: {len(headings)} heading(s) proposed")
    if not headings:
        raise ValueError(
            f"Partition node {node.id}: no sections could be identified in this document"
        )

    # Deterministic step: locate each heading, slice, and measure.
    measured = measure_sections(headings, pages, full_text)
    dropped = len(headings) - len(measured)
    if dropped:
        logger.warning(
            f"[{node.id}] {dropped} proposed heading(s) could not be located in the "
            f"document text and were dropped"
        )
    if not measured:
        raise ValueError(
            f"Partition node {node.id}: none of the {len(headings)} proposed section "
            f"headings could be found in the document text"
        )
    logger.info(f"[{node.id}] Measured {len(measured)} section(s) from character offsets")

    # Pass 2: summarize the text that was actually sliced for each section.
    summaries = _summarize_sections(
        anthropic_client, model, temperature, measured, full_text, node.id
    )
    for index, section in enumerate(measured):
        section["section_summary"] = summaries.get(index, "")

    missing = [s["section_name"] for s in measured if not s["section_summary"]]
    if missing:
        logger.warning(f"[{node.id}] No summary returned for: {', '.join(missing)}")

    summary = _summarize_document(
        anthropic_client, model, temperature, measured, full_text, node.id
    )

    result = {
        "summary": summary,
        "sections": [
            {
                "section_name": s["section_name"],
                "section_summary": s["section_summary"],
                "word_count": s["word_count"],
                "start_page": s["start_page"],
                "end_page": s["end_page"],
            }
            for s in measured
        ],
    }

    total = sum(s["word_count"] for s in result["sections"])
    logger.info(
        f"[{node.id}] Partition complete: {len(result['sections'])} sections, "
        f"{total} words counted"
    )
    return result


def handle_output_node(
    node: Any,
    execution_id: str,
    input_data: Optional[Any],
    outputs_dir: Path,
    **kwargs
) -> Dict[str, str]:
    """
    Handle OUTPUT node: Write results to file.
    
    Args:
        node: The output node
        execution_id: Current execution ID
        input_data: Data to write from previous node
        outputs_dir: Directory where output files are stored
        **kwargs: Additional context (unused)
    
    Returns:
        Dict with 'file_path' and 'file_name' keys
    """
    data = node.data
    
    if not input_data:
        logger.error(f"[{node.id}] No input data provided")
        raise ValueError(f"Output node {node.id} requires input from previous node")
    
    # Create execution output directory
    output_dir = outputs_dir / execution_id
    output_dir.mkdir(exist_ok=True)
    logger.info(f"[{node.id}] Output directory: {output_dir}")
    
    output_path = output_dir / data.fileName
    logger.info(f"[{node.id}] Writing to file: {data.fileName} (format: {data.format})")
    
    # Write output based on format
    if data.format == "json":
        with open(output_path, "w") as f:
            if isinstance(input_data, str):
                json.dump({"result": input_data}, f, indent=2)
            else:
                json.dump(input_data, f, indent=2)
        logger.info(f"[{node.id}] Wrote JSON output")
    else:  # txt, md, or other text formats
        with open(output_path, "w") as f:
            if isinstance(input_data, str):
                f.write(input_data)
            else:
                f.write(str(input_data))
        logger.info(f"[{node.id}] Wrote text output")
    
    logger.info(f"[{node.id}] File saved successfully: {output_path}")
    
    return {
        "file_path": str(output_path),
        "file_name": data.fileName
    }


# Placeholder for langgraph node
def handle_langgraph_node(
    node: Any,
    execution_id: str,
    input_data: Optional[Any],
    **kwargs
) -> Any:
    """
    Handle LANGGRAPH node: Execute LangGraph workflow.
    
    Args:
        node: The LangGraph node
        execution_id: Current execution ID
        input_data: Input from previous node
        **kwargs: Additional context
    
    Returns:
        Output from LangGraph execution
    """
    # TODO: Implement LangGraph integration
    # Example structure:
    # 1. Get LangGraph config from node.data
    # 2. Build LangGraph graph
    # 3. Execute with input_data
    # 4. Return results
    
    logger.info(f"[{node.id}] LangGraph node execution (not yet implemented)")
    raise NotImplementedError("LangGraph node handler not yet implemented")


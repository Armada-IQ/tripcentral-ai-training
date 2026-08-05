"""
Unit Tests for Node Handlers

These tests verify each node handler function works correctly in isolation.
Node handlers are the core processing units that execute different node types.
"""

import json
from types import SimpleNamespace

import pytest
from node_handlers import (
    MODELS_WITHOUT_TEMPERATURE,
    handle_input_node,
    handle_llm_node,
    handle_output_node,
    handle_partition_node,
)

from tests.factories import write_pdf


def make_input_node(file_id="doc.pdf", file_name="doc.pdf", node_id="input_1"):
    return SimpleNamespace(id=node_id, data=SimpleNamespace(fileId=file_id, fileName=file_name))


def make_output_node(file_name="output.json", fmt="json", node_id="output_1"):
    return SimpleNamespace(id=node_id, data=SimpleNamespace(fileName=file_name, format=fmt))


def make_llm_node(model="claude-haiku-4-5", prompt="Summarize:", temperature=0.7, node_id="llm_1"):
    data = SimpleNamespace(prompt=prompt, model=model, temperature=temperature)
    return SimpleNamespace(id=node_id, data=data)


def make_partition_node(model="claude-sonnet-5", temperature=0.2, node_id="partition_1"):
    data = SimpleNamespace(model=model, temperature=temperature)
    return SimpleNamespace(id=node_id, data=data)


def make_pdf_input(*page_texts):
    """Mimic what handle_input_node hands downstream."""
    pages = []
    offset = 0
    for index, text in enumerate(page_texts):
        pages.append({
            "page": index + 1,
            "text": text,
            "start_offset": offset,
            "end_offset": offset + len(text),
        })
        offset += len(text)
    full_text = "".join(page_texts)
    return {
        "text": full_text,
        "pages": pages,
        "metadata": {
            "pages": len(pages),
            "length": len(full_text),
            "filename": "sample.pdf",
        },
    }


# ============================================================================
# Input Node Handler Tests
# ============================================================================

@pytest.mark.unit
def test_handle_input_node_reads_text_file(temp_uploads_dir):
    """
    A plain .txt file is read successfully.

    The handler calls fitz.open() unconditionally with no extension check, and
    PyMuPDF happens to parse .txt — which is why this works at all, and why
    .csv/.json/.md (below) do not.
    """
    (temp_uploads_dir / "notes.txt").write_text("plain text content\n")
    node = make_input_node(file_id="notes.txt", file_name="notes.txt")

    result = handle_input_node(node, "exec-1", None, uploads_dir=temp_uploads_dir)

    assert "plain text content" in result["text"]
    assert result["metadata"]["filename"] == "notes.txt"


@pytest.mark.unit
def test_handle_input_node_reads_pdf_file(temp_uploads_dir):
    """Text is extracted from every page of a real multi-page PDF."""
    write_pdf(temp_uploads_dir / "doc.pdf", ["first page body", "second page body"])
    node = make_input_node(file_id="doc.pdf", file_name="report.pdf")

    result = handle_input_node(node, "exec-1", None, uploads_dir=temp_uploads_dir)

    assert "first page body" in result["text"]
    assert "second page body" in result["text"]
    assert result["metadata"] == {
        "pages": 2,
        "length": len(result["text"]),
        "filename": "report.pdf",
    }


@pytest.mark.unit
def test_handle_input_node_file_not_found(temp_uploads_dir):
    """A missing upload fails by name before PyMuPDF is ever involved."""
    node = make_input_node(file_id="missing.pdf")

    with pytest.raises(FileNotFoundError, match="Input file not found: missing.pdf"):
        handle_input_node(node, "exec-1", None, uploads_dir=temp_uploads_dir)


@pytest.mark.unit
def test_handle_input_node_rejects_an_empty_pdf(temp_uploads_dir):
    """A PDF with no extractable text is a clear error rather than empty output."""
    write_pdf(temp_uploads_dir / "blank.pdf", ["   "])
    node = make_input_node(file_id="blank.pdf")

    with pytest.raises(ValueError, match="Could not extract text from PDF"):
        handle_input_node(node, "exec-1", None, uploads_dir=temp_uploads_dir)


@pytest.mark.unit
@pytest.mark.parametrize("extension", [".csv", ".json", ".md"])
def test_handle_input_node_unsupported_format(temp_uploads_dir, extension):
    """
    Formats the UI advertises but the handler cannot read blow up at run time.

    NOTES.md #6: InputNode.tsx offers .pdf/.txt/.md/.csv/.json and the upload
    route accepts all five, but this handler calls fitz.open() unconditionally.
    Three of the five therefore upload cleanly and then fail mid-workflow with
    PyMuPDF's FileDataError rather than a message naming the real problem.
    """
    import fitz

    name = f"data{extension}"
    (temp_uploads_dir / name).write_text("col_a,col_b\n1,2\n")
    node = make_input_node(file_id=name, file_name=name)

    with pytest.raises(fitz.FileDataError):
        handle_input_node(node, "exec-1", None, uploads_dir=temp_uploads_dir)


# ============================================================================
# LLM Node Handler Tests
# ============================================================================

@pytest.mark.unit
def test_handle_llm_node_with_text_input(mock_anthropic_client):
    """The prompt and the upstream text are sent as one user message."""
    node = make_llm_node(prompt="Summarize this contract:")

    result = handle_llm_node(node, "exec-1", "Party A agrees.", anthropic_client=mock_anthropic_client)

    _, kwargs = mock_anthropic_client.messages.create.call_args
    assert kwargs["messages"] == [
        {"role": "user", "content": "Summarize this contract:\n\nParty A agrees."}
    ]
    assert kwargs["max_tokens"] == 4096
    assert result == "mocked response"


@pytest.mark.unit
def test_handle_llm_node_accepts_the_input_node_bundle(mock_anthropic_client):
    """A dict carrying `text` is unwrapped; anything else is stringified."""
    node = make_llm_node(prompt="Summarize:")

    handle_llm_node(node, "exec-1", make_pdf_input("page one"), anthropic_client=mock_anthropic_client)

    _, kwargs = mock_anthropic_client.messages.create.call_args
    assert kwargs["messages"][0]["content"] == "Summarize:\n\npage one"


@pytest.mark.unit
def test_handle_llm_node_prompt_interpolation(mock_anthropic_client):
    """
    There is no `{input}` placeholder support — the prompt is concatenated.

    The original stub described templating that was never implemented. The
    real contract is `f"{prompt}\\n\\n{input_text}"`, so a literal `{input}`
    in a prompt reaches the model verbatim and the text is appended anyway.
    Pinned here so nobody assumes templating works.
    """
    node = make_llm_node(prompt="Rewrite {input} politely")

    handle_llm_node(node, "exec-1", "the body", anthropic_client=mock_anthropic_client)

    _, kwargs = mock_anthropic_client.messages.create.call_args
    assert kwargs["messages"][0]["content"] == "Rewrite {input} politely\n\nthe body"


@pytest.mark.unit
def test_handle_llm_node_collapses_unknown_models_onto_haiku(mock_anthropic_client):
    """
    NOTES.md #8 [assignment]: `model_map` only knows haiku and sonnet, so any
    other selection — including claude-opus-5 — is silently downgraded.

    Expanding the map is the Tier 1 "model support" exercise, so this pins the
    current behaviour rather than asserting the fixed behaviour.
    """
    node = make_llm_node(model="claude-opus-5")

    handle_llm_node(node, "exec-1", "input", anthropic_client=mock_anthropic_client)

    _, kwargs = mock_anthropic_client.messages.create.call_args
    assert kwargs["model"] == "claude-haiku-4-5"


@pytest.mark.unit
def test_handle_llm_node_turns_zero_temperature_into_the_default(mock_anthropic_client):
    """
    `data.temperature or 0.7` treats a deliberate 0.0 as unset.

    The frontend's dataMapper is careful to preserve 0 (`?? 0.7`, guarded by a
    test), so a user who asks for deterministic output has it silently
    upgraded to 0.7 here at the last step.
    """
    node = make_llm_node(model="claude-haiku-4-5", temperature=0.0)

    handle_llm_node(node, "exec-1", "input", anthropic_client=mock_anthropic_client)

    _, kwargs = mock_anthropic_client.messages.create.call_args
    assert kwargs["temperature"] == 0.7


@pytest.mark.unit
def test_handle_llm_node_respects_temperature(mock_anthropic_client):
    """Temperature from node data is passed to the API for models that support it."""
    node = make_llm_node(model="claude-haiku-4-5", temperature=0.3)

    handle_llm_node(node, "exec-1", "some input", anthropic_client=mock_anthropic_client)

    _, kwargs = mock_anthropic_client.messages.create.call_args
    assert kwargs["temperature"] == 0.3


@pytest.mark.unit
def test_handle_llm_node_respects_model_selection(mock_anthropic_client):
    """The node's model field is passed through to the Anthropic API call."""
    node = make_llm_node(model="claude-sonnet-5")

    handle_llm_node(node, "exec-1", "some input", anthropic_client=mock_anthropic_client)

    _, kwargs = mock_anthropic_client.messages.create.call_args
    assert kwargs["model"] == "claude-sonnet-5"


@pytest.mark.unit
def test_handle_llm_node_omits_temperature_for_unsupported_models(mock_anthropic_client):
    """
    Regression test: claude-sonnet-5 rejects `temperature` outright (HTTP 400
    'temperature is deprecated for this model'). Any model in
    MODELS_WITHOUT_TEMPERATURE must not receive the param at all.
    """
    for model in MODELS_WITHOUT_TEMPERATURE:
        mock_anthropic_client.messages.create.reset_mock()
        node = make_llm_node(model=model)

        handle_llm_node(node, "exec-1", "some input", anthropic_client=mock_anthropic_client)

        _, kwargs = mock_anthropic_client.messages.create.call_args

        # Asserted against the model actually sent, not the one requested:
        # this handler's model_map still collapses unrecognised models onto
        # haiku, which does accept temperature. Expanding that map is a
        # separate exercise; the invariant that matters here is that whatever
        # model goes out never carries a param it would reject.
        if kwargs["model"] in MODELS_WITHOUT_TEMPERATURE:
            assert "temperature" not in kwargs


@pytest.mark.unit
def test_handle_llm_node_api_error_handling():
    """
    API errors propagate untouched — there is no try/except around the call.

    That is the right layering: `execute_node_recursive` catches, records the
    message on the node and marks downstream nodes skipped. Swallowing it here
    would produce a "successful" run that wrote an empty file.
    """
    from unittest.mock import MagicMock

    client = MagicMock()
    client.messages.create.side_effect = RuntimeError("overloaded_error")

    with pytest.raises(RuntimeError, match="overloaded_error"):
        handle_llm_node(make_llm_node(), "exec-1", "input", anthropic_client=client)


@pytest.mark.unit
def test_handle_llm_node_requires_input():
    """A node with nothing upstream fails rather than prompting on an empty body."""
    with pytest.raises(ValueError, match="llm_1 requires input from previous node"):
        handle_llm_node(make_llm_node(), "exec-1", None, anthropic_client=None)


@pytest.mark.unit
@pytest.mark.xfail(
    strict=True,
    reason="NOTES.md #7 — the guard is `if not input_data`, so a legitimately empty "
           "upstream result is misreported as a missing connection",
)
@pytest.mark.parametrize("empty_but_real", ["", {}, 0])
def test_handle_llm_node_distinguishes_empty_output_from_no_connection(empty_but_real, mock_anthropic_client):
    """
    An upstream node that legitimately produced nothing — an empty extraction,
    a "no matches" result — should still run this node. Only `None` means
    "nothing is wired up".
    """
    handle_llm_node(make_llm_node(), "exec-1", empty_but_real, anthropic_client=mock_anthropic_client)

    assert mock_anthropic_client.messages.create.called


@pytest.mark.unit
@pytest.mark.xfail(
    strict=True,
    reason="NOTES.md #5 — only content[0] is inspected, so a leading non-text block "
           "yields an empty string and a silently empty output file",
)
def test_handle_llm_node_collects_text_from_every_content_block():
    """A response whose first block isn't text should still return its text."""
    from unittest.mock import MagicMock

    client = MagicMock()
    client.messages.create.return_value = MagicMock(
        content=[
            MagicMock(type="thinking"),
            MagicMock(type="text", text="the real answer"),
        ],
        stop_reason="end_turn",
    )

    result = handle_llm_node(make_llm_node(), "exec-1", "input", anthropic_client=client)

    assert result == "the real answer"


@pytest.mark.unit
@pytest.mark.xfail(
    strict=True,
    reason="NOTES.md #4 — stop_reason is never inspected, so a response truncated at "
           "max_tokens is written to disk as though it were complete",
)
def test_handle_llm_node_rejects_a_truncated_response():
    """Hitting the 4096-token cap should fail the node, not return partial text."""
    from unittest.mock import MagicMock

    client = MagicMock()
    client.messages.create.return_value = MagicMock(
        content=[MagicMock(type="text", text="a partial answer that stops mid-")],
        stop_reason="max_tokens",
    )

    with pytest.raises(ValueError, match="max_tokens"):
        handle_llm_node(make_llm_node(), "exec-1", "input", anthropic_client=client)


# ============================================================================
# Output Node Handler Tests
# ============================================================================

@pytest.mark.unit
def test_handle_output_node_writes_text_file(temp_outputs_dir):
    """A txt output writes the upstream string verbatim and reports its path."""
    node = make_output_node(file_name="result.txt", fmt="txt")

    result = handle_output_node(node, "exec-1", "the final text", outputs_dir=temp_outputs_dir)

    written = temp_outputs_dir / "exec-1" / "result.txt"
    assert written.read_text() == "the final text"
    assert result == {"file_path": str(written), "file_name": "result.txt"}


@pytest.mark.unit
def test_handle_output_node_writes_json_file(temp_outputs_dir):
    """A dict is serialized as-is; a string is wrapped under a `result` key."""
    node = make_output_node(file_name="result.json", fmt="json")
    payload = {"sections": [{"name": "Term", "words": 12}]}

    handle_output_node(node, "exec-1", payload, outputs_dir=temp_outputs_dir)
    assert json.loads((temp_outputs_dir / "exec-1" / "result.json").read_text()) == payload

    handle_output_node(node, "exec-2", "plain text", outputs_dir=temp_outputs_dir)
    assert json.loads((temp_outputs_dir / "exec-2" / "result.json").read_text()) == {
        "result": "plain text"
    }


@pytest.mark.unit
def test_handle_output_node_writes_markdown_file(temp_outputs_dir):
    """Markdown takes the same path as txt — any non-json format writes raw text."""
    node = make_output_node(file_name="notes.md", fmt="md")

    handle_output_node(node, "exec-1", "# Heading\n\nBody", outputs_dir=temp_outputs_dir)

    assert (temp_outputs_dir / "exec-1" / "notes.md").read_text() == "# Heading\n\nBody"


@pytest.mark.unit
def test_handle_output_node_stringifies_non_text_input_for_text_formats(temp_outputs_dir):
    """A dict written as txt is stringified rather than rejected."""
    node = make_output_node(file_name="result.txt", fmt="txt")

    handle_output_node(node, "exec-1", {"a": 1}, outputs_dir=temp_outputs_dir)

    assert (temp_outputs_dir / "exec-1" / "result.txt").read_text() == "{'a': 1}"


@pytest.mark.unit
def test_handle_output_node_creates_execution_directory(temp_outputs_dir):
    """Each run gets its own outputs/{execution_id}/ directory."""
    node = make_output_node(file_name="result.txt", fmt="txt")
    assert not (temp_outputs_dir / "exec-new").exists()

    handle_output_node(node, "exec-new", "content", outputs_dir=temp_outputs_dir)

    run_dir = temp_outputs_dir / "exec-new"
    assert run_dir.is_dir()
    assert [path.name for path in run_dir.iterdir()] == ["result.txt"]


@pytest.mark.unit
def test_handle_output_node_requires_input(temp_outputs_dir):
    """An unwired output node fails instead of writing an empty file."""
    with pytest.raises(ValueError, match="output_1 requires input from previous node"):
        handle_output_node(make_output_node(), "exec-1", None, outputs_dir=temp_outputs_dir)


@pytest.mark.unit
def test_handle_output_node_handles_write_errors(temp_outputs_dir):
    """
    A missing outputs directory surfaces as FileNotFoundError.

    NOTES.md #16: `mkdir(exist_ok=True)` is called without `parents=True`, so
    an OUTPUTS_DIR pointing at a nested path that doesn't exist yet fails here
    rather than being created.
    """
    node = make_output_node(file_name="result.txt", fmt="txt")
    missing_root = temp_outputs_dir / "does" / "not" / "exist"

    with pytest.raises(FileNotFoundError):
        handle_output_node(node, "exec-1", "content", outputs_dir=missing_root)


@pytest.mark.unit
def test_handle_output_node_rejects_unserializable_json_input(temp_outputs_dir):
    """A non-serializable payload fails loudly rather than writing a broken file."""
    node = make_output_node(file_name="result.json", fmt="json")

    with pytest.raises(TypeError):
        handle_output_node(node, "exec-1", {"when": object()}, outputs_dir=temp_outputs_dir)


# ============================================================================
# Node Handler Integration
# ============================================================================

@pytest.mark.unit
def test_node_handlers_chain_together(temp_uploads_dir, temp_outputs_dir, mock_anthropic_client):
    """
    Input → LLM → Output compose: each handler's return value is the next
    one's `input_data` with no adaptation in between.

    This is the contract the engine relies on, tested without the engine.
    """
    write_pdf(temp_uploads_dir / "doc.pdf", ["The agreement begins here."])

    extracted = handle_input_node(
        make_input_node(file_id="doc.pdf"), "exec-1", None, uploads_dir=temp_uploads_dir
    )
    summary = handle_llm_node(
        make_llm_node(prompt="Summarize:"), "exec-1", extracted, anthropic_client=mock_anthropic_client
    )
    written = handle_output_node(
        make_output_node(file_name="summary.txt", fmt="txt"),
        "exec-1",
        summary,
        outputs_dir=temp_outputs_dir,
    )

    # The PDF text reached the model, and the model's reply reached the file.
    _, kwargs = mock_anthropic_client.messages.create.call_args
    assert "The agreement begins here." in kwargs["messages"][0]["content"]
    assert (temp_outputs_dir / "exec-1" / "summary.txt").read_text() == "mocked response"
    assert written["file_name"] == "summary.txt"


# ============================================================================
# Input Node — page spans
#
# The Partition node derives every page number from these offsets, so they have
# to stay exactly in step with the concatenated text.
# ============================================================================

@pytest.mark.unit
def test_handle_input_node_emits_page_spans(temp_uploads_dir):
    """Each page is reported with the character span it occupies in `text`."""
    write_pdf(temp_uploads_dir / "doc.pdf", ["page one text", "page two text"])
    node = SimpleNamespace(
        id="input_1", data=SimpleNamespace(fileId="doc.pdf", fileName="doc.pdf")
    )

    result = handle_input_node(node, "exec-1", None, uploads_dir=temp_uploads_dir)

    assert [p["page"] for p in result["pages"]] == [1, 2]
    assert len(result["pages"]) == result["metadata"]["pages"]


@pytest.mark.unit
def test_handle_input_node_page_offsets_reconstruct_the_text(temp_uploads_dir):
    """
    The offsets are only meaningful if they index into `text` exactly. If these
    ever drift, every page number the Partition node reports is wrong.
    """
    write_pdf(temp_uploads_dir / "doc.pdf", ["alpha beta", "gamma delta", "epsilon"])
    node = SimpleNamespace(
        id="input_1", data=SimpleNamespace(fileId="doc.pdf", fileName="doc.pdf")
    )

    result = handle_input_node(node, "exec-1", None, uploads_dir=temp_uploads_dir)
    text, pages = result["text"], result["pages"]

    assert "".join(p["text"] for p in pages) == text
    for page in pages:
        assert text[page["start_offset"]:page["end_offset"]] == page["text"]
    assert pages[-1]["end_offset"] == len(text)


@pytest.mark.unit
def test_handle_input_node_keeps_its_original_contract(temp_uploads_dir):
    """`pages` is additive — the Reasoning node still reads `text` as before."""
    write_pdf(temp_uploads_dir / "doc.pdf", ["hello world"])
    node = SimpleNamespace(
        id="input_1", data=SimpleNamespace(fileId="doc.pdf", fileName="doc.pdf")
    )

    result = handle_input_node(node, "exec-1", None, uploads_dir=temp_uploads_dir)

    assert "hello world" in result["text"]
    assert result["metadata"]["length"] == len(result["text"])
    assert result["metadata"]["filename"] == "doc.pdf"


# ============================================================================
# Partition Node Handler Tests
# ============================================================================

def drive_partition(client, node=None, document=None, headings=None, summaries=None):
    """Run the partition handler against canned tool responses."""
    document = document or make_pdf_input(
        "SECTION 1: SERVICES\none two three\n",
        "SECTION 2: TERMINATION\nfour five six seven\n",
    )
    client.tool_responses["record_outline"] = {
        "headings": headings
        if headings is not None
        else ["SECTION 1: SERVICES", "SECTION 2: TERMINATION"]
    }
    client.tool_responses["record_section_summaries"] = {
        "sections": summaries
        if summaries is not None
        else [
            {"index": 0, "section_summary": "What the vendor provides."},
            {"index": 1, "section_summary": "How the agreement ends."},
        ]
    }
    client.tool_responses["record_document_summary"] = {"summary": "A services agreement."}

    return handle_partition_node(
        node or make_partition_node(),
        "exec-1",
        document,
        anthropic_client=client,
    )


@pytest.mark.unit
def test_handle_partition_node_returns_the_agreed_schema(mock_anthropic_stream_client):
    """Exactly the contracted keys — nothing extra leaks into the output."""
    result = drive_partition(mock_anthropic_stream_client)

    assert set(result) == {"summary", "sections"}
    assert result["summary"] == "A services agreement."
    for section in result["sections"]:
        assert set(section) == {
            "section_name",
            "section_summary",
            "word_count",
            "start_page",
            "end_page",
        }


@pytest.mark.unit
def test_handle_partition_node_counts_words_itself(mock_anthropic_stream_client):
    """
    The defining property of this node: the numbers are computed, not generated.
    The model is never asked for a count and could not supply one — the tool
    schema it is forced into has no field for it.
    """
    result = drive_partition(mock_anthropic_stream_client)

    # Headings count toward their own section: "SECTION 1: SERVICES" (3) plus
    # "one two three" (3), then "SECTION 2: TERMINATION" (3) plus four body words.
    assert [s["word_count"] for s in result["sections"]] == [6, 7]

    for call in mock_anthropic_stream_client.calls:
        schema = call["tools"][0]["input_schema"]
        assert "word_count" not in str(schema)


@pytest.mark.unit
def test_handle_partition_node_derives_page_numbers(mock_anthropic_stream_client):
    result = drive_partition(mock_anthropic_stream_client)

    assert result["sections"][0]["start_page"] == 1
    assert result["sections"][1]["start_page"] == 2
    for section in result["sections"]:
        assert section["end_page"] >= section["start_page"]


@pytest.mark.unit
def test_handle_partition_node_summarizes_the_sliced_text(mock_anthropic_stream_client):
    """
    Pass 2 must be given each section's actual text, which is what stops a
    summary drifting onto a neighbouring section's content.
    """
    drive_partition(mock_anthropic_stream_client)

    summary_call = next(
        c for c in mock_anthropic_stream_client.calls
        if c["tools"][0]["name"] == "record_section_summaries"
    )
    prompt = summary_call["messages"][0]["content"]

    assert "index=0" in prompt and "index=1" in prompt
    assert "one two three" in prompt
    assert "four five six seven" in prompt


@pytest.mark.unit
def test_handle_partition_node_streams_every_request(mock_anthropic_stream_client):
    """
    The SDK raises on non-streaming requests above ~21k max_tokens, and this
    node deliberately sets no cap below the model ceiling.
    """
    drive_partition(mock_anthropic_stream_client)

    assert mock_anthropic_stream_client.calls
    for call in mock_anthropic_stream_client.calls:
        assert call["max_tokens"] == 128000
        assert call["tool_choice"]["type"] == "tool"


@pytest.mark.unit
@pytest.mark.parametrize("model", sorted(MODELS_WITHOUT_TEMPERATURE))
def test_handle_partition_node_omits_temperature_for_unsupported_models(
    mock_anthropic_stream_client, model
):
    """
    Both opus-5 and sonnet-5 answer 400 "`temperature` is deprecated for this
    model", so the param must not be sent at all rather than sent as None.
    Caught in an end-to-end run: opus was previously missing from the set.
    """
    drive_partition(mock_anthropic_stream_client, node=make_partition_node(model))

    assert mock_anthropic_stream_client.calls
    for call in mock_anthropic_stream_client.calls:
        assert call["model"] == model
        assert "temperature" not in call


@pytest.mark.unit
def test_handle_partition_node_sends_temperature_when_supported(
    mock_anthropic_stream_client,
):
    drive_partition(
        mock_anthropic_stream_client,
        node=make_partition_node("claude-haiku-4-5", temperature=0.4),
    )

    for call in mock_anthropic_stream_client.calls:
        assert call["model"] == "claude-haiku-4-5"
        assert call["temperature"] == 0.4


@pytest.mark.unit
def test_handle_partition_node_uses_haikus_lower_ceiling(mock_anthropic_stream_client):
    """Haiku's output ceiling is half the others' — sending more is a 400."""
    drive_partition(mock_anthropic_stream_client, node=make_partition_node("claude-haiku-4-5"))

    for call in mock_anthropic_stream_client.calls:
        assert call["max_tokens"] == 64000


@pytest.mark.unit
def test_handle_partition_node_rejects_input_without_pages(mock_anthropic_stream_client):
    """
    Wiring a Reasoning node in between strips the page data, and the resulting
    error should say so rather than failing on a missing key later.
    """
    with pytest.raises(ValueError, match="connected directly to an Input node"):
        handle_partition_node(
            make_partition_node(),
            "exec-1",
            "just a string from an upstream LLM node",
            anthropic_client=mock_anthropic_stream_client,
        )


@pytest.mark.unit
def test_handle_partition_node_requires_input(mock_anthropic_stream_client):
    with pytest.raises(ValueError, match="requires input"):
        handle_partition_node(
            make_partition_node(), "exec-1", None,
            anthropic_client=mock_anthropic_stream_client,
        )


@pytest.mark.unit
def test_handle_partition_node_fails_when_no_sections_found(mock_anthropic_stream_client):
    with pytest.raises(ValueError, match="no sections could be identified"):
        drive_partition(mock_anthropic_stream_client, headings=[])


@pytest.mark.unit
def test_handle_partition_node_fails_when_headings_are_hallucinated(
    mock_anthropic_stream_client,
):
    """Every proposed heading being unlocatable is a failure, not an empty run."""
    with pytest.raises(ValueError, match="could be found in the document"):
        drive_partition(
            mock_anthropic_stream_client,
            headings=["SECTION 99: COMPLETELY INVENTED", "ARTICLE XII: ALSO FICTIONAL"],
        )


@pytest.mark.unit
def test_handle_partition_node_drops_only_the_unlocatable_heading(
    mock_anthropic_stream_client,
):
    """One bad heading should not cost the whole document."""
    result = drive_partition(
        mock_anthropic_stream_client,
        headings=["SECTION 1: SERVICES", "SECTION 47: INVENTED", "SECTION 2: TERMINATION"],
    )

    assert [s["section_name"] for s in result["sections"]] == [
        "SECTION 1: SERVICES",
        "SECTION 2: TERMINATION",
    ]


@pytest.mark.unit
def test_handle_partition_node_raises_on_truncated_response(
    mock_anthropic_stream_client,
):
    """
    A response cut off at the token ceiling is incomplete, and writing it out as
    though it were the whole document would be a silent wrong answer.
    """
    mock_anthropic_stream_client.stop_reason = "max_tokens"

    with pytest.raises(ValueError, match="output limit"):
        drive_partition(mock_anthropic_stream_client)


@pytest.mark.unit
def test_handle_partition_node_tolerates_a_missing_summary(
    mock_anthropic_stream_client,
):
    """A section the summarizer skipped still keeps its measured numbers."""
    result = drive_partition(
        mock_anthropic_stream_client,
        summaries=[{"index": 0, "section_summary": "Only the first one."}],
    )

    assert result["sections"][0]["section_summary"] == "Only the first one."
    assert result["sections"][1]["section_summary"] == ""
    assert result["sections"][1]["word_count"] == 7


@pytest.mark.unit
def test_handle_partition_node_survives_stringified_tool_output(
    mock_anthropic_stream_client,
):
    """
    Regression test for a failure seen against the real API. Forcing tool_choice
    guarantees the model is called with a schema, not that every field comes
    back in the declared shape: on a 12-page contract it returned `sections` as
    a JSON string holding the whole object again. That iterates as characters,
    so the run died with "'str' object has no attribute 'get'".
    """
    client = mock_anthropic_stream_client
    client.tool_responses["record_outline"] = {
        "headings": json.dumps(
            {"headings": ["SECTION 1: SERVICES", "SECTION 2: TERMINATION"]}
        )
    }
    client.tool_responses["record_section_summaries"] = {
        "sections": json.dumps(
            {
                "sections": [
                    {"index": 0, "section_summary": "What the vendor provides."},
                    {"index": 1, "section_summary": "How the agreement ends."},
                ]
            }
        )
    }
    client.tool_responses["record_document_summary"] = {
        "summary": json.dumps({"summary": "A services agreement."})
    }

    result = handle_partition_node(
        make_partition_node(),
        "exec-1",
        make_pdf_input(
            "SECTION 1: SERVICES\none two three\n",
            "SECTION 2: TERMINATION\nfour five six seven\n",
        ),
        anthropic_client=client,
    )

    assert result["summary"] == "A services agreement."
    assert [s["section_name"] for s in result["sections"]] == [
        "SECTION 1: SERVICES",
        "SECTION 2: TERMINATION",
    ]
    assert result["sections"][0]["section_summary"] == "What the vendor provides."
    assert [s["word_count"] for s in result["sections"]] == [6, 7]


@pytest.mark.unit
def test_handle_partition_node_accepts_positional_summaries(
    mock_anthropic_stream_client,
):
    """Summaries returned as bare strings map onto the sections in order."""
    result = drive_partition(
        mock_anthropic_stream_client,
        summaries=["What the vendor provides.", "How the agreement ends."],
    )

    assert result["sections"][0]["section_summary"] == "What the vendor provides."
    assert result["sections"][1]["section_summary"] == "How the agreement ends."


@pytest.mark.unit
def test_document_summary_is_not_mangled_when_it_starts_with_a_brace():
    """Ordinary prose must not be mistaken for an encoded payload."""
    from node_handlers import _tool_str

    assert _tool_str({"summary": "{not json} but real prose"}, "summary") == (
        "{not json} but real prose"
    )
    assert _tool_str({"summary": "A services agreement."}, "summary") == (
        "A services agreement."
    )


@pytest.mark.unit
def test_tool_list_gives_up_quietly_on_unusable_input():
    """Garbage in a tool field should yield nothing, not raise."""
    from node_handlers import _tool_list

    assert _tool_list({"headings": "not json at all"}, "headings") == []
    assert _tool_list({}, "headings") == []
    assert _tool_list({"headings": 17}, "headings") == []
    assert _tool_list({"headings": ["a", "b"]}, "headings") == ["a", "b"]


@pytest.mark.unit
def test_handle_partition_node_falls_back_to_default_model(
    mock_anthropic_stream_client,
):
    """An unrecognized model must not reach the API as an unknown identifier."""
    drive_partition(mock_anthropic_stream_client, node=make_partition_node("gpt-4"))

    for call in mock_anthropic_stream_client.calls:
        assert call["model"] == "claude-sonnet-5"


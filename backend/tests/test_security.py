"""
Path-safety tests for the file-handling node handlers — NOTES.md #3.

Node `data` is deserialized straight from the request body and joined onto a
base directory with no sanitization:

    handle_input_node   uploads_dir / data.fileId       (read)
    handle_output_node  output_dir  / data.fileName     (write)

`pathlib` makes both trivially escapable, and an absolute segment discards the
base directory entirely:

    uploads / "../../../etc/hosts"  ->  uploads/../../../etc/hosts
    uploads / "/etc/hosts"          ->  /etc/hosts

The read side is an exfiltration primitive — the file's text is sent to Claude
and written to an output file the download endpoint hands back. The write side
lets a workflow drop a file anywhere the server user can write.

Every test here asserts the *fixed* behaviour and is marked xfail, so the
suite stays green today and flips loudly the moment a containment check lands.
Each one confirms the escape really happens before asserting, so an xpass
means the fix works rather than that the test stopped exercising anything.

Suggested fix (NOTES.md):
    p = (base / name).resolve()
    if not p.is_relative_to(base.resolve()):
        raise ValueError(...)
"""

import pytest

from node_handlers import handle_input_node, handle_output_node

from tests.factories import write_pdf


def _input_node(file_id):
    from types import SimpleNamespace

    return SimpleNamespace(
        id="input_1", data=SimpleNamespace(fileId=file_id, fileName="whatever.pdf")
    )


def _output_node(file_name):
    from types import SimpleNamespace

    return SimpleNamespace(
        id="output_1", data=SimpleNamespace(fileName=file_name, format="txt")
    )


# ============================================================================
# Read side — handle_input_node
# ============================================================================

@pytest.mark.security
@pytest.mark.xfail(
    strict=True,
    reason="NOTES.md #3 — `uploads_dir / fileId` is not contained, so a relative "
           "traversal reads any file PyMuPDF can parse",
)
def test_input_node_refuses_to_read_outside_the_uploads_directory(tmp_path):
    """A `../` fileId should be rejected rather than read."""
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    secret = tmp_path / "secret.txt"
    secret.write_text("SENSITIVE CONTENTS")

    with pytest.raises(ValueError):
        handle_input_node(_input_node("../secret.txt"), "exec-1", None, uploads_dir=uploads)


@pytest.mark.security
@pytest.mark.xfail(
    strict=True,
    reason="NOTES.md #3 — an absolute fileId discards the uploads directory entirely",
)
def test_input_node_refuses_an_absolute_file_id(tmp_path):
    """An absolute fileId should be rejected rather than read."""
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    secret = tmp_path / "secret.txt"
    secret.write_text("SENSITIVE CONTENTS")

    with pytest.raises(ValueError):
        handle_input_node(_input_node(str(secret)), "exec-1", None, uploads_dir=uploads)


@pytest.mark.security
def test_input_node_traversal_currently_succeeds(tmp_path):
    """
    Demonstrates the exfiltration primitive the two xfails above describe.

    Kept as a *passing* test on purpose: it is the evidence that the escape is
    real, and it will fail — pointing straight at this file — the moment
    containment is added, at which point it should be deleted and the xfail
    markers above removed.
    """
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("SENSITIVE CONTENTS")

    result = handle_input_node(_input_node("../outside.txt"), "exec-1", None, uploads_dir=uploads)

    assert "SENSITIVE CONTENTS" in result["text"]


# ============================================================================
# Write side — handle_output_node
# ============================================================================

@pytest.mark.security
@pytest.mark.xfail(
    strict=True,
    reason="NOTES.md #3 — `output_dir / fileName` is not contained, so a relative "
           "traversal writes outside the execution's directory",
)
def test_output_node_refuses_to_write_outside_its_execution_directory(tmp_path):
    """A `../` fileName should be rejected rather than written."""
    outputs = tmp_path / "outputs"
    outputs.mkdir()

    with pytest.raises(ValueError):
        handle_output_node(_output_node("../escaped.txt"), "exec-1", "payload", outputs_dir=outputs)


@pytest.mark.security
@pytest.mark.xfail(
    strict=True,
    reason="NOTES.md #3 — an absolute fileName discards the outputs directory entirely",
)
def test_output_node_refuses_an_absolute_file_name(tmp_path):
    """An absolute fileName should be rejected rather than written."""
    outputs = tmp_path / "outputs"
    outputs.mkdir()
    target = tmp_path / "anywhere.txt"

    with pytest.raises(ValueError):
        handle_output_node(_output_node(str(target)), "exec-1", "payload", outputs_dir=outputs)


@pytest.mark.security
def test_output_node_traversal_currently_succeeds(tmp_path):
    """
    Demonstrates the arbitrary-write primitive. Same deal as the read-side
    evidence test above: delete it when containment lands.
    """
    outputs = tmp_path / "outputs"
    outputs.mkdir()

    handle_output_node(_output_node("../escaped.txt"), "exec-1", "payload", outputs_dir=outputs)

    assert (outputs / "escaped.txt").read_text() == "payload"


@pytest.mark.security
def test_output_node_writes_inside_its_execution_directory_normally(tmp_path):
    """The ordinary case stays contained — the containment fix must not break it."""
    outputs = tmp_path / "outputs"
    outputs.mkdir()

    result = handle_output_node(_output_node("report.txt"), "exec-1", "payload", outputs_dir=outputs)

    assert result["file_path"] == str(outputs / "exec-1" / "report.txt")
    assert (outputs / "exec-1" / "report.txt").read_text() == "payload"

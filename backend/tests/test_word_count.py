"""
Tests for the deterministic section measurement used by the Partition node.

This is where every page number and word count the node reports comes from, and
nothing here touches the network or a model — the whole point of the module is
that its output is reproducible.

Several tests exercise real PDF text-extraction damage rather than clean input:
PyMuPDF renders the "ff" ligature in docs/SAAS_AGREEMENT_EXAMPLE.pdf as a
capital K, so the genuine heading "7.5 Effect of Termination" comes out of the
PDF as "7.5 EKect of Termination". A model asked to echo that heading back will
almost certainly repair it silently, so heading matching has to survive the
mismatch.
"""

import io
import json

import pytest

from scripts.word_count import (
    build_page_map,
    count_words,
    detect_ff_corruption,
    locate_headings,
    main,
    measure_sections,
    normalize,
    page_for_offset,
    repair_glyphs,
    unmatched_headings,
)


def make_pages(*page_texts):
    """Build a `pages` list the way handle_input_node does, offsets included."""
    pages = []
    offset = 0
    for index, text in enumerate(page_texts):
        pages.append(
            {
                "page": index + 1,
                "text": text,
                "start_offset": offset,
                "end_offset": offset + len(text),
            }
        )
        offset += len(text)
    return pages, "".join(page_texts)


# ============================================================================
# Glyph repair
# ============================================================================

@pytest.mark.unit
def test_nfkc_expands_ligatures_unconditionally():
    """The fi/fl ligatures are a lossless Unicode normalization, always safe."""
    assert repair_glyphs("8.1 Conﬁdentiality") == "8.1 Confidentiality"
    assert repair_glyphs("conﬂict") == "conflict"


@pytest.mark.unit
def test_ff_corruption_repaired_when_enabled():
    """The real corruptions from the sample contract."""
    assert repair_glyphs("7.5 EKect of Termination", repair_ff=True) == (
        "7.5 Effect of Termination"
    )
    assert repair_glyphs("Chief Revenue OKicer", repair_ff=True) == (
        "Chief Revenue Officer"
    )
    assert repair_glyphs("suKicient aKiliate", repair_ff=True) == (
        "sufficient affiliate"
    )


@pytest.mark.unit
def test_ff_repair_leaves_legitimate_capital_k_alone():
    """
    "King County" appears in the sample contract and must survive the repair —
    its K follows a space, not a letter.
    """
    assert repair_glyphs("located in King County", repair_ff=True) == (
        "located in King County"
    )


@pytest.mark.unit
def test_ff_repair_is_off_by_default_so_names_are_safe():
    """
    A K between two letters is exactly the shape of "McKinsey". The repair must
    not fire unless the document was diagnosed as corrupted.
    """
    assert repair_glyphs("McKinsey & Company") == "McKinsey & Company"


@pytest.mark.unit
def test_detect_ff_corruption_uses_absence_of_literal_ff():
    """
    Prose with no literal "ff" anywhere but letter-K-letter sequences present is
    the signature of the ligature swap.
    """
    corrupted = "The EKective Date. The Chief Revenue OKicer shall be suKicient."
    assert detect_ff_corruption(corrupted) is True


@pytest.mark.unit
def test_detect_ff_corruption_false_when_document_has_real_ff():
    """
    A document containing ordinary "ff" words is not corrupted, so a name like
    McKinsey must not be touched.
    """
    healthy = "McKinsey made a different offer to the staff regarding effective dates."
    assert detect_ff_corruption(healthy) is False
    assert repair_glyphs(healthy, repair_ff=detect_ff_corruption(healthy)) == healthy


@pytest.mark.unit
def test_normalize_collapses_corrupted_and_clean_headings():
    """The two spellings must reduce to the same key once repair is on."""
    assert normalize("7.5 EKect of Termination.", repair_ff=True) == normalize(
        "7.5 Effect of Termination", repair_ff=True
    )


# ============================================================================
# Page mapping
# ============================================================================

@pytest.mark.unit
def test_page_for_offset_maps_each_page_span():
    pages, _ = make_pages("aaaa", "bbbb", "cccc")
    page_map = build_page_map(pages)

    assert page_for_offset(0, page_map) == 1
    assert page_for_offset(3, page_map) == 1
    assert page_for_offset(4, page_map) == 2   # first char of page 2
    assert page_for_offset(7, page_map) == 2
    assert page_for_offset(8, page_map) == 3


@pytest.mark.unit
def test_page_for_offset_clamps_past_end_of_document():
    """A section running to EOF must still report a usable end page."""
    pages, full = make_pages("aaaa", "bbbb")
    page_map = build_page_map(pages)
    assert page_for_offset(len(full) + 50, page_map) == 2


@pytest.mark.unit
def test_build_page_map_recomputes_missing_offsets():
    """The module stays usable with a hand-built bundle that omits offsets."""
    page_map = build_page_map([{"page": 1, "text": "abc"}, {"page": 2, "text": "de"}])
    assert page_map[0] == {"page": 1, "start_offset": 0, "end_offset": 3}
    assert page_map[1] == {"page": 2, "start_offset": 3, "end_offset": 5}


# ============================================================================
# Heading location
# ============================================================================

@pytest.mark.unit
def test_locate_headings_exact_match():
    _, full = make_pages("Intro text\nSECTION 1: ALPHA\nbody\nSECTION 2: BETA\nmore")
    offsets = locate_headings(["SECTION 1: ALPHA", "SECTION 2: BETA"], full)

    assert offsets == [full.index("SECTION 1"), full.index("SECTION 2")]


@pytest.mark.unit
def test_locate_headings_survives_ff_corruption():
    """
    The canary. The document says "EKect"; the model reports "Effect". Without
    repair-aware matching this section is silently lost.
    """
    _, full = make_pages(
        "preamble\n7.4 Termination for Convenience. blah\n"
        "7.5 EKect of Termination. Upon expiry the parties shall\n"
    )
    (offset,) = locate_headings(["7.5 Effect of Termination"], full)

    assert offset is not None
    assert full[offset:].startswith("7.5 EKect of Termination")


@pytest.mark.unit
def test_locate_headings_survives_ligature_corruption():
    _, full = make_pages("intro\n8.1 Conﬁdentiality. Each party acknowledges\n")
    (offset,) = locate_headings(["8.1 Confidentiality"], full)

    assert offset is not None
    assert full[offset:].startswith("8.1 Conﬁdentiality")


@pytest.mark.unit
def test_locate_headings_is_monotonic_for_repeated_text():
    """
    Identical heading text appearing twice must resolve to successive
    occurrences, not both to the first.
    """
    _, full = make_pages("SCHEDULE A\nfirst body\nSCHEDULE A\nsecond body\n")
    first, second = locate_headings(["SCHEDULE A", "SCHEDULE A"], full)

    assert first == full.index("SCHEDULE A")
    assert second == full.index("SCHEDULE A", first + 1)
    assert first != second


@pytest.mark.unit
def test_locate_headings_retries_from_top_when_out_of_order():
    """A model that reports sections out of order should still be located."""
    _, full = make_pages("SECTION 1: ALPHA\nbody\nSECTION 2: BETA\nbody\n")
    offsets = locate_headings(["SECTION 2: BETA", "SECTION 1: ALPHA"], full)

    assert offsets == [full.index("SECTION 2"), full.index("SECTION 1")]


@pytest.mark.unit
def test_locate_headings_returns_none_for_absent_heading():
    _, full = make_pages("SECTION 1: ALPHA\nbody\n")
    offsets = locate_headings(["SECTION 9: NOTHING LIKE THIS AT ALL"], full)

    assert offsets == [None]


@pytest.mark.unit
def test_located_offset_skips_whitespace_before_heading():
    """
    Normalization ignores newlines, so a candidate can anchor on the blank line
    above a heading. Left uncorrected that reports the previous page whenever a
    section opens a page, so the offset must land on the heading itself.
    """
    pages, full = make_pages("page one body\n \n", "SECTION 2: BETA\nbody\n")
    (offset,) = locate_headings(["SECTION 2: BETA"], full)

    assert full[offset] == "S"
    assert page_for_offset(offset, build_page_map(pages)) == 2


# ============================================================================
# Measurement
# ============================================================================

@pytest.mark.unit
def test_measure_sections_reports_pages_and_counts():
    pages, full = make_pages(
        "SECTION 1: ALPHA\none two three\n",
        "SECTION 2: BETA\nfour five\n",
    )
    sections = measure_sections(["SECTION 1: ALPHA", "SECTION 2: BETA"], pages, full)

    assert [s["section_name"] for s in sections] == [
        "SECTION 1: ALPHA",
        "SECTION 2: BETA",
    ]
    assert sections[0]["start_page"] == 1
    assert sections[1]["start_page"] == 2
    # "SECTION 1: ALPHA one two three" -> 6 words, heading included.
    assert sections[0]["word_count"] == count_words(full[: full.index("SECTION 2")])


@pytest.mark.unit
def test_measure_sections_last_section_runs_to_end_of_document():
    pages, full = make_pages("SECTION 1: ALPHA\nbody here\nSECTION 2: BETA\ntail words\n")
    sections = measure_sections(["SECTION 1: ALPHA", "SECTION 2: BETA"], pages, full)

    assert sections[-1]["end_offset"] == len(full)
    assert sections[-1]["word_count"] == count_words(full[full.index("SECTION 2"):])


@pytest.mark.unit
def test_measure_sections_excludes_text_before_first_heading():
    """Front matter belongs to no section, so counts sum to less than the whole."""
    pages, full = make_pages("Cover page words here\nSECTION 1: ALPHA\nbody\n")
    sections = measure_sections(["SECTION 1: ALPHA"], pages, full)

    assert sum(s["word_count"] for s in sections) < count_words(full)


@pytest.mark.unit
def test_measure_sections_are_contiguous_and_non_overlapping():
    pages, full = make_pages(
        "SECTION 1: ALPHA\na b c\nSECTION 2: BETA\nd e\nSECTION 3: GAMMA\nf\n"
    )
    sections = measure_sections(
        ["SECTION 1: ALPHA", "SECTION 2: BETA", "SECTION 3: GAMMA"], pages, full
    )

    for earlier, later in zip(sections, sections[1:]):
        assert earlier["end_offset"] == later["start_offset"]
        assert earlier["start_page"] <= later["start_page"]


@pytest.mark.unit
def test_measure_sections_drops_headings_it_cannot_locate():
    """A hallucinated heading is skipped rather than corrupting the output."""
    pages, full = make_pages("SECTION 1: ALPHA\nbody\n")
    sections = measure_sections(
        ["SECTION 1: ALPHA", "SECTION 12: ENTIRELY INVENTED HEADING"], pages, full
    )

    assert [s["section_name"] for s in sections] == ["SECTION 1: ALPHA"]


@pytest.mark.unit
def test_section_name_comes_from_document_not_from_the_model():
    """
    The output carries the document's own wording, so a model that paraphrases
    a heading does not change what is reported.
    """
    pages, full = make_pages("SECTION 7: TERM AND TERMINATION\nbody words\n")
    sections = measure_sections(["SECTION 7 - Term and Termination"], pages, full)

    assert sections[0]["section_name"] == "SECTION 7: TERM AND TERMINATION"


@pytest.mark.unit
def test_section_name_is_repaired_when_document_is_corrupted():
    """The reported name should be readable, not carry the extraction damage."""
    pages, full = make_pages(
        "7.5 EKect of Termination. Upon expiry the parties shall settle\n"
    )
    sections = measure_sections(["7.5 Effect of Termination"], pages, full)

    assert sections[0]["section_name"] == "7.5 Effect of Termination"


@pytest.mark.unit
def test_measure_sections_handles_no_headings():
    pages, full = make_pages("just some text\n")
    assert measure_sections([], pages, full) == []


@pytest.mark.unit
def test_count_words_is_whitespace_split():
    assert count_words("one two  three\nfour") == 4
    assert count_words("") == 0


# ============================================================================
# Reporting what was dropped
# ============================================================================

@pytest.mark.unit
def test_unmatched_headings_names_only_the_ones_it_could_not_find():
    """The partition handler logs these so a hallucinated heading is traceable."""
    _, full = make_pages("1. Definitions\nbody\n2. Term\nmore body\n")

    assert unmatched_headings(["1. Definitions", "2. Term"], full) == []
    assert unmatched_headings(
        ["1. Definitions", "9. Invented Section", "2. Term"], full
    ) == ["9. Invented Section"]


# ============================================================================
# CLI entry point
#
# scripts/word_count.py doubles as a standalone tool for checking a bundle
# outside a workflow run, which is how the section maths gets debugged without
# spending an API call.
# ============================================================================

def _bundle(tmp_path, headings, *page_texts):
    pages, _ = make_pages(*page_texts)
    path = tmp_path / "bundle.json"
    path.write_text(json.dumps({"headings": headings, "pages": pages}))
    return path


@pytest.mark.unit
def test_cli_measures_a_bundle_from_a_file(tmp_path, capsys):
    path = _bundle(tmp_path, ["1. Definitions", "2. Term"], "1. Definitions\nbody\n2. Term\nmore\n")

    assert main(["word_count.py", str(path)]) == 0

    sections = json.loads(capsys.readouterr().out)["sections"]
    assert [section["section_name"] for section in sections] == ["1. Definitions", "2. Term"]


@pytest.mark.unit
def test_cli_reads_a_bundle_from_stdin(tmp_path, capsys, monkeypatch):
    path = _bundle(tmp_path, ["1. Definitions"], "1. Definitions\nbody\n")
    monkeypatch.setattr("sys.stdin", io.StringIO(path.read_text()))

    assert main(["word_count.py", "-"]) == 0

    assert json.loads(capsys.readouterr().out)["sections"][0]["section_name"] == "1. Definitions"


@pytest.mark.unit
def test_cli_warns_about_headings_it_could_not_locate(tmp_path, capsys):
    path = _bundle(tmp_path, ["1. Definitions", "9. Invented"], "1. Definitions\nbody\n")

    assert main(["word_count.py", str(path)]) == 0

    captured = capsys.readouterr()
    assert "1 heading(s) could not be located" in captured.err
    assert len(json.loads(captured.out)["sections"]) == 1


@pytest.mark.unit
def test_cli_rejects_a_bundle_with_no_headings(tmp_path, capsys):
    path = _bundle(tmp_path, [], "body\n")

    assert main(["word_count.py", str(path)]) == 1
    assert "no 'headings'" in capsys.readouterr().err


@pytest.mark.unit
def test_cli_requires_a_source_argument(capsys):
    assert main(["word_count.py"]) == 1
    assert "expected a bundle path" in capsys.readouterr().err

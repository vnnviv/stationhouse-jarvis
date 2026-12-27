"""References, made only from what a source's own record says."""
import json

from stationhouse_jarvis import research, web_sources
from test_companion import home, jarvis, said  # noqa: F401
from test_research import session, studying, talk  # noqa: F401

FULL = {"where": "Paper", "title": "A 50% rule & more", "url": "https://arxiv.org/abs/1", "date": "2026", "venue": "Journal of Tests", "doi": "10.1/x", "authors": ["Zoë Müller", "Bo Li", "C D", "E F"]}
SITE = {"where": "Website", "title": "A blog", "url": "https://example.org/a", "date": ""}


def test_a_reference_leaves_out_what_is_not_known():
    assert research.reference(FULL) == "Zoë Müller, Bo Li, C D et al. (2026). A 50% rule & more. Journal of Tests. https://doi.org/10.1/x"
    assert research.reference(SITE) == "A blog. Website. https://example.org/a"


def test_the_file_for_reference_tools(tmp_path):
    out = research.bibtex([FULL, dict(FULL), SITE])
    assert "@article{muller202650," in out and "@article{muller202650-2," in out and "@misc{websiteblog," in out
    assert r"title = {{A 50\% rule \& more}}" in out and "author = {Zoë Müller and Bo Li and C D and E F}" in out
    assert out.count("{") == out.count("}") and "year = {}" not in out and "read on" in out


def test_authors_come_from_the_record(monkeypatch):
    row = {"display_name": "T", "publication_year": 2026, "doi": "https://doi.org/10.1/x", "abstract_inverted_index": {"We": [0]}, "authorships": [{"author": {"display_name": "Bo Li"}}, {"author": {}}],
           "primary_location": {"landing_page_url": "https://e.org/1", "source": None}}
    monkeypatch.setattr(web_sources, "fetch", lambda *a, **k: ("application/json", json.dumps({"results": [row]})))
    (p,) = web_sources.papers("x")
    assert p["authors"] == ["Bo Li"] and p["doi"] == "10.1/x" and p["venue"] == ""


def test_saving_writes_both_files_and_picking_up_still_works(studying):  # noqa: F811
    c, desk, s = studying
    s.sources[s.quotes[0]["source"]]["authors"] = ["Bo Li"]
    c.hear("Who wrote this?")
    assert "by Bo Li" in said(desk)[-1]
    s.save()
    (notes,), (refs,) = s.folder.glob("*.md"), s.folder.glob("*.bib")
    assert notes.stem == refs.stem and "## References" in notes.read_text(encoding="utf-8") and "author = {Bo Li}" in refs.read_text(encoding="utf-8")
    s.close()
    assert s.resume()

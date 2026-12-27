"""Reading PDFs, with a small one that is made here."""
import pytest

from stationhouse_jarvis import web_sources as web


def made(pages: list) -> bytes:
    """A real PDF with these lines on its pages."""
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", f"<< /Type /Pages /Count {len(pages)} /Kids [{' '.join(f'{4 + 2 * i} 0 R' for i in range(len(pages)))}] >>", "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    for i, lines in enumerate(pages):
        words = "BT /F1 11 Tf 14 TL 60 740 Td " + " ".join(f"({line}) Tj T*" for line in lines) + " ET"
        objects += [f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents {5 + 2 * i} 0 R >>", f"<< /Length {len(words)} >>\nstream\n{words}\nendstream"]
    out, spots = b"%PDF-1.4\n", []
    for i, o in enumerate(objects, 1):
        spots.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n".encode()
    table = "".join(f"{at:010d} 00000 n \n" for at in spots)
    return out + f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n{table}trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{len(out)}\n%%EOF".encode()


PAPER = made([["Journal of Tests", "We asked forty pupils to learn words with and with-", "out pictures. Those who saw pictures remembered", "more words after one week.", "1"],
              ["Journal of Tests", "The gain was smaller for older pupils. We tested", "only one school, so this may not hold elsewhere.", "2"],
              ["Journal of Tests", "A larger study would need pupils from many schools and", "several countries to say more about it.", "3"],
              ["Journal of Tests", "References", "Someone. A paper that should not be quoted from here.", "4"]])


def give(monkeypatch, body, kind="application/pdf"):
    monkeypatch.setattr(web, "_get", lambda url, headers, timeout, most: (kind, "utf-8", body[:most]))


@pytest.mark.parametrize("kind", ["application/pdf", "application/octet-stream"])
def test_a_link_to_a_pdf_is_read_in_whole_sentences(monkeypatch, kind):
    give(monkeypatch, PAPER, kind)
    text = web.page("https://example.org/a.pdf")["text"]
    assert "learn words with and without pictures. Those who saw pictures remembered more words after one week." in text
    assert "We tested only one school, so this may not hold elsewhere." in text
    assert "Journal of Tests" not in text and "should not be quoted" not in text


def test_a_broken_or_empty_pdf_is_said_plainly(monkeypatch):
    give(monkeypatch, b"%PDF-1.4 broken")
    with pytest.raises(web.WebError, match="damaged"):
        web.page("https://example.org/a.pdf")
    give(monkeypatch, made([[]]))
    with pytest.raises(web.WebError, match="scan"):
        web.page("https://example.org/a.pdf")
    monkeypatch.setattr(web, "MAX_PDF", 50)
    give(monkeypatch, PAPER)
    with pytest.raises(web.WebError, match="too large"):
        web.page("https://example.org/a.pdf")


def test_a_whole_paper_falls_back_to_its_pdf(monkeypatch):
    asked = []

    def no(url, *a):
        asked.append(url)
        raise web.WebError("no")
    monkeypatch.setattr(web, "page", no)
    monkeypatch.setattr(web, "pdf", lambda url: asked.append(url) or ("T", "all of it"))
    assert web.whole_paper("https://arxiv.org/abs/2001.08361") == "all of it"
    assert web.whole_paper("https://doi.org/10.1/x", "https://example.org/free.pdf") == "all of it"
    assert asked == ["https://arxiv.org/html/2001.08361", "https://arxiv.org/pdf/2001.08361", "https://example.org/free.pdf"]

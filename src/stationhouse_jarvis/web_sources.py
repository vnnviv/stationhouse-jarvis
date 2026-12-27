"""Looks things up on the public web for one research question: papers, Wikipedia, open web search and pages by link.

Only the search words leave the computer, and only after the person allows a web search for that question.
None of these services needs an account.
"""
from __future__ import annotations

import html
import io
import ipaddress
import json
import os
import re
import socket
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

AGENT = "stationhouse-jarvis/0.1 (open-source research helper)"
MAX_PAGE = 2_000_000
MAX_PDF, MOST_PAGES, MOST_SECONDS = 25_000_000, 80, 40  # a long paper is about 40 pages


class WebError(RuntimeError):
    """A problem with one web source, in plain words."""


class Partly(WebError):
    """One place didn't work and another one did. `rows` holds what that one found."""

    def __init__(self, place: str, why: str, rows: list):
        super().__init__(why)
        self.place, self.rows = place, rows


def _public(url: str) -> str:
    """The address, when it is an ordinary https page. Links on pages must not reach into the person's own network."""
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.port not in (None, 443):
        raise WebError("I can only read ordinary https:// pages.")
    try:
        found = {a[4][0] for a in socket.getaddrinfo(parts.hostname, 443, proto=socket.IPPROTO_TCP)}
    except OSError:
        raise WebError("I couldn't find that website.") from None
    if not found or not all(ipaddress.ip_address(a.split("%")[0]).is_global for a in found):
        raise WebError("That address isn't on the public web, so I won't open it.")
    return url


class _Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, _public(newurl))
        if new and new.host != req.host:  # a key is only for the site it was made for
            for name in ("Authorization", "Api-key"):
                new.remove_header(name)
        return new


def fetch(url: str, headers: dict | None = None, timeout: float = 10) -> tuple[str, str]:
    """A page's kind and text."""
    kind, letters, body = _get(url, headers, timeout, MAX_PAGE)
    try:
        return kind, body.decode(letters, "replace")
    except LookupError:  # a page that names an alphabet nobody knows
        return kind, body.decode("utf-8", "replace")


def _get(url: str, headers: dict | None, timeout: float, most: int) -> tuple[str, str, bytes]:
    # Quote anything a person pasted that isn't allowed in an address, such as a space or an accent.
    url = urllib.parse.quote(url.strip(), safe="%/:=&?~#+!$,;'@()*[]")
    req = urllib.request.Request(_public(url), headers={"User-Agent": AGENT, **(headers or {})})
    try:
        with urllib.request.build_opener(_Redirects).open(req, timeout=timeout) as r:
            return r.headers.get_content_type(), r.headers.get_content_charset() or "utf-8", r.read(most)
    except urllib.error.HTTPError as e:
        try:
            spent = e.code == 429 and b"daily_budget" in e.read(5000)  # how OpenAlex says it
        except OSError:
            spent = False
        if spent:
            raise WebError("Its free searches for today are used up. They come back at midnight UTC.") from None
        raise WebError("That site is busy. Try again in a minute." if e.code in (429, 503) else f"That site refused (error {e.code}).") from None
    except (OSError, LookupError, ValueError):
        raise WebError("That site didn't answer.") from None


def _json(url: str, **params) -> dict:
    headers = params.pop("headers", None)
    try:
        return json.loads(fetch(url + "?" + urllib.parse.urlencode(params), headers)[1])
    except ValueError:
        raise WebError("That site sent an answer I can't read.") from None


def _clean(text: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text or "")).split())


# ---- the places to look

def papers(words: str, most: int = 6, since: str = "") -> list:
    """Research papers and preprints, with their abstracts, from OpenAlex. `since` is a day, such as 2024-01-01."""
    return _works(search=words, per_page=most, **({"filter": f"from_publication_date:{since}"} if since else {}))


def _openalex(path: str, **what) -> dict:
    """It allows a number of searches a day without a key, and ten times as many with a free one."""
    key = os.environ.get("OPENALEX_KEY")
    return _json("https://api.openalex.org/works" + path, **what, headers={"Authorization": f"Bearer {key}"} if key else None)


def _works(**what) -> list:
    data = _openalex("", select="id,doi,display_name,publication_year,abstract_inverted_index,primary_location,cited_by_count,is_retracted,authorships,best_oa_location", **what)
    out = []
    for w in data.get("results") or []:
        order = sorted((at, word) for word, spots in (w.get("abstract_inverted_index") or {}).items() for at in spots)
        place = w.get("primary_location") or {}
        url = place.get("landing_page_url") or w.get("doi") or ""
        if not order or not url.startswith("https://"):
            continue
        facts = ["retracted" if w.get("is_retracted") else "", "" if place.get("is_published") else "may not be peer reviewed", f"cited {w.get('cited_by_count') or 0} times"]
        out.append({"where": "Paper", "title": _clean(w.get("display_name")), "url": url, "date": str(w.get("publication_year") or ""),
                    "about": ", ".join(filter(None, facts)), "text": _clean(re.sub(r"\$\$|\\(?=%)", "", " ".join(word for _, word in order))), "retracted": bool(w.get("is_retracted")), "id": str(w.get("id") or "").rsplit("/", 1)[-1],
                    "authors": [n for a in w.get("authorships") or [] if (n := _clean((a.get("author") or {}).get("display_name")))], "venue": _clean((place.get("source") or {}).get("display_name")),
                    "pdf": (w.get("best_oa_location") or {}).get("pdf_url") or place.get("pdf_url") or "",
                    "doi": re.sub(r"^https?://(dx\.)?doi\.org/", "", str(w.get("doi") or ""))})
    return out


def related(source: dict, later: bool, most: int = 25) -> list:
    """The papers that cite this one, or the ones it cites, the most cited first."""
    name = source.get("id") or ""
    if not re.fullmatch(r"W\d+", name):
        url = source.get("url", "")
        if m := _ARXIV.search(url):
            name = f"doi:10.48550/arxiv.{m[1] or m[2]}"
        elif m := re.match(r"https://(?:dx\.)?doi\.org/(10\.\S+)", url):
            name = f"doi:{m[1]}"
        else:
            raise WebError("I can only follow research papers, and this isn't one I can look up.")
    work = _openalex("/" + urllib.parse.quote(name, safe=":/"), select="id,referenced_works")
    short = lambda i: str(i or "").rsplit("/", 1)[-1]  # noqa: E731
    if later:
        return _works(filter=f"cites:{short(work.get('id'))}", sort="cited_by_count:desc", per_page=most)
    cited = [short(i) for i in work.get("referenced_works") or []][:100]  # as many as one request may name
    return _works(filter="openalex:" + "|".join(cited), sort="cited_by_count:desc", per_page=most) if cited else []


_arxiv_turn, _arxiv_last = threading.Lock(), [0.0]


def arxiv(words: str, most: int = 6, since: str = "") -> list:
    """Preprints from arXiv itself, most of them about computer science, physics and maths."""
    terms = [f'all:"{w}"' for w in dict.fromkeys(re.findall(r"[^\W_]+(?:-[^\W_]+)*", words))][:8]
    days = f" AND submittedDate:[{since.replace('-', '')}0000 TO 299912312359]" if since else ""
    entries: list = []
    for joined in (" AND ", " OR ") if len(terms) > 1 else (" AND ",) if terms else ():  # all of the words first
        with _arxiv_turn:  # arXiv asks for three seconds between requests
            time.sleep(max(0.0, _arxiv_last[0] + 3 - time.monotonic()))
            try:
                body = fetch("https://export.arxiv.org/api/query?" + urllib.parse.urlencode({"search_query": f"({joined.join(terms)}){days}" if days else joined.join(terms), "max_results": most, "sortBy": "relevance"}))[1]
            finally:
                _arxiv_last[0] = time.monotonic()
        try:
            entries = ET.fromstring(body).findall("{*}entry")
        except ET.ParseError:
            raise WebError("That site sent an answer I can't read.") from None
        if entries:
            break
    out = []
    for e in entries:
        say = lambda name: _clean(e.findtext("{*}" + name) or "")  # noqa: B023, E731
        if not (m := re.search(r"arxiv\.org/abs/(.+?)(?:v\d+)?$", say("id"))) or not say("summary"):  # its errors come as an entry too
            continue
        gone = bool(re.search(r"\bwithdrawn\b", say("comment") + say("summary")[:200], re.I))
        out.append({"where": "Paper", "title": say("title"), "url": f"https://arxiv.org/abs/{m[1]}", "date": say("published")[:4],
                    "about": ("withdrawn, " if gone else "") + "may not be peer reviewed", "text": say("summary"), "retracted": gone,
                    "authors": [_clean(a.text or "") for a in e.findall("{*}author/{*}name")], "venue": "arXiv", "doi": say("doi")})
    return out


def any_papers(words: str, since: str = "") -> list:
    """Papers from OpenAlex, and from arXiv when OpenAlex has none or doesn't answer, so that one site can't leave someone without papers."""
    trouble = None
    try:
        if found := papers(words, since=since):
            return found
    except WebError as e:
        trouble = e
    try:
        found = arxiv(words, since=since)
    except WebError as e:
        if trouble:
            raise WebError(f"{trouble} arXiv didn't work either.") from None
        print(f"arXiv: {e}", file=sys.stderr)
        return []
    if trouble:
        raise Partly("OpenAlex", f"{trouble} These papers come from arXiv only." if found else f"{trouble} arXiv had nothing for these words.", found)
    return found


def wikipedia(words: str, most: int = 3) -> list:
    data = _json("https://en.wikipedia.org/w/api.php", action="query", generator="search", gsrsearch=words, gsrlimit=most, prop="extracts|info",
                 exintro=1, explaintext=1, exlimit=most, inprop="url", format="json")
    pages = sorted(((data.get("query") or {}).get("pages") or {}).values(), key=lambda p: p.get("index", 0))
    return [{"where": "Wikipedia", "title": p.get("title", ""), "url": p.get("canonicalurl") or p.get("fullurl", ""), "date": (p.get("touched") or "")[:4],
             "about": "background, anyone can edit it", "text": _clean(p.get("extract"))} for p in pages if p.get("extract")]


def shared_links(words: str, most: int = 4) -> list:
    """Web pages that people shared on Hacker News, such as research blogs."""
    data = _json("https://hn.algolia.com/api/v1/search", query=words, optionalWords=words, tags="story", hitsPerPage=most * 2)
    rows = [{"where": "Website", "title": _clean(r.get("title")), "url": r["url"], "date": str(r.get("created_at") or "")[:4], "about": urllib.parse.urlsplit(r["url"]).hostname or "", "text": ""}
            for r in data.get("hits") or [] if str(r.get("url") or "").startswith("https://") and not r["url"].lower().endswith(".pdf")]
    return rows[:most]


def websites(words: str) -> list:
    """The independent search engine first, and shared links when it is busy."""
    try:
        if found := marginalia(words):
            return found
    except WebError as e:
        print(f"Marginalia: {e}", file=sys.stderr)
    return [{**r, "about": f"{r['about']}, shared on Hacker News"} for r in shared_links(words)]


def marginalia(words: str, most: int = 4) -> list:
    """Independent websites, from Marginalia, an open-source search engine. Its shared key is often busy, so a free one can be set."""
    data = _json("https://api2.marginalia-search.com/search", query=words, count=most, dc=1, headers={"API-Key": os.environ.get("MARGINALIA_KEY") or "public"})
    return [{"where": "Website", "title": _clean(r.get("title")) or r["url"], "url": r["url"], "date": "", "about": urllib.parse.urlsplit(r["url"]).hostname or "",
             "text": _clean(r.get("description"))} for r in data.get("results") or [] if str(r.get("url", "")).startswith("https://")]


class _Text(HTMLParser):
    """The readable words of a page, without its menus and scripts."""
    SKIP = {"script", "style", "noscript", "nav", "header", "footer", "aside", "form", "svg", "button", "template"}
    BREAKS = {"p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "br", "tr", "blockquote", "section", "article", "pre"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.name, self.skipping, self.titled = [], "", [], False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skipping.append(tag)
        elif tag == "title":
            self.titled = not self.name
        elif tag in self.BREAKS:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in self.skipping:  # an unclosed one inside it ends here too
            del self.skipping[self.skipping.index(tag):]
        elif tag == "title":
            self.titled = False
        elif tag in self.BREAKS:
            self.out.append("\n")

    def handle_data(self, data):
        if self.titled:
            self.name += data
        elif not self.skipping:
            self.out.append(data)


def page(url: str, most: int = 60_000) -> dict:
    """One page by its link."""
    kind, body = fetch(url)
    if kind == "application/pdf" or body.startswith("%PDF-"):
        name, text = pdf(url)
        host = urllib.parse.urlsplit(url).hostname or ""
        return {"where": "Website", "title": name or host, "url": url, "date": "", "about": f"{host}, a PDF", "text": text[:most]}
    if kind not in ("text/html", "application/xhtml+xml", "text/plain", "text/markdown"):
        raise WebError("I can only read web pages and PDFs, not other files.")
    if "html" not in kind:
        name, text = "", body
    else:
        reader = _Text()
        reader.feed(body)
        reader.close()
        name, text = " ".join(reader.name.split()), "".join(reader.out)
    text = re.sub(r"\[(\d+|citation needed)\]", "", text)  # footnote marks
    lines = [" ".join(line.split()) for line in text.splitlines()]
    text = "\n".join(line for line in lines if len(line.split()) > 5)  # shorter ones are mostly menus
    if len(text) < 200:
        raise WebError("I couldn't find readable text on that page. It may need a sign-in.")
    host = urllib.parse.urlsplit(url).hostname or ""
    return {"where": "Website", "title": name or host, "url": url, "date": "", "about": host, "text": text[:most]}


def pdf(url: str) -> tuple[str, str]:
    """The title and the words of a PDF, with each paragraph on one line and without the reference list."""
    import pypdf  # here, because it is only needed for this

    _, _, body = _get(url, None, 30, MAX_PDF + 1)
    if len(body) > MAX_PDF:
        raise WebError("That PDF is too large for me to read.")
    try:
        file, until, pages = pypdf.PdfReader(io.BytesIO(body)), time.monotonic() + MOST_SECONDS, []
        for one in list(file.pages[:MOST_PAGES]):
            pages.append(one.extract_text() or "")
            if time.monotonic() > until:
                break
        name = _clean(str((file.metadata or {}).get("/Title") or ""))
    except Exception as e:  # a broken file can fail in many ways
        print(f"reading a PDF: {type(e).__name__}", file=sys.stderr)
        raise WebError("I couldn't read that PDF. It may be damaged or locked.") from None
    text = _paragraphs(pages)
    if len(text) < 200:
        raise WebError("I found no words in that PDF. It may be a scan.")
    return name if len(name.split()) > 1 else "", text


def _paragraphs(pages: list) -> str:
    """PDFs break every line where it ends on paper. Join them again, and cut the text into parts of a few sentences."""
    lines = [" ".join(line.split()) for one in pages for line in one.splitlines()]
    end = next((i for i in range(len(lines) - 1, len(lines) // 3, -1) if re.fullmatch(r"(\d+\.? )?(references|bibliography)", lines[i], re.I)), len(lines))
    often = {line for line in set(lines) if len(pages) > 3 and lines.count(line) > len(pages) / 2}  # what is on top of every page
    text = "\n".join(line for line in lines[:end] if line and line not in often and not re.fullmatch(r"[\d\W]+", line))
    text = re.sub(r"(?<=[a-z])-\n(?=[a-z])", "", text).replace("\n", " ")
    text = re.sub(r"[\ufb00-\ufb06]", lambda m: unicodedata.normalize("NFKC", m[0]), text)
    out, part = [], ""
    for s in re.split(r"(?<=[.!?])\s+(?=[\"'(\[A-Z0-9])", text):
        if len(part) + len(s) > 700 and part:
            out.append(part)
            part = ""
        part = f"{part} {s}".strip()
    return "\n".join([*out, part])


_ARXIV = re.compile(r"arxiv\.org/(?:abs|pdf|html)/(\d{4}\.\d{4,5})|10\.48550/arxiv\.(\d{4}\.\d{4,5})", re.I)


def whole_paper(url: str, file: str = "") -> str:
    """All of a paper: arXiv's web version, which keeps its order best, then its PDF, then the free PDF that OpenAlex knows of (`file`)."""
    tries = []
    if m := _ARXIV.search(url):
        tries = [lambda: page(f"https://arxiv.org/html/{m[1] or m[2]}", 200_000)["text"], lambda: pdf(f"https://arxiv.org/pdf/{m[1] or m[2]}")[1]]
    if file.startswith("https://"):
        tries.append(lambda: pdf(file)[1])
    if not tries:
        raise WebError("I know of no free copy of the whole paper.")
    for n, get in enumerate(tries, 1):
        try:
            return get()[:300_000]
        except WebError as e:
            if n == len(tries):
                raise WebError(f"I couldn't get the whole paper. {e}") from None
    return ""


def look(words: str, since: str = "") -> tuple[list, list]:
    """Everything found for these words, and what went wrong, so that a missing source is never hidden. With a day, only papers, because nothing else says when it was written."""
    import concurrent.futures

    found, trouble = [], []
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        jobs = [(name, pool.submit(get, words)) for name, get in ((("Papers", lambda w: any_papers(w, since)),) if since else (("Papers", any_papers), ("Wikipedia", wikipedia), ("Web search", websites)))]
        for name, job in jobs:
            try:
                got = job.result()
            except Partly as e:
                trouble.append(f"{e.place}: {e}")
                got = e.rows
            except WebError as e:
                trouble.append(f"{name}: {e}")
                continue
            except Exception as e:  # an unexpected answer from one site must not lose the others
                print(f"{name}: {type(e).__name__}: {e}", file=sys.stderr)
                trouble.append(f"{name}: it sent an answer I can't read.")
                continue
            found += [{**r, "for": words} for r in got]
        sites = [r for r in found if r["where"] == "Website"][:3]  # a search result shows a line or two, so read the page
        for r, job in [(r, pool.submit(page, r["url"])) for r in sites]:
            try:
                r["text"] = job.result()["text"]
            except Exception as e:
                print(f"reading a page: {type(e).__name__}", file=sys.stderr)
    return found, trouble

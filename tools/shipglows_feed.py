#!/usr/bin/env python3
"""Read RSS 2.0, Atom 1.0, and RSS 1.0/RDF feeds as Markdown (standard library only)."""

from __future__ import annotations

from html import unescape
import re
from urllib.parse import urljoin, urlsplit
import xml.etree.ElementTree as ET

from shipglows_html import html_to_markdown

FEED_CONTENT_TYPES = (
    "application/rss+xml",
    "application/atom+xml",
    "application/rdf+xml",
    "application/xml",
    "text/xml",
)
DEFAULT_MAX_ITEMS = 50
FULL_MAX_ITEMS = 200
DEFAULT_ITEM_MAX_CHARS = 1200

_XML_SAFETY_RE = re.compile(r"<!(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)
_TAG_HINT_RE = re.compile(r"<[a-zA-Z][^>]*>")
_WHITESPACE_RUN_RE = re.compile(r"[ \t\r\f\v]+")


def is_feed_content_type(content_type: str) -> bool:
    """True when Content-Type names an XML/RSS/Atom feed (excluding XHTML)."""
    media_type = content_type.split(";", 1)[0].strip().lower()
    if not media_type or media_type == "application/xhtml+xml":
        return False
    return media_type in FEED_CONTENT_TYPES or media_type.endswith("+xml")


def looks_like_feed(text: str) -> bool:
    """Cheap sniff for XML/RSS/Atom feeds when a server sends text/plain."""
    sample = text.lstrip("\ufeff \t\r\n")[:1024].lower()
    return sample.startswith(("<?xml", "<rss", "<feed", "<rdf:rdf"))


def _local(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[1]
    return tag


def _safe_parse_xml(text: str) -> ET.Element | None:
    """Parse XML text after rejecting DOCTYPE/ENTITY declarations."""
    cleaned = text.lstrip("\ufeff \t\r\n")
    if not cleaned or _XML_SAFETY_RE.search(cleaned[:8192]):
        return None
    try:
        return ET.fromstring(cleaned)
    except ET.ParseError:
        return None


def _child_text(element: ET.Element, *names: str) -> str:
    wanted = tuple(name.lower() for name in names)
    for target in wanted:
        for child in element:
            if _local(child.tag).lower() == target:
                text = "".join(child.itertext()).strip()
                if text:
                    return text
    return ""


def _children(element: ET.Element, name: str) -> list[ET.Element]:
    target = name.lower()
    return [child for child in element if _local(child.tag).lower() == target]


def _safe_http_url(candidate: str, base_url: str) -> str:
    raw = candidate.strip()
    if not raw:
        return ""
    resolved = urljoin(base_url, raw)
    if urlsplit(resolved).scheme.lower() in ("http", "https"):
        return resolved
    return ""


def _clean_text(raw: str) -> str:
    return " ".join(unescape(raw).split())


def _clean_entry_body(raw: str, base_url: str, *, full: bool) -> str:
    if not raw or not raw.strip():
        return ""
    text = unescape(raw).strip()
    if _TAG_HINT_RE.search(text):
        _, body = html_to_markdown(text, base_url, full=True)
    else:
        lines = [_WHITESPACE_RUN_RE.sub(" ", line).strip() for line in text.splitlines()]
        body = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    if not full and len(body) > DEFAULT_ITEM_MAX_CHARS:
        cutoff = body[: DEFAULT_ITEM_MAX_CHARS - 1].rstrip()
        if " " in cutoff and len(cutoff) > DEFAULT_ITEM_MAX_CHARS // 2:
            cutoff = cutoff.rsplit(" ", 1)[0].rstrip()
        body = cutoff + "…"
    return body


def _atom_link(element: ET.Element, base_url: str) -> str:
    fallback = ""
    for child in _children(element, "link"):
        href = _safe_http_url(child.attrib.get("href", ""), base_url)
        if not href:
            continue
        rel = child.attrib.get("rel", "alternate").strip().lower()
        if rel == "alternate":
            return href
        if not fallback and rel != "self":
            fallback = href
    return fallback


def _atom_author(element: ET.Element) -> str:
    for author_el in _children(element, "author"):
        name = _child_text(author_el, "name")
        if name:
            return _clean_text(name)
        direct = "".join(author_el.itertext()).strip()
        if direct:
            return _clean_text(direct)
    return ""


def _parse_rss_or_rdf(root: ET.Element, url: str, *, is_rdf: bool, full: bool) -> dict:
    channels = _children(root, "channel")
    channel = channels[0] if channels else root
    raw_items = _children(root, "item") if is_rdf else _children(channel, "item")
    if not raw_items and not is_rdf:
        raw_items = _children(root, "item")

    title = _clean_text(_child_text(channel, "title"))
    site = _safe_http_url(_child_text(channel, "link"), url)
    updated = _clean_text(_child_text(channel, "lastBuildDate", "pubDate", "date"))
    description = _clean_entry_body(_child_text(channel, "description", "subtitle"), url, full=full)

    entries = []
    for item in raw_items:
        item_title = _clean_text(_child_text(item, "title")) or "(Untitled)"
        item_link = _safe_http_url(_child_text(item, "link"), url)
        item_date = _clean_text(_child_text(item, "pubDate", "date", "published", "updated"))
        item_author = _clean_text(_child_text(item, "author", "creator"))
        if full:
            raw_body = _child_text(item, "encoded", "description", "summary")
        else:
            raw_body = _child_text(item, "description", "summary", "encoded")
        item_body = _clean_entry_body(raw_body, item_link or site or url, full=full)
        entries.append({
            "title": item_title,
            "link": item_link,
            "published": item_date,
            "author": item_author,
            "body": item_body,
        })
    return {
        "title": title,
        "site": site,
        "updated": updated,
        "description": description,
        "entries": entries,
    }


def _parse_atom(root: ET.Element, url: str, *, full: bool) -> dict:
    title = _clean_text(_child_text(root, "title"))
    site = _atom_link(root, url)
    updated = _clean_text(_child_text(root, "updated", "published"))
    description = _clean_entry_body(_child_text(root, "subtitle", "tagline"), url, full=full)

    entries = []
    for entry in _children(root, "entry"):
        entry_title = _clean_text(_child_text(entry, "title")) or "(Untitled)"
        entry_link = _atom_link(entry, url)
        entry_date = _clean_text(_child_text(entry, "published", "updated"))
        entry_author = _atom_author(entry) or _clean_text(_child_text(entry, "creator"))
        if full:
            raw_body = _child_text(entry, "content", "summary")
        else:
            raw_body = _child_text(entry, "summary", "content")
        entry_body = _clean_entry_body(raw_body, entry_link or site or url, full=full)
        entries.append({
            "title": entry_title,
            "link": entry_link,
            "published": entry_date,
            "author": entry_author,
            "body": entry_body,
        })
    return {
        "title": title,
        "site": site,
        "updated": updated,
        "description": description,
        "entries": entries,
    }


def feed_to_markdown(text: str, url: str, *, full: bool = False) -> tuple[str, str] | None:
    """Parse RSS 2.0, Atom 1.0, or RSS 1.0/RDF into (title, markdown), else None."""
    root = _safe_parse_xml(text)
    if root is None:
        return None
    root_name = _local(root.tag).lower()
    if root_name == "rss":
        parsed = _parse_rss_or_rdf(root, url, is_rdf=False, full=full)
    elif root_name == "feed":
        parsed = _parse_atom(root, url, full=full)
    elif root_name == "rdf":
        parsed = _parse_rss_or_rdf(root, url, is_rdf=True, full=full)
    else:
        return None

    title = parsed["title"] or url
    entries = parsed["entries"]
    max_items = FULL_MAX_ITEMS if full else DEFAULT_MAX_ITEMS
    shown = entries[:max_items]

    lines = [f"# {title}", ""]
    lines.append(f"- Feed: {url}")
    if parsed["site"] and parsed["site"] != url:
        lines.append(f"- Site: {parsed['site']}")
    if parsed["updated"]:
        lines.append(f"- Updated: {parsed['updated']}")
    count_label = f"{len(shown)} of {len(entries)}" if len(entries) > len(shown) else str(len(entries))
    lines.append(f"- Entries: {count_label}")
    if parsed["description"]:
        lines += ["", parsed["description"]]

    if shown:
        lines += ["", "## Entries"]
        for entry in shown:
            heading = f"[{entry['title']}]({entry['link']})" if entry["link"] else entry["title"]
            lines += ["", f"### {heading}"]
            if entry["published"]:
                lines.append(f"- Published: {entry['published']}")
            if entry["author"]:
                lines.append(f"- Author: {entry['author']}")
            if entry["body"]:
                lines += ["", entry["body"]]

    return title, "\n".join(lines).strip() + "\n"

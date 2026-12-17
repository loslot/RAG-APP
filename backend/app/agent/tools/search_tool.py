"""Optional external knowledge/web search tool with SSRF guards and timeouts."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import ipaddress
import logging
import re
import socket
import urllib.parse

import httpx
from lxml import html as lxml_html
from pydantic import BaseModel, Field

from ...rag.retrieval import Source
from .registry import ToolContext, ToolOutcome, ToolSpec

log = logging.getLogger("rag.agent.search")

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:130.0) Gecko/20100101 Firefox/130.0",
    "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}
_SKIP_TAGS = ("script", "style", "noscript", "svg", "nav", "footer", "header", "aside")


@dataclass
class WebResult:
    title: str
    url: str
    domain: str
    snippet: str
    content: str = ""
    score: float = 0.9


class SearchKnowledgeArgs(BaseModel):
    query: str = Field(
        min_length=1,
        max_length=500,
        description="Public web search query when uploaded documents do not answer the question.",
    )
    max_results: int = Field(default=4, ge=1, le=8)


def _domain(url: str) -> str:
    host = urllib.parse.urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else (host or url)


def _clean_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def is_safe_public_url(url: str) -> bool:
    """Reject non-HTTP schemes, localhost, and private/reserved IP targets (SSRF safety)."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False
    host = parsed.hostname.lower()
    if host in ("localhost", "localhost.localdomain") or host.endswith(".local"):
        return False
    try:
        ip = ipaddress.ip_address(host)
        return (
            ip.is_global
            and not ip.is_private
            and not ip.is_loopback
            and not ip.is_link_local
            and not ip.is_reserved
            and not ip.is_multicast
            and not ip.is_unspecified
        )
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
        for info in infos:
            addr = info[4][0]
            ip = ipaddress.ip_address(addr)
            if not (
                ip.is_global
                and not ip.is_private
                and not ip.is_loopback
                and not ip.is_link_local
                and not ip.is_reserved
                and not ip.is_multicast
                and not ip.is_unspecified
            ):
                return False
    except OSError:
        # DNS may not resolve in offline/mocked tests; rely on hostname check above.
        return True
    return True


def _unwrap_ddg_url(href: str) -> str:
    if href.startswith("//"):
        href = "https:" + href
    parsed = urllib.parse.urlparse(href)
    if "duckduckgo.com" in parsed.netloc:
        uddg = urllib.parse.parse_qs(parsed.query).get("uddg")
        if uddg:
            return uddg[0]
    return href


def _unwrap_yahoo_url(href: str) -> str:
    m = re.search(r"/RU=([^/]+)/", href)
    return urllib.parse.unquote(m.group(1)) if m else href


def _search_ddg_lite(query: str, max_results: int) -> list[WebResult]:
    r = httpx.get(
        "https://lite.duckduckgo.com/lite/",
        params={"q": query},
        headers=_HEADERS,
        timeout=6.0,
        follow_redirects=True,
    )
    if r.status_code != 200:
        return []
    doc = lxml_html.fromstring(r.text)
    links = doc.xpath('//a[contains(@class, "result-link")]')
    snips = doc.xpath('//td[contains(@class, "result-snippet")]')
    results: list[WebResult] = []
    for i, a in enumerate(links):
        url = _unwrap_ddg_url((a.get("href") or "").strip())
        if not is_safe_public_url(url) or "duckduckgo.com/y.js" in url:
            continue
        title = _clean_ws(a.text_content()) or _domain(url)
        snippet = _clean_ws(snips[i].text_content()) if i < len(snips) else ""
        results.append(
            WebResult(
                title=title,
                url=url,
                domain=_domain(url),
                snippet=snippet,
                score=round(max(0.55, 0.96 - len(results) * 0.06), 2),
            )
        )
        if len(results) >= max_results:
            break
    return results


def _search_yahoo(query: str, max_results: int) -> list[WebResult]:
    r = httpx.get(
        "https://search.yahoo.com/search",
        params={"p": query},
        headers=_HEADERS,
        timeout=6.0,
        follow_redirects=True,
    )
    if r.status_code != 200:
        return []
    doc = lxml_html.fromstring(r.text)
    cards = doc.xpath('//div[contains(@class, "compTitle")]/..')
    results: list[WebResult] = []
    for card in cards:
        anchors = card.xpath('.//div[contains(@class, "compTitle")]//a')
        if not anchors:
            continue
        url = _unwrap_yahoo_url((anchors[0].get("href") or "").strip())
        if not is_safe_public_url(url) or "yahoo.com" in _domain(url):
            continue
        title = _clean_ws(" ".join(anchors[0].xpath(".//h3//text()") or [anchors[0].text_content()]))
        snip_nodes = card.xpath('.//div[contains(@class, "compText")]//text()')
        snippet = _clean_ws(" ".join(snip_nodes))
        results.append(
            WebResult(
                title=title or _domain(url),
                url=url,
                domain=_domain(url),
                snippet=snippet,
                score=round(max(0.55, 0.95 - len(results) * 0.06), 2),
            )
        )
        if len(results) >= max_results:
            break
    return results


def _search_wikipedia(query: str, lang: str, max_results: int) -> list[WebResult]:
    wikis = ["km", "en"] if lang == "km" else ["en"]
    results: list[WebResult] = []
    for wiki in wikis:
        if len(results) >= max_results:
            break
        r = httpx.get(
            f"https://{wiki}.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "generator": "search",
                "gsrsearch": query,
                "gsrlimit": max_results,
                "prop": "extracts|info",
                "exintro": True,
                "explaintext": True,
                "exchars": 1600,
                "inprop": "url",
                "format": "json",
            },
            headers={"User-Agent": "LosRAG/1.0 (agent-search-tool)"},
            timeout=6.0,
        )
        if r.status_code != 200:
            continue
        pages = r.json().get("query", {}).get("pages", {})
        for page in sorted(pages.values(), key=lambda p: p.get("index", 999)):
            url = page.get("fullurl") or ""
            extract = _clean_ws(page.get("extract") or "")
            title = page.get("title") or _domain(url)
            if not url or not extract or not is_safe_public_url(url):
                continue
            results.append(
                WebResult(
                    title=f"{title} - Wikipedia",
                    url=url,
                    domain=f"{wiki}.wikipedia.org",
                    snippet=extract[:300],
                    content=extract,
                    score=round(max(0.6, 0.94 - len(results) * 0.06), 2),
                )
            )
            if len(results) >= max_results:
                break
    return results


def search_websites(query: str, lang: str = "en", max_results: int = 4) -> list[WebResult]:
    """Search public web sources for `query` with automatic fallback providers."""
    seen: set[str] = set()
    collected: list[WebResult] = []

    def add_batch(batch: list[WebResult]) -> None:
        for item in batch:
            if item.url in seen:
                continue
            seen.add(item.url)
            collected.append(item)
            if len(collected) >= max_results:
                break

    for name, fn in (
        ("ddg_lite", lambda: _search_ddg_lite(query, max_results)),
        ("yahoo", lambda: _search_yahoo(query, max_results)),
        ("wikipedia", lambda: _search_wikipedia(query, lang, max_results)),
    ):
        if len(collected) >= max_results:
            break
        if name == "wikipedia" and collected:
            break
        try:
            add_batch(fn())
        except Exception as exc:
            log.warning("Web search provider %s failed: %s: %s", name, type(exc).__name__, exc)

    return collected[:max_results]


def fetch_page_text(url: str, max_chars: int = 2200) -> str:
    """Fetch a public webpage and extract readable body text (empty string on failure)."""
    current_url = url
    try:
        r = None
        for _ in range(4):
            if not is_safe_public_url(current_url):
                return ""
            r = httpx.get(current_url, headers=_HEADERS, timeout=5.0, follow_redirects=False)
            if r.is_redirect and r.headers.get("location"):
                current_url = urllib.parse.urljoin(current_url, r.headers["location"])
                continue
            break
        if r is None or r.status_code >= 400:
            return ""
        ctype = r.headers.get("content-type", "").lower()
        if "text/html" not in ctype and "text/plain" not in ctype:
            return ""
        if "text/plain" in ctype:
            return _clean_ws(r.text)[:max_chars]
        doc = lxml_html.fromstring(r.text)
        for tag in _SKIP_TAGS:
            for node in doc.xpath(f"//{tag}"):
                parent = node.getparent()
                if parent is not None:
                    parent.remove(node)
        body = doc.xpath("//main | //article | //body")
        root = body[0] if body else doc
        return _clean_ws(root.text_content())[:max_chars]
    except Exception:
        return ""


def enrich_results(results: list[WebResult], max_fetch: int = 3, max_chars: int = 2200) -> list[WebResult]:
    """Fetch readable page text for top results that do not already have extracts."""
    targets = [r for r in results[:max_fetch] if not r.content]
    if not targets:
        return results
    with ThreadPoolExecutor(max_workers=len(targets)) as pool:
        texts = list(pool.map(lambda r: fetch_page_text(r.url, max_chars=max_chars), targets))
    for item, text in zip(targets, texts):
        if text:
            item.content = text
            if not item.snippet:
                item.snippet = text[:300]
    return results


def _handle_search_knowledge(args: SearchKnowledgeArgs, ctx: ToolContext) -> ToolOutcome:
    if not ctx.allow_web_search:
        return ToolOutcome(output="External web search is disabled.")
    limit = min(args.max_results, ctx.web_max_results)
    results = search_websites(args.query, ctx.lang, limit)
    if not results:
        return ToolOutcome(output=f"No web search results found for '{args.query}'.")
    enrich_results(results)

    sources = [
        Source(
            n=i,
            doc_id="",
            file_name=r.domain,
            page=0,
            location=r.domain,
            start_sec=-1.0,
            score=r.score,
            snippet=(r.snippet or r.content)[:300],
            source_type="web",
            url=r.url,
            title=r.title,
        )
        for i, r in enumerate(results, start=1)
    ]
    texts = [(r.content or r.snippet or r.title).strip() for r in results]
    urls = [{"title": r.title, "url": r.url, "domain": r.domain} for r in results]
    lines = [
        f"- {r.title} ({r.url}): {(r.content or r.snippet)[:350]}" for r in results
    ]
    return ToolOutcome(
        output=f"Found {len(results)} web source(s):\n" + "\n".join(lines),
        sources=sources,
        evidence_texts=texts,
        urls=urls,
    )


SEARCH_KNOWLEDGE_SPEC = ToolSpec(
    name="search_knowledge",
    description="Search public websites when local uploaded documents lack the answer.",
    args_schema=SearchKnowledgeArgs,
    handler=_handle_search_knowledge,
    requires_web=True,
)

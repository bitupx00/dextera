"""Investigacion web para el agente (sin dependencias: urllib + regex).

search(): busqueda web via DuckDuckGo (html/lite). read(): descarga y limpia
una pagina. El agente usa estas capacidades para APRENDER lo que necesita
(controles de un juego, documentacion de una app, como resolver un dialogo).
"""
from __future__ import annotations

import html as html_mod
import json
import re
import urllib.parse
import urllib.request

UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")


UA_API = "DexteraAgent/0.1 (agente de escritorio; github.com/bitupx00)"


def _fetch(url: str, timeout: float = 20.0, api: bool = False) -> str:
    headers = {"User-Agent": UA_API if api else UA,
               "Accept-Language": "es,en"}
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="ignore")


def search(query: str, limit: int = 5) -> list[dict]:
    """Busca en fuentes accesibles sin JS: MediaWiki (wiki del juego +
    Wikipedia), DDG Instant Answer y DDG lite por POST. Devuelve
    [{title, url, snippet}, ...]."""
    results: list[dict] = []
    q = urllib.parse.quote(query)
    seen: set[str] = set()

    def add(title: str, url: str, snippet: str = "") -> None:
        if not title or not url.startswith("http") or url in seen:
            return
        seen.add(url)
        results.append({"title": title[:160], "url": url,
                        "snippet": snippet[:280]})

    # 1) MediaWiki del wiki de RimWorld (documentacion del juego)
    try:
        api = ("https://rimworldwiki.com/api.php?action=query&list=search"
               f"&srsearch={q}&format=json&srlimit=3")
        d = json.loads(_fetch(api, api=True))
        for r in d.get("query", {}).get("search", []):
            add(r["title"], "https://rimworldwiki.com/wiki/"
                + urllib.parse.quote(str(r["title"]).replace(" ", "_")),
                re.sub(r"<[^>]+>", " ", str(r.get("snippet", ""))))
    except Exception:
        pass

    # 2) Wikipedia en espanol (conocimiento general, con reintento por sugerencia)
    try:
        api = ("https://es.wikipedia.org/w/api.php?action=query&list=search"
               f"&srsearch={q}&format=json&srlimit=3")
        d = json.loads(_fetch(api, api=True))
        hits = d.get("query", {}).get("search", [])
        sug = d.get("query", {}).get("searchinfo", {}).get("suggestion")
        if not hits and sug:
            d = json.loads(_fetch(api.replace("srsearch=" + q,
                                              "srsearch=" + urllib.parse.quote(sug)),
                                   api=True))
            hits = d.get("query", {}).get("search", [])
        for r in hits:
            add(r["title"], "https://es.wikipedia.org/wiki/"
                + urllib.parse.quote(str(r["title"]).replace(" ", "_")),
                re.sub(r"<[^>]+>", " ", str(r.get("snippet", ""))))
    except Exception:
        pass

    # 3) DDG Instant Answer (resumen oficial)
    try:
        d = json.loads(_fetch(
            f"https://api.duckduckgo.com/?q={q}&format=json&no_html=1"))
        if d.get("AbstractText"):
            add(d.get("AbstractSource", "duckduckgo"),
                d.get("AbstractURL", "https://duckduckgo.com"),
                d["AbstractText"])
        for t in d.get("RelatedTopics", [])[:3]:
            if isinstance(t, dict) and t.get("Text") and t.get("FirstURL"):
                add(t["Text"][:80], t["FirstURL"])
    except Exception:
        pass

    # 4) DDG lite por POST (a veces evita la proteccion anti-bot)
    if not results:
        try:
            req = urllib.request.Request(
                "https://lite.duckduckgo.com/lite/",
                data=urllib.parse.urlencode({"q": query}).encode(),
                headers={"User-Agent": UA,
                         "Content-Type": "application/x-www-form-urlencoded"})
            with urllib.request.urlopen(req, timeout=20) as r:
                html_txt = r.read().decode("utf-8", errors="ignore")
            rows = re.findall(
                r'<a[^>]+class="result-link"[^>]+href="([^"]+)"[^>]*>(.*?)</a>',
                html_txt, re.S)
            for url, title in rows:
                m = re.search(r"uddg=([^&]+)", url)
                if m:
                    url = urllib.parse.unquote(m.group(1))
                add(re.sub(r"<[^>]+>", "", title).strip(), url)
                if len(results) >= limit:
                    break
        except Exception:
            pass

    return results[:limit]


def search_summary(query: str, limit: int = 4) -> str:
    """Texto listo para la observacion del agente."""
    rs = search(query, limit)
    if not rs:
        return f"sin resultados para: {query}"
    lines = [f"busqueda '{query}':"]
    for r in rs:
        lines.append(f"- {r['title']} <{r['url']}>"
                     + (f" | {r.get('snippet', '')[:160]}" if r.get("snippet") else ""))
    lines.append("(usa web_read sobre una URL para leer el contenido completo)")
    return "\n".join(lines)

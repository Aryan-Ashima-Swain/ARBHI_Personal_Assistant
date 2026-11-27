"""News RSS aggregator tool."""

from __future__ import annotations

import logging
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

logger = logging.getLogger("arbhi.tools.news")

RSS_FEEDS: dict[str, str] = {
    "world": "https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en",
    "technology": "https://feeds.feedburner.com/TechCrunch/",
    "business": "https://search.cnbc.com/rs/search/combinedrender?source=cnbcnews&titles=true&type=rss",
}


def get_news(topic: str = "world", limit: int = 5) -> str:
    """Fetch top news headlines for a category or search topic.

    Args:
        topic: News category ('world', 'technology', 'business') or a search topic/place.
        limit: Maximum number of headlines to return (1-10).
    """
    clean_topic = (topic or "world").strip()
    key = clean_topic.lower()
    limit = max(1, min(int(limit), 10))

    if key in RSS_FEEDS:
        url = RSS_FEEDS[key]
    else:
        q = urllib.parse.quote(clean_topic)
        url = f"https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en"

    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ARBHI-Assistant/2.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            xml_data = resp.read()
        root = ET.fromstring(xml_data)
        headlines = []
        for item in root.findall(".//item")[:limit]:
            title = item.find("title")
            if title is not None and title.text:
                headlines.append(f"- {title.text.strip()}")
        if headlines:
            return f"Top {clean_topic} headlines:\n" + "\n".join(headlines)
        return f"No headlines found for '{clean_topic}'."
    except Exception as exc:
        logger.warning("Failed to fetch news for %r: %s", clean_topic, exc)
        return f"Could not fetch news for '{clean_topic}': {exc}"

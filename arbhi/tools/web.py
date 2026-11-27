"""Web search and weather tools using webbrowser and urllib.parse (no shell=True)."""

from __future__ import annotations

import json
import logging
import urllib.parse
import urllib.request
import webbrowser

logger = logging.getLogger("arbhi.tools.web")

SITE_SEARCH_ROUTES: dict[str, str] = {
    "youtube": "https://www.youtube.com/results?search_query={q}",
    "amazon": "https://www.amazon.in/s?k={q}",
    "flipkart": "https://www.flipkart.com/search?q={q}",
    "wikipedia": "https://en.wikipedia.org/wiki/Special:Search?search={q}",
    "netflix": "https://www.netflix.com/search?q={q}",
    "reddit": "https://www.reddit.com/search/?q={q}",
    "google": "https://www.google.com/search?q={q}",
}

SITE_HOME_URLS: dict[str, str] = {
    "youtube": "https://www.youtube.com",
    "amazon": "https://www.amazon.in",
    "flipkart": "https://www.flipkart.com",
    "wikipedia": "https://en.wikipedia.org",
    "netflix": "https://www.netflix.com",
    "reddit": "https://www.reddit.com",
    "google": "https://www.google.com",
    "github": "https://github.com",
}


def open_website_search(website: str = "google", query: str = "") -> str:
    """Open a website or search on a supported site in the default web browser.

    Args:
        website: Target site name (e.g. 'google', 'youtube', 'amazon', 'wikipedia', 'reddit').
        query: Search query string. Leave empty to open the site's home page.
    """
    site = website.lower().strip() or "google"
    clean_query = query.strip()

    if not clean_query and site in SITE_HOME_URLS:
        url = SITE_HOME_URLS[site]
        webbrowser.open(url)
        return f"Opened {site} in your browser."

    encoded_query = urllib.parse.quote_plus(clean_query or site)
    if site in SITE_SEARCH_ROUTES:
        url = SITE_SEARCH_ROUTES[site].format(q=encoded_query)
    else:
        url = SITE_SEARCH_ROUTES["google"].format(
            q=urllib.parse.quote_plus(f"{site} {clean_query}".strip())
        )

    webbrowser.open(url)
    return f"Searching {website} for '{clean_query or site}'."


def get_weather(city: str = "") -> str:
    """Fetch current weather conditions for a city, or the host's approximate location if omitted.

    Args:
        city: City name (e.g. 'Chennai', 'New Delhi', 'London'). Leave empty for local weather.
    """
    loc_query = urllib.parse.quote(city.strip()) if city and city.strip() else ""
    url = f"https://wttr.in/{loc_query}?format=j1"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ARBHI-Assistant/2.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        curr = data["current_condition"][0]
        area = data["nearest_area"][0]["areaName"][0]["value"]
        country = data["nearest_area"][0]["country"][0]["value"]
        temp_c = curr["temp_C"]
        feels_like = curr.get("FeelsLikeC", temp_c)
        desc = curr["weatherDesc"][0]["value"]
        humidity = curr["humidity"]
        return (
            f"Weather in {area}, {country}: {desc}, {temp_c}°C "
            f"(feels like {feels_like}°C), humidity {humidity}%."
        )
    except Exception as exc:
        logger.warning("Weather lookup failed for %r: %s", city, exc)
        return f"Could not fetch weather data for '{city or 'local area'}': {exc}"

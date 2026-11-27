"""Unified tool registry that binds PolicyGate authorization to every tool call."""

from __future__ import annotations

import logging
from typing import Any, Callable

from arbhi.brain.memory import VectorMemory
from arbhi.config import ArbhiConfig
from arbhi.safety.policy import PolicyGate
from arbhi.tools.apps import open_system_app
from arbhi.tools.files import read_local_file, write_local_file
from arbhi.tools.hardware import scan_hardware_health
from arbhi.tools.mail import get_mail_summary
from arbhi.tools.news import get_news
from arbhi.tools.screen import analyze_live_screen
from arbhi.tools.stocks import get_stock_price
from arbhi.tools.system import close_app, control_media, control_volume, get_current_time, shutdown_or_lock
from arbhi.tools.web import get_weather, open_website_search

logger = logging.getLogger("arbhi.tools.registry")


class ToolRegistry:
    """Registers ARBHI tools and enforces PolicyGate checks before execution."""

    def __init__(self, config: ArbhiConfig, policy: PolicyGate, memory: VectorMemory):
        self.config = config
        self.policy = policy
        self.memory = memory
        self._callables = self._build_callables()

    def _guard(self, name: str, fn: Callable[..., str], **kwargs: Any) -> str:
        allowed, reason = self.policy.authorize(name, kwargs)
        if not allowed:
            return f"Permission denied for '{name}': {reason}"
        try:
            return str(fn(**kwargs))
        except Exception as exc:
            logger.exception("Tool '%s' failed", name)
            return f"Tool '{name}' encountered an error: {exc}"

    def _build_callables(self) -> list[Callable[..., str]]:
        def tool_get_current_time() -> str:
            """Get the current local date and time."""
            return self._guard("get_current_time", get_current_time)

        def tool_get_weather(city: str = "") -> str:
            """Get current weather for a city (or local area if city is empty).

            Args:
                city: City name such as 'Chennai', 'Mumbai', or 'London'.
            """
            return self._guard("get_weather", get_weather, city=city)

        def tool_get_news(topic: str = "world", limit: int = 5) -> str:
            """Fetch top news headlines for a category or search topic.

            Args:
                topic: Category ('world', 'technology', 'business') or topic name.
                limit: Number of headlines (1-10).
            """
            return self._guard("get_news", get_news, topic=topic, limit=limit)

        def tool_get_stock_price(symbol_or_company: str) -> str:
            """Fetch live stock price for a ticker symbol or company name.

            Args:
                symbol_or_company: Stock ticker (e.g. 'AAPL', 'RELIANCE.NS') or company name (e.g. 'Apple').
            """
            return self._guard(
                "get_stock_price", get_stock_price, symbol_or_company=symbol_or_company
            )

        def tool_open_system_app(app_name: str) -> str:
            """Open an allow-listed Windows application (calculator, notepad, paint, chrome, edge, explorer, terminal).

            Args:
                app_name: Name of the application to open.
            """
            return self._guard("open_system_app", open_system_app, app_name=app_name)

        def tool_open_website_search(website: str = "google", query: str = "") -> str:
            """Open a website or search on a site (google, youtube, amazon, flipkart, wikipedia, reddit) in the browser.

            Args:
                website: Target website name.
                query: Search query, or empty to open the site homepage.
            """
            return self._guard(
                "open_website_search",
                open_website_search,
                website=website,
                query=query,
            )

        def tool_scan_hardware_health() -> str:
            """Run Windows hardware diagnostics (CPU, RAM, disk SMART health, battery wear, GPU, updates)."""
            return self._guard("scan_hardware_health", scan_hardware_health)

        def tool_read_local_file(file_path: str) -> str:
            """Read text content from a local file (requires user permission).

            Args:
                file_path: Path to the local file.
            """
            return self._guard("read_local_file", read_local_file, file_path=file_path)

        def tool_write_local_file(file_path: str, content: str) -> str:
            """Write text content to a local file (requires user permission).

            Args:
                file_path: Destination file path.
                content: Text content to write.
            """
            return self._guard(
                "write_local_file", write_local_file, file_path=file_path, content=content
            )

        def tool_analyze_live_screen(question: str = "Describe what is currently on my screen.") -> str:
            """Capture the user's screen and analyze it with vision AI (sends screenshot to cloud API if Gemini is used).

            Args:
                question: Question about what is on the screen.
            """
            return self._guard(
                "analyze_live_screen",
                lambda question: analyze_live_screen(question, self.config),
                question=question,
            )

        def tool_get_mail_summary(limit: int = 5) -> str:
            """Check recent unread emails from the user's configured IMAP inbox.

            Args:
                limit: Maximum number of unread emails to return.
            """
            return self._guard(
                "get_mail_summary",
                lambda limit: get_mail_summary(self.config.mail_config_file, limit=limit),
                limit=limit,
            )

        def tool_memorize_fact(fact: str) -> str:
            """Save an important user preference or fact to long-term memory.

            Args:
                fact: Concise statement to remember.
            """
            return self._guard("memorize_fact", self.memory.memorize_fact, fact=fact)

        def tool_search_memory(query: str, limit: int = 3) -> str:
            """Search long-term memory for facts relevant to a query.

            Args:
                query: Search query.
                limit: Maximum memories to return.
            """
            return self._guard("search_memory", self.memory.search_memory, query=query, limit=limit)

        def tool_control_volume(action: str, steps: int = 5) -> str:
            """Control Windows system volume ('up', 'down', or 'mute').

            Args:
                action: 'up', 'down', or 'mute'.
                steps: Volume steps for up/down.
            """
            return self._guard("control_volume", control_volume, action=action, steps=steps)

        def tool_control_media(action: str) -> str:
            """Control media playback ('play_pause', 'next', 'previous', 'stop').

            Args:
                action: Media playback command.
            """
            return self._guard("control_media", control_media, action=action)

        def tool_close_app(process_name: str) -> str:
            """Close a running Windows application by executable name (requires confirmation).

            Args:
                process_name: Executable name like 'notepad.exe'.
            """
            return self._guard("close_app", close_app, process_name=process_name)

        def tool_shutdown_or_lock(action: str) -> str:
            """Lock the screen, shut down, or restart Windows (requires explicit confirmation).

            Args:
                action: 'lock', 'shutdown', or 'restart'.
            """
            return self._guard("shutdown_or_lock", shutdown_or_lock, action=action)

        fns = [
            tool_get_current_time,
            tool_get_weather,
            tool_get_news,
            tool_get_stock_price,
            tool_open_system_app,
            tool_open_website_search,
            tool_scan_hardware_health,
            tool_read_local_file,
            tool_write_local_file,
            tool_analyze_live_screen,
            tool_get_mail_summary,
            tool_memorize_fact,
            tool_search_memory,
            tool_control_volume,
            tool_control_media,
            tool_close_app,
            tool_shutdown_or_lock,
        ]
        # Give clean __name__ without "tool_" prefix so TOOL_TIERS & LLM tool names match
        for fn in fns:
            fn.__name__ = fn.__name__.removeprefix("tool_")
        return fns

    @property
    def callables(self) -> list[Callable[..., str]]:
        return list(self._callables)

    def execute_by_name(self, name: str, args: dict[str, Any] | None = None) -> str:
        """Invoke a registered tool by name (used by Ollama/manual tool loops)."""
        args = args or {}
        for fn in self._callables:
            if fn.__name__ == name:
                return fn(**args)
        return f"Unknown tool '{name}'."

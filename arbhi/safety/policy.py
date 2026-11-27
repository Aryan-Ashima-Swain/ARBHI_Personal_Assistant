"""Three-tier policy gate (safe / ask_first / dangerous) called before every tool run."""

from __future__ import annotations

import logging
from enum import Enum
from typing import Any, Callable

from arbhi.safety.audit import AuditLogger
from arbhi.safety.permissions import PermissionManager

logger = logging.getLogger("arbhi.safety.policy")


class Tier(str, Enum):
    SAFE = "safe"
    ASK_FIRST = "ask_first"
    DANGEROUS = "dangerous"


TOOL_TIERS: dict[str, Tier] = {
    # Safe: auto-run
    "get_current_time": Tier.SAFE,
    "get_weather": Tier.SAFE,
    "get_news": Tier.SAFE,
    "get_stock_price": Tier.SAFE,
    "scan_hardware_health": Tier.SAFE,
    "open_system_app": Tier.SAFE,
    "open_website_search": Tier.SAFE,
    "search_memory": Tier.SAFE,
    "memorize_fact": Tier.SAFE,
    "control_volume": Tier.SAFE,
    "control_media": Tier.SAFE,
    # Ask first: spoken or dialog confirmation
    "read_local_file": Tier.ASK_FIRST,
    "write_local_file": Tier.ASK_FIRST,
    "analyze_live_screen": Tier.ASK_FIRST,
    "get_mail_summary": Tier.ASK_FIRST,
    "close_app": Tier.ASK_FIRST,
    "control_window": Tier.ASK_FIRST,
    "set_brightness": Tier.ASK_FIRST,
    # Dangerous: typed or GUI confirmation only
    "delete_local_file": Tier.DANGEROUS,
    "shutdown_or_lock": Tier.DANGEROUS,
}


class PolicyGate:
    """Enforces tool tier authorization and logs every decision."""

    def __init__(
        self,
        permissions: PermissionManager,
        audit: AuditLogger,
        ask_fn: Callable[[str, str], bool] | None = None,
        gui_confirm_fn: Callable[[str, str], bool] | None = None,
    ):
        self.permissions = permissions
        self.audit = audit
        self.ask_fn = ask_fn
        self.gui_confirm_fn = gui_confirm_fn

    def get_tier(self, tool_name: str) -> Tier:
        return TOOL_TIERS.get(tool_name, Tier.DANGEROUS)

    def authorize(self, tool_name: str, args: dict[str, Any] | None = None) -> tuple[bool, str]:
        """Authorize a tool call according to its tier. Returns (allowed, reason)."""
        args = args or {}
        tier = self.get_tier(tool_name)

        if tier == Tier.SAFE:
            self.audit.record(tool_name, tier.value, "allow", args, "safe tier")
            return True, "Allowed (safe tier)."

        if tier == Tier.ASK_FIRST:
            if tool_name in ("read_local_file", "write_local_file") and "file_path" in args:
                allowed = self.permissions.request_path_permission(
                    f"Tool: {tool_name}", str(args["file_path"]), high_risk=False
                )
            elif self.ask_fn is not None:
                allowed = self.ask_fn(tool_name, self._describe_action(tool_name, args))
            else:
                allowed = self._default_gui_confirm(tool_name, args, high_risk=False)

            decision = "allow" if allowed else "deny"
            self.audit.record(tool_name, tier.value, decision, args, "ask_first confirmation")
            return allowed, "Allowed by user." if allowed else "Denied by user."

        # Tier.DANGEROUS: never auto-allowed by voice alone; requires GUI/typed confirmation
        if self.gui_confirm_fn is not None:
            allowed = self.gui_confirm_fn(tool_name, self._describe_action(tool_name, args))
        else:
            allowed = self._default_gui_confirm(tool_name, args, high_risk=True)

        decision = "allow" if allowed else "deny"
        self.audit.record(tool_name, tier.value, decision, args, "dangerous confirmation")
        return allowed, "Allowed by explicit confirmation." if allowed else "Denied (dangerous action)."

    def _default_gui_confirm(self, tool_name: str, args: dict[str, Any], high_risk: bool) -> bool:
        target = self._describe_action(tool_name, args)
        choice = self.permissions.confirm_fn(f"Execute {tool_name}", target, high_risk)
        return choice in ("yes", "yes_scoped")

    @staticmethod
    def _describe_action(tool_name: str, args: dict[str, Any]) -> str:
        if tool_name == "analyze_live_screen":
            return "Capture screen and send image to cloud vision API"
        return f"{tool_name}({', '.join(f'{k}={v!r}' for k, v in args.items())})"

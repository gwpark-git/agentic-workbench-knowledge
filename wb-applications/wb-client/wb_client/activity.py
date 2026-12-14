"""Validate the independently versioned public activity projection."""
import re

from .contract import encode
from .errors import require

REASONS = {"unsupported", "ambiguous_turn", "unattributed_input", "source_limit",
           "source_changed", "window_expired"}
TOOLS = {"Command activity", "Workbench tool activity", "Tool activity", "File change activity",
         "Search activity", "Image inspection", "Agent collaboration"}


def validate_page(value, handle, *, limit=16):
    fields = {"request_handle", "coverage", "reason", "items", "next", "more", "sealed"}
    require(type(value) is dict and set(value) == fields and value["request_handle"] == handle
            and len(encode(value)) <= 32 * 1024, "protocol_error", "Invalid request activity page.")
    coverage, reason, items = value["coverage"], value["reason"], value["items"]
    require(type(coverage) is str and coverage in {"pending_turn", "live", "gap", "unavailable"}
            and (reason is None or type(reason) is str and reason in REASONS)
            and (reason is None) == (coverage in {"pending_turn", "live"})
            and type(items) is list and type(limit) is int and 1 <= limit <= 32 and len(items) <= limit
            and (not items or coverage == "live")
            and type(value["more"]) is bool and type(value["sealed"]) is bool
            and (not value["sealed"] or coverage == "live" and not value["more"]),
            "protocol_error", "Invalid request activity coverage.")
    cursor = value["next"]
    require((cursor is None or type(cursor) is str
             and re.fullmatch(r"[0-9]{1,5}\.[a-f0-9]{32}\.[a-f0-9]{32}", cursor))
            and (not (items or value["more"]) or cursor is not None),
            "protocol_error", "Invalid request activity continuation.")
    previous = None
    revisions = {}
    for row in items:
        common = {"seq", "item", "revision", "kind", "state"}
        require(type(row) is dict and type(row.get("seq")) is int and 1 <= row["seq"] <= 99999
                and (previous is None or row["seq"] == previous + 1)
                and type(row.get("item")) is str and re.fullmatch("[a-f0-9]{32}", row["item"])
                and type(row.get("revision")) is int and 1 <= row["revision"] <= 2
                and row["revision"] > revisions.get(row["item"], 0),
                "protocol_error", "Invalid activity item identity.")
        if row.get("kind") == "commentary":
            require(set(row) == common | {"text"} and row["state"] == "completed" and row["revision"] == 1
                    and type(row["text"]) is str and row["text"].strip()
                    and len(row["text"].encode()) <= 2048,
                    "protocol_error", "Invalid public commentary item.")
        else:
            require(set(row) == common | {"label"} and row.get("kind") == "tool"
                    and ((row["revision"] == 1 and row["state"] == "observed") or
                         (row["revision"] == 2 and row["state"] in ("completed", "failed", "declined")))
                    and type(row["label"]) is str and row["label"] in TOOLS,
                    "protocol_error", "Invalid public tool activity.")
        previous = row["seq"]
        revisions[row["item"]] = row["revision"]
    return value

"""Effective Notebook limits for an authenticated Workbench connection."""
from dataclasses import asdict, dataclass

from wb_client import ClientError

from .editing import InterfaceError


@dataclass(frozen=True)
class Capacity:
    expanded: bool = False
    message_bytes: int = 32768
    fragment_bytes: int = 16384
    fragment_count: int = 8
    logical_request_bytes: int = 65536
    attachment_bytes: int = 16384
    logical_result_bytes: int = 65536
    returned_source_bytes: int = 32768
    answer_bytes: int = 262144
    note_bytes: int = 4096
    http_body_bytes: int = 100000
    model_context_tokens: int | None = None
    remaining_input_tokens: int | None = None
    model_settings: dict | None = None
    quote: dict | None = None

    def public(self):
        result = asdict(self)
        quote = result.pop("quote") or {}
        for key in ("protocol", "policy_revision", "frame_bytes", "reserve_output_tokens", "max_input_tokens",
                    "maximum_token_bytes", "role"):
            if key in quote:
                result[key] = quote[key]
        return result


LEGACY = Capacity()
# Protect parser allocation even when an operator permits a larger logical action.
# Set a deployment-specific frame limit on Jupyter/Tornado and its reverse proxy as well.
ADMIN_HTTP_LIMIT = 16 * 1024 * 1024


def probe(session, account, http_limit):
    role = (account or {}).get("role")
    if role not in ("Admin", "Ordinary") or not hasattr(session, "capacity"):
        return LEGACY
    try:
        if hasattr(session, "configuration"):
            config = session.configuration()
            quote, settings = config["capacity"], config["model_settings"]
        else:
            quote, settings = session.capacity(), None
    except ClientError as error:
        if error.code in ("unsupported_operation", "unsupported_schema"):
            return LEGACY
        raise
    if not isinstance(quote, dict) or quote.get("role") != role:
        raise InterfaceError("Notebook and endpoint capacity policy identities differ. Check the operator binding.")
    keys = ("message_bytes", "fragment_bytes", "fragment_count", "logical_request_bytes",
            "attachment_bytes", "logical_result_bytes", "returned_source_bytes")
    if any(type(quote.get(key)) is not int or quote[key] <= 0 for key in keys):
        raise InterfaceError("The endpoint returned invalid capacity limits. Reconnect with a compatible Client.")
    return Capacity(**{key: quote[key] for key in keys}, expanded=True, quote=quote, model_settings=settings,
                    answer_bytes=quote["logical_result_bytes"], note_bytes=quote["returned_source_bytes"],
                    http_body_bytes=http_limit, model_context_tokens=quote.get("model_window_tokens"),
                    remaining_input_tokens=quote.get("available_input_tokens"))


def managed_admin_capacity():
    """Use wb-python's Admin policy on the commissioned, dedicated Notebook route."""
    from wb_python.capacity import LIMITS, policy_settings
    policy = policy_settings({"role": "Admin"})
    return Capacity(**{key: policy[key] for key in LIMITS}, expanded=True, quote=policy,
                    answer_bytes=policy["logical_result_bytes"], note_bytes=policy["returned_source_bytes"],
                    http_body_bytes=ADMIN_HTTP_LIMIT)

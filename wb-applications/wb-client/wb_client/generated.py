"""Strict inert generated-code content; no Python/Markdown/import evaluator."""
import hashlib
import json

from .contract import fields, finite_number, token
from .errors import ClientError, require

GENERATED_SCHEMA = "wb.generated-result.v1"
MAX_GENERATED_BYTES = 262_144
MAX_SOURCE_BYTES = 131_072


def _text(value, limit, *, empty=False):
    require(type(value) is str, "invalid_generated_result", "Generated content must be explicit UTF8 text.")
    try:
        valid = len(value.encode("utf-8")) <= limit and "\x00" not in value and (empty or bool(value.strip()))
    except UnicodeError:
        valid = False
    require(valid, "invalid_generated_result", "Generated text exceeds its bound or is invalid UTF8.")
    return value


def _texts(value, maximum, limit):
    require(type(value) is list and len(value) <= maximum,
            "invalid_generated_result", "Generated text arrays must be finite bounded lists.")
    return [_text(item, limit) for item in value]


def _pairs(items):
    result = {}
    for key, value in items:
        require(key not in result, "invalid_generated_result", "Duplicate generated-result fields are not supported.")
        result[key] = value
    return result


def parse_generated_result(text):
    """Parse one whole JSON message as inert code and agent-reported claims.

    This pure function does not authenticate a message or run validation. Use
    Request.generated() to bind it to the selected validated native result.
    """
    _text(text, MAX_GENERATED_BYTES)
    try:
        value = json.loads(text, object_pairs_hook=_pairs, parse_float=finite_number,
                           parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
    except (ValueError, TypeError, RecursionError) as error:
        if isinstance(error, ClientError):
            raise
        raise ClientError("invalid_generated_result", "One complete finite JSON generated-result message is required.") from None
    fields(value, ("schema", "explanation", "code", "dependencies", "validation"))
    require(value["schema"] == GENERATED_SCHEMA, "unsupported_schema", "Unsupported generated-result schema.")
    explanation = _text(value["explanation"], 16_384, empty=True)
    require(type(value["code"]) is list and 1 <= len(value["code"]) <= 8,
            "invalid_generated_result", "Generated result requires one to eight code entries.")
    code, identities = [], set()
    for entry in value["code"]:
        fields(entry, ("id", "language", "source"))
        identity = token(entry["id"])
        require(identity not in identities and entry["language"] == "python",
                "invalid_generated_result", "Code IDs must be unique and language must be python.")
        identities.add(identity)
        source = _text(entry["source"], MAX_SOURCE_BYTES)
        code.append({"id": identity, "language": "python", "source": source,
                     "source_sha256": hashlib.sha256(source.encode("utf-8")).hexdigest()})
    dependencies = _texts(value["dependencies"], 32, 512)
    validation = value["validation"]
    fields(validation, ("status", "evidence"))
    require(type(validation["status"]) is str and validation["status"] in {"not_run", "reported_pass", "reported_fail"},
            "invalid_generated_result", "Validation must explicitly classify the agent's report.")
    evidence = _texts(validation["evidence"], 32, 4096)
    return {"schema": GENERATED_SCHEMA, "explanation": explanation, "code": code,
            "dependencies": dependencies, "validation": {"status": validation["status"], "evidence": evidence},
            "validation_provenance": {"classification": "agent_reported", "independently_verified": False},
            "code_execution": "inert_text_only"}

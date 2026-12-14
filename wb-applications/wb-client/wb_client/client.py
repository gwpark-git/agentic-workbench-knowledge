"""Profile/Session/Request access through the closed endpoint; no Host runtime."""
from __future__ import annotations

import base64
from dataclasses import dataclass
import hashlib
import math
import time
import uuid

from . import contract as wire
from . import capacity as extended
from .errors import ClientError, require
from .generated import parse_generated_result
from .transport import TransportError


class RemoteError(ClientError):
    """A valid correlated endpoint error, distinct from lost transport/protocol."""


_IDENTITY_ALIASES = {"queue_id": "queued_submission_id", "client_message_id": "client_user_message_id"}
_IDENTITY_KEYS = frozenset({"profile", "thread_id", "session_id", "queued_submission_id",
                            "client_user_message_id", "turn_id", "correlation_item_id", "request_sha256"})


def _identity_view(value):
    result = {}
    for key, selected in (value or {}).items():
        key = _IDENTITY_ALIASES.get(key, key)
        if key not in _IDENTITY_KEYS:
            continue
        require(key not in result or result[key] == selected, "native_identity_mismatch",
                "Endpoint supplied conflicting aliases for one native identity.")
        result[key] = selected
    return result


def _same_known_identity(expected, observed):
    known, selected = _identity_view(expected), _identity_view(observed)
    require(all(value is None or key not in selected or selected[key] == value for key, value in known.items()),
            "native_identity_mismatch", "Endpoint changed an already-known native request identity.")


def _original_reference(value):
    result = dict(value or {})
    # Preserve both public error aliases and acknowledged native names, with
    # identical values. No conflicting response value replaces expected data.
    for alias, key in _IDENTITY_ALIASES.items():
        if key in result:
            result[alias] = result[key]
    return result


def _server_text(value, maximum=wire.MAX_RESPONSE):
    require(type(value) is str, "protocol_error", "Endpoint text must be a string.")
    try:
        valid = len(value.encode("utf-8")) <= maximum
    except UnicodeError:
        valid = False
    require(valid, "protocol_error", "Endpoint text exceeds its UTF8 byte bound.")
    return value


def _session(value, expected_profile=None, expected_thread=None, *, expected_session=None, expected_resume=None):
    wire.fields(value, ("profile", "thread_id", "session_id", "native_resume_requested"))
    wire.profile(value["profile"])
    wire.native_id(value["thread_id"])
    wire.native_id(value["session_id"])
    require(type(value["native_resume_requested"]) is bool
            and (expected_resume is None or value["native_resume_requested"] == expected_resume),
            "protocol_error", "Endpoint resume semantics differ from the selected operation.")
    _same_known_identity({"profile": expected_profile, "thread_id": expected_thread,
                          "session_id": expected_session}, value)
    return dict(value)


def _descriptor(value, native=None):
    wire.fields(value, ("id", "thread_id", "turn_id", "native_item_id", "media_type", "bytes", "sha256"))
    wire.token(value["id"])
    wire.native_id(value["thread_id"])
    wire.native_id(value["turn_id"])
    wire.token(value["native_item_id"])
    wire.handle(value["sha256"])
    require(value["media_type"] in ("text/plain", "text/x-python", "application/json", "image/png", "application/pdf")
            and type(value["bytes"]) is int and 0 <= value["bytes"] <= wire.MAX_ARTIFACT,
            "protocol_error", "Unsupported artifact descriptor.")
    if native is not None:
        require(native.get("turn_id") is not None and value["thread_id"] == native["thread_id"]
                and value["turn_id"] == native["turn_id"],
                "protocol_error", "Artifact provenance differs from the selected native request.")
    return dict(value)


def _flat_reference(value):
    wire.fields(value, (), ("thread_id", "client_message_id", "request_sha256", "queue_id", "turn_id"))
    for key, selected in value.items():
        if key == "request_sha256":
            wire.handle(selected)
        elif key == "queue_id":
            wire.token(selected)
        else:
            wire.native_id(selected)
    return dict(value)


def _remote_error(value, operation):
    wire.fields(value, ("code", "message", "acceptance_unknown"),
                ("known_native_reference", "native_acknowledged", "request_handle"))
    wire.token(value["code"])
    _server_text(value["message"], 4096)
    require(type(value["acceptance_unknown"]) is bool and type(value.get("native_acknowledged", False)) is bool,
            "protocol_error", "Endpoint error flags must be booleans.")
    known = _flat_reference(value["known_native_reference"]) if "known_native_reference" in value else None
    handle = wire.handle(value["request_handle"]) if "request_handle" in value else None
    unknown = value["acceptance_unknown"]
    acknowledged = value.get("native_acknowledged", False)
    if acknowledged:
        require(known is not None and {"thread_id", "queue_id", "client_message_id", "request_sha256"} <= known.keys()
                and operation.startswith("request.") and (not unknown or operation == "request.start"),
                "protocol_error", "Endpoint error has inconsistent native queue evidence.")
    require(not unknown or operation in wire.MUTATIONS | {"request.commit"} or (operation == "request.lookup" and value["code"] == "commit_unresolved"), "protocol_error",
            "A read operation cannot have unknown mutation acceptance.")
    return RemoteError(value["code"], value["message"], acceptance_unknown=unknown,
                       known_reference=known, native_acknowledged=acknowledged, request_handle=handle)


@dataclass(frozen=True)
class Artifact:
    """Verified inert bytes. Saving/executing them is a separate caller action."""
    descriptor: dict
    data: bytes


class Client:
    def __init__(self, transport):
        require(callable(getattr(transport, "exchange", None)), "invalid_transport", "Supply an explicit restricted transport.")
        self._transport = transport

    @staticmethod
    def _preserve(error, known):
        if known:
            expected = known.get("native") or {}
            try:
                require(error.request_handle is None or known.get("request_handle") is None
                        or error.request_handle == known["request_handle"], "native_identity_mismatch", "Endpoint error refers to a different request handle.")
                _same_known_identity(expected, error.known_reference)
            except ClientError:
                raise ClientError("native_identity_mismatch", "Endpoint error conflicts with the original request reference; reconcile without replay.",
                                  known_reference=_original_reference(expected), request_handle=known.get("request_handle")) from None
            if error.request_handle is None:
                error.request_handle = known.get("request_handle")
            # A remote error may report only a flat Thread/queue subset. Keep
            # the original Profile/tree identity too, after conflict checks.
            if expected:
                merged = _original_reference(expected)
                merged.update(error.known_reference or {})
                error.known_reference = _original_reference(merged)
        return error

    def _expanded(self, operation, arguments, validate, *, known=None):
        return self._invoke(operation, arguments, validate, known=known, expanded=True)

    def _invoke(self, operation, arguments, validate, *, known=None, expanded=False):
        identity = str(uuid.uuid4())
        schema = extended.PROTOCOL if expanded else wire.SCHEMA
        operations = extended.OPERATIONS if expanded else wire.OPERATIONS
        payload = wire.request(identity, operation, arguments, schema=schema, operations=operations)  # Validation before I/O.
        mutation = operation in wire.MUTATIONS | {"request.commit"}
        try:
            raw = self._transport.exchange(payload)
            # The transport contract returns bytes. During an in-flight component
            # handoff, no other return type is treated as a successful response.
            require(type(raw) is bytes, "protocol_error", "Restricted transport must return response bytes.")
            value = wire.response(raw, identity, schema=schema)
            if "error" in value:
                raise self._preserve(_remote_error(value["error"], operation), known)
            return validate(value["result"])
        except RemoteError:
            raise
        except TransportError as error:
            # A complete validated response can supply evidence despite a
            # failed transport. Read responses never acknowledge a mutation.
            recovered = None
            observed_native = None
            observed_handle = None
            identity_conflict = False
            partial = getattr(error, "partial_stdout", b"")
            if partial and not getattr(error, "truncated", False):
                try:
                    parsed = wire.response(partial, identity, schema=schema)
                    if "error" in parsed:
                        remote = _remote_error(parsed["error"], operation)
                        raise self._preserve(remote, known)
                    recovered = validate(parsed["result"])
                except RemoteError:
                    raise
                except ClientError as validation_error:
                    identity_conflict = validation_error.code == "native_identity_mismatch"
                    if validation_error.code == "request_ack_mismatch":
                        # The submit validator checked the handle and native
                        # scope before rejecting the digest. Keep those hints.
                        observed_native = validation_error.known_reference
                        observed_handle = validation_error.request_handle
                except (ValueError, TypeError, KeyError, RecursionError):
                    pass
            if recovered is not None:
                if operation == "request.events":
                    observed_handle = recovered["request_handle"]
                    observed_native = recovered["events"][0]["native"]
                elif operation in ("request.submit", "request.commit", "request.start", "request.status", "request.result"):
                    observed_handle = recovered["request_handle"]
                    observed_native = recovered["native"]
                    if operation in ("request.submit","request.commit"):
                        observed_native = {**observed_native, "request_sha256": recovered["request_sha256"]}
                elif operation in ("session.attach", "session.resume"):
                    observed_native = {key: recovered[key] for key in ("profile", "thread_id", "session_id")}
            wrapped = ClientError("protocol_error" if identity_conflict else getattr(error, "code", "transport_failure"),
                                  "Restricted transport failed; preserve known references and do not replay automatically.",
                                  acceptance_unknown=mutation and recovered is None,
                                  native_acknowledged=mutation and recovered is not None,
                                  known_reference=observed_native, request_handle=observed_handle)
            raise self._preserve(wrapped, known) from None
        except ClientError as error:
            code = error.code if error.code in {"unsupported_schema", "artifact_integrity_error"} else "protocol_error"
            wrapped = ClientError(code, "Endpoint response does not satisfy the selected wire contract; no automatic replay is performed.",
                                  acceptance_unknown=mutation, known_reference=error.known_reference,
                                  native_acknowledged=error.native_acknowledged, request_handle=error.request_handle)
            raise self._preserve(wrapped, known) from None
        except (OSError, ValueError, TypeError, KeyError, RecursionError):
            wrapped = ClientError("transport_failure", "Restricted call failed; no raw diagnostic or automatic replay is returned.",
                                  acceptance_unknown=mutation)
            raise self._preserve(wrapped, known) from None

    def connect(self):
        """Verify one permitted profile.list exchange; no persistent connection."""
        self.profiles()
        return self

    def capabilities(self):
        """Static API support, never deployment policy grants or native state."""
        return {"schema": "wb.client.capabilities.v1", "kind": "static_api_support",
                "operations": sorted(wire.OPERATIONS), "policy_admission": "not_evaluated",
                "features": {"snapshot_status": True, "events": True,
                             "structured_generated_code": True, "inert_code": True,
                             "artifact_retrieval": True, "session_create": False,
                             "approval_reply": False, "input_reply": False,
                             "cancel": False, "event_replay": False, "template_catalog": False}}

    def profiles(self):
        def validate(value):
            wire.fields(value, ("profiles",))
            require(type(value["profiles"]) is list and len(value["profiles"]) <= 32, "protocol_error", "Invalid Profile list.")
            names = []
            for item in value["profiles"]:
                wire.fields(item, ("profile",))
                names.append(wire.profile(item["profile"]))
            require(len(set(names)) == len(names), "protocol_error", "Duplicate Profile identities.")
            return names
        return tuple(Profile(self, name) for name in self._invoke("profile.list", {}, validate))

    def profile(self, name):
        return Profile(self, wire.profile(name))

    def inspect_profile(self, name, *, thread_id=None):
        args = {"profile": wire.profile(name)}
        if thread_id is not None:
            args["thread_id"] = wire.native_id(thread_id)
        def validate(value):
            wire.fields(value, ("profile", "registered"), ("thread_id", "recovery_state", "record_state", "handoff_sha256"))
            require(value["profile"] == name and value["registered"] is True, "protocol_error", "Selected Profile inspection differs.")
            if thread_id is None:
                wire.fields(value, ("profile", "registered"))
            else:
                wire.fields(value, ("profile", "registered", "thread_id", "recovery_state", "record_state", "handoff_sha256"))
                record, digest = value["record_state"], value["handoff_sha256"]
                require(value["thread_id"] == thread_id and value["recovery_state"] == "READY"
                        and ((record is None and digest is None) or (record in ("SAVED", "PARKED") and digest is not None)),
                        "protocol_error", "Selected Profile recovery differs.")
                if digest is not None:
                    wire.handle(digest)
            return dict(value)
        return self._invoke("profile.inspect", args, validate)

    def sessions(self):
        def validate(value):
            wire.fields(value, ("sessions",))
            require(type(value["sessions"]) is list and len(value["sessions"]) <= 32, "protocol_error", "Invalid Session list.")
            rows = [_session(item, expected_resume=False) for item in value["sessions"]]
            require(len({row["thread_id"] for row in rows}) == len(rows), "protocol_error", "Duplicate native Thread identities.")
            return rows
        return tuple(Session(self, row["profile"], row["thread_id"], row["session_id"])
                     for row in self._invoke("session.list", {}, validate))

    def attach(self, profile, thread_id, *, resume=False):
        return self._attach(profile, thread_id, resume=resume)

    def _attach(self, profile, thread_id, *, resume=False, expected_session=None):
        wire.profile(profile)
        wire.native_id(thread_id)
        require(type(resume) is bool, "invalid_contract", "Resume is an explicit boolean choice.")
        expected = {"profile": profile, "thread_id": thread_id}
        if expected_session is not None:
            expected["session_id"] = wire.native_id(expected_session)
        value = self._invoke("session.resume" if resume else "session.attach",
                             {"profile": profile, "thread_id": thread_id},
                             lambda item: _session(item, profile, thread_id,
                                                   expected_session=expected_session, expected_resume=resume),
                             known={"native": expected})
        return Session(self, profile, thread_id, value["session_id"])

    def request(self, request_handle):
        """Reference a published handle; server verifies ownership on every call."""
        return Request(self, wire.handle(request_handle))

    def create_session(self, *_args, **_kwargs):
        raise ClientError("unsupported_operation", "Remote Session creation is unavailable; use the existing operator source-free bootstrap and admit its exact child scope.")

    def close(self):
        close = getattr(self._transport, "close", None)
        if close is not None:
            close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


class Profile:
    def __init__(self, client, name):
        self._client, self.name = client, wire.profile(name)

    def inspect(self, *, thread_id=None):
        return self._client.inspect_profile(self.name, thread_id=thread_id)

    def attach(self, thread_id, *, resume=False):
        return self._client.attach(self.name, thread_id, resume=resume)


class Session:
    def __init__(self, client, profile, thread_id, session_id):
        self._client = client
        self.profile = wire.profile(profile)
        self.thread_id, self.session_id = wire.native_id(thread_id), wire.native_id(session_id)

    def resume(self):
        return self._client._attach(self.profile, self.thread_id, resume=True,
                                    expected_session=self.session_id)

    def submit(self, message, *, context=(), resume=False):
        selected = wire.selected_request(message, context)
        expected_hash = wire.request_sha256(selected)
        require(type(resume) is bool, "invalid_contract", "Resume is an explicit boolean choice.")
        args = {"profile": self.profile, "thread_id": self.thread_id, "request": selected, "resume": resume}
        value = self._client._invoke("request.submit", args, lambda value: self._check_ack(value, expected_hash), known={"native": {
            "profile": self.profile, "thread_id": self.thread_id, "session_id": self.session_id,
            "request_sha256": expected_hash,
        }})
        return self._accepted(value, expected_hash)

    def capacity(self):
        return self._client._expanded("session.capacity", extended.scope(self), lambda reply: extended.validate_quote(reply,self))

    def configuration(self):
        """Read selected model settings with their effective capacity in one snapshot."""
        try:
            return self._client._expanded("session.capacity", {**extended.scope(self), "model_settings": True},
                                          lambda reply: extended.validate_configuration(reply, self))
        except RemoteError as error:
            # Earlier paired v2 endpoints reject the optional projection argument.
            if error.code != "invalid_contract":
                raise
            return {"capacity": self.capacity(), "model_settings": None}

    def submit_expanded(self, message, *, context=(), action_id, resume=False, capacity=None):
        """Submit one selected native action, staging bounded frames when needed."""
        return extended.submit(self, message, context, action_id, resume, capacity)

    def discard_staged(self, action_id, *, capacity=None):
        """Discard the uncommitted bytes of this authorized action."""
        caps = extended.validate_quote(capacity, self) if capacity is not None else self.capacity()
        args = {**extended.scope(self), "action_id": wire.native_id(action_id), "policy_revision": caps["policy_revision"]}
        return self._client._expanded("request.discard", args,
            lambda value: extended.exact(value, {"action_id": action_id, "state": "discarded"}))

    def recover_expanded(self, action_id, request_sha256, *, capacity=None):
        """Look up a prior commit without submitting, resuming or starting anything."""
        caps = extended.validate_quote(capacity, self) if capacity is not None else self.capacity()
        args = {**extended.scope(self), "action_id": wire.native_id(action_id), "policy_revision": caps["policy_revision"]}
        wire.handle(request_sha256)
        reply = self._client._expanded("request.lookup", args, lambda val: self._check_ack(val, request_sha256))
        return self._accepted(reply, request_sha256)

    def _check_ack(self, value, expected_hash):
        wire.fields(value, ("request_handle", "acceptance", "native", "request_sha256"))
        wire.handle(value["request_handle"])
        wire.handle(value["request_sha256"])
        native = wire.native_reference(value["native"], expected_profile=self.profile, expected_thread=self.thread_id)
        require(value["acceptance"] == "native_acknowledged" and native["session_id"] == self.session_id,
                "protocol_error", "Native acknowledgement/Session identity differs.")
        if value["request_sha256"] != expected_hash:
            raise ClientError("request_ack_mismatch", "Observed acknowledgement hash differs from the explicitly selected request; reconcile without replay.",
                              known_reference=native, request_handle=value["request_handle"])
        return {**value, "native": native}

    def _accepted(self, value, expected_hash):
        request = Request(self._client, value["request_handle"], value["native"])
        request._request_sha256 = expected_hash
        return request


class Request:
    def __init__(self, client, request_handle, native=None):
        self._client, self.handle = client, wire.handle(request_handle)
        self._native = dict(native) if native is not None else None
        self._request_sha256 = self._native.pop("request_sha256", None) if self._native is not None else None
        self._message_fingerprints = None
        self._artifact_descriptors = None
        self._artifact_handle = None

    @property
    def native(self):
        """Validated acknowledgement/derived identities; status always queries."""
        return dict(self._native) if self._native is not None else None

    def _known(self):
        native = self.native
        if self._request_sha256 is not None:
            native = {**(native or {}), "request_sha256": self._request_sha256}
        return {"request_handle": self.handle, "native": native}

    def _checked_native(self, value):
        native = wire.native_reference(value)
        try:
            _same_known_identity(self._native, native)
        except ClientError:
            raise ClientError("native_identity_mismatch", "Endpoint response conflicts with the original request reference; reconcile without replay.",
                              known_reference=_original_reference(self._native), request_handle=self.handle) from None
        return native

    def _remember(self, native):
        # Metadata learned from a validated, correlated response is a continuity
        # constraint, not a cached state/liveness authority. Status still queries.
        if self._native is None:
            self._native = dict(native)
        else:
            self._native = {key: self._native.get(key) if self._native.get(key) is not None else value
                            for key, value in native.items()}

    def _snapshot(self, value, *, extras=()):
        wire.fields(value, ("request_handle", "native", "state", "source", "thread_status",
                            "active_flags", "progress", "event_replay_supported", *extras))
        require(value["request_handle"] == self.handle, "protocol_error", "Endpoint returned a different application handle.")
        native = self._checked_native(value["native"])
        require(value["state"] in ("queued", "unresolved", "inProgress", "completed", "failed", "interrupted")
                and value["source"] == "native_snapshot" and value["thread_status"] in ("active", "idle", "notLoaded", "systemError")
                and value["progress"] is None and value["event_replay_supported"] is False,
                "protocol_error", "Unsupported native status/progress contract.")
        flags = value["active_flags"]
        require(type(flags) is list and len(flags) <= 2
                and all(f in ("waitingOnApproval", "waitingOnUserInput") for f in flags)
                and len(set(flags)) == len(flags),
                "protocol_error", "Unsupported native intervention flags.")
        require((value["state"] in {"queued", "unresolved"}) == (native["turn_id"] is None),
                "protocol_error", "Request state does not match the presence of an exact native Turn.")
        return {**value, "native": native}

    def status(self):
        def validate(value):
            result = self._snapshot(value)
            self._remember(result["native"])
            return result
        return self._client._invoke("request.status", {"request_handle": self.handle}, validate, known=self._known())

    def start(self):
        def validate(value):
            wire.fields(value, ("request_handle", "native"))
            require(value["request_handle"] == self.handle, "protocol_error", "Endpoint returned a different request handle.")
            native = self._checked_native(value["native"])
            require(native["turn_id"] is not None, "protocol_error", "Queue-start acknowledgement needs an exact native Turn.")
            self._remember(native)
            return {**value, "native": native}
        value = self._client._invoke("request.start", {"request_handle": self.handle}, validate, known=self._known())
        started = Request(self._client, self.handle, value["native"])
        started._request_sha256 = self._request_sha256
        return started

    def events(self):
        def validate(value):
            wire.fields(value, ("request_handle", "events", "event_replay_supported"))
            require(value["request_handle"] == self.handle and value["event_replay_supported"] is False
                    and type(value["events"]) is list and 1 <= len(value["events"]) <= 513,
                    "protocol_error", "Invalid scoped event envelope.")
            first = value["events"][0]
            require(type(first) is dict and first.get("kind") == "snapshot", "protocol_error", "Events must start with an authoritative snapshot.")
            snapshot = self._snapshot({k: v for k, v in first.items() if k != "kind"})
            for event in value["events"][1:]:
                wire.fields(event, ("kind", "method", "thread_id", "turn_id"))
                require(event["kind"] == "native_notification" and event["method"] in ("thread/status/changed", "thread/queue/changed", "turn/started", "turn/completed")
                        and event["thread_id"] == snapshot["native"]["thread_id"]
                        and event["turn_id"] in (None, snapshot["native"]["turn_id"]),
                        "protocol_error", "Foreign or unsupported event metadata.")
            self._remember(snapshot["native"])
            return value
        return self._client._invoke("request.events", {"request_handle": self.handle}, validate, known=self._known())

    @property
    def request_sha256(self):
        return self._request_sha256

    def activity(self, *, after=None, limit=16):
        from .activity import validate_page
        return self._client._expanded("request.activity", {"request_handle":self.handle, "after":after, "limit":limit},
                                      lambda page: validate_page(page,self.handle,limit=limit), known=self._known())

    def result_expanded(self):
        return extended.result(self)

    def _validate_result(self, value, *, max_text=wire.MAX_RESPONSE):
        result = self._snapshot(value, extras=("messages", "code_execution", "artifacts", "error"))
        require(result["state"] in {"completed", "failed", "interrupted"} and result.get("code_execution") == "inert_text_only"
                and type(result.get("messages")) is list and len(result["messages"]) <= 2000
                and type(result.get("artifacts")) is list and len(result["artifacts"]) <= 64,
                "protocol_error", "Invalid terminal/inert result contract.")
        fingerprints = {}
        for message in result["messages"]:
            wire.fields(message, ("item_id", "text", "phase"))
            wire.token(message["item_id"])
            _server_text(message["text"], max_text)
            if message["phase"] is not None:
                _server_text(message["phase"], 64)
            item = message["item_id"]
            require(item not in fingerprints, "protocol_error", "Duplicate result message identity.")
            fingerprints[item] = (hashlib.sha256(message["text"].encode("utf-8")).hexdigest(), message["phase"])
        require(self._message_fingerprints is None or self._message_fingerprints == fingerprints,
                "protocol_error", "Terminal result messages changed since the prior observation.")
        descriptors = {}
        for descriptor in result["artifacts"]:
            checked = _descriptor(descriptor, result["native"])
            require(checked["id"] not in descriptors, "protocol_error", "Duplicate artifact IDs in terminal result.")
            descriptors[checked["id"]] = checked
        require(self._artifact_descriptors is None or
                (self._artifact_handle == self.handle and self._artifact_descriptors == descriptors),
                "protocol_error", "Terminal artifact descriptors changed from the previously observed result.")
        if result["state"] == "completed":
            require(result.get("error") is None, "protocol_error", "Completed result cannot carry a conflicting error.")
        else:
            wire.fields(result.get("error"), ("code",))
            require(result["error"]["code"] == "native_" + result["state"], "protocol_error", "Native terminal error differs from its status.")
        self._remember(result["native"])
        self._message_fingerprints = fingerprints
        # Separate copies: caller edits to returned dictionaries cannot alter
        # the pin. This is a continuity check, not a new provenance authority.
        self._artifact_descriptors = descriptors
        self._artifact_handle = self.handle
        return result

    def result(self):
        return self._client._invoke("request.result", {"request_handle": self.handle}, self._validate_result, known=self._known())

    def artifact(self, artifact_id):
        wire.token(artifact_id)
        if self._artifact_descriptors is None:
            self.result()  # Handle-only reconnect first resolves the exact Turn.
        require(self._native is not None and self._native.get("turn_id") is not None
                and self._artifact_handle == self.handle and artifact_id in self._artifact_descriptors,
                "artifact_unavailable", "Select an artifact registered in this request's resolved terminal result.")
        expected = dict(self._artifact_descriptors[artifact_id])
        def validate(value):
            wire.fields(value, ("request_handle", "artifact", "encoding", "data"))
            require(value["request_handle"] == self.handle and value["encoding"] == "base64",
                    "protocol_error", "Artifact handle/encoding differs.")
            descriptor = _descriptor(value["artifact"], self._native)
            require(descriptor == expected, "protocol_error", "Downloaded descriptor differs from the previously observed terminal result.")
            require(descriptor["id"] == artifact_id and type(value["data"]) is str
                    and len(value["data"]) <= ((wire.MAX_ARTIFACT + 2) // 3) * 4,
                    "protocol_error", "Artifact ID or encoded size differs.")
            try:
                raw = base64.b64decode(value["data"], validate=True)
            except (ValueError, TypeError):
                raise ClientError("artifact_integrity_error", "Artifact base64 data is invalid.") from None
            require(len(raw) == descriptor["bytes"] and hashlib.sha256(raw).hexdigest() == descriptor["sha256"],
                    "artifact_integrity_error", "Artifact bytes differ from the registered descriptor.")
            return Artifact(descriptor, raw)
        return self._client._invoke("request.artifact", {"request_handle": self.handle, "artifact_id": artifact_id}, validate, known=self._known())

    def generated(self, item_id=None):
        """Retrieve a strict code proposal with observed message/native provenance.

        Omitted item_id selects exactly one final_answer message. Explicit item
        selection never chooses a latest/fence match or executes returned code.
        """
        if item_id is not None:
            wire.token(item_id)
        result = self.result()
        try:
            require(result["state"] == "completed", "generated_result_unavailable", "Generated code requires a completed native result.")
            selected = [item for item in result["messages"]
                        if item["item_id"] == item_id] if item_id is not None else [
                            item for item in result["messages"] if item["phase"] == "final_answer"]
            require(len(selected) == 1, "generated_item_ambiguous", "Select exactly one observed item or require one final_answer message.")
            message = selected[0]
            content = parse_generated_result(message["text"])
        except ClientError as error:
            raise ClientError(error.code, error.message, known_reference=result["native"], request_handle=self.handle) from None
        return {"content": content,
                "provenance": {"request_handle": self.handle, "native": dict(result["native"]),
                               "native_item_id": message["item_id"],
                               "message_sha256": hashlib.sha256(message["text"].encode("utf-8")).hexdigest(),
                               "selection": "explicit_item_id" if item_id is not None else "unique_final_answer",
                               "source": "validated_native_result"},
                "artifacts": result["artifacts"]}

    def wait(self, *, timeout=30.0, interval=0.5):
        """Read-only polling budget, not a hard deadline for synchronous I/O.

        Each status/result exchange has its transport's separate timeout. A
        terminal observation returns result even if those calls exceed timeout.
        Use submit plus later status/result calls for interactive notebooks.
        """
        require(type(timeout) in (int, float) and math.isfinite(timeout) and 0 <= timeout <= 1800
                and type(interval) in (int, float) and math.isfinite(interval) and 0.01 <= interval <= 10,
                "invalid_configuration", "Wait timeout/interval must be finite bounded values.")
        deadline = time.monotonic() + timeout
        while True:
            if self.status()["state"] in {"completed", "failed", "interrupted"}:
                return self.result()
            if time.monotonic() >= deadline:
                raise ClientError("wait_timeout", "Client wait ended; the accepted native request was not cancelled or replayed.", request_handle=self.handle)
            time.sleep(min(interval, max(0, deadline - time.monotonic())))

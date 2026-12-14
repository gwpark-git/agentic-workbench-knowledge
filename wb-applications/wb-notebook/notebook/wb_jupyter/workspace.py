"""Adapter for an independently authorized, scratch-only task owner."""
import re

from .editing import InterfaceError, bounded, encode, fields, uuid_text, digest


def workspace_task(owner, attach, principal, data, notebook, capacity):
    target_fields = ("profile", "activation", "thread", "session")
    fields(data, [*target_fields, "step"], ["question", "plan_sha256", "operation"])
    step = data["step"]
    if not callable(owner) or not notebook or step not in ("preview", "start", "status"):
        raise InterfaceError("This host has no authorized working-copy route for that action.")
    target = {k: data[k] for k in target_fields}
    if type(target["activation"]) is not int:
        raise InterfaceError("Check the active Session Profile.")
    for key in ("thread", "session"):
        uuid_text(target[key])
    fields(notebook, ["path", "revision"])
    expected = {"preview": ["question"], "start": ["question", "plan_sha256", "operation"],
                "status": ["operation"]}[step]
    fields(data, [*target_fields, "step", *expected])
    if step != "preview":
        uuid_text(data["operation"])
    if step != "status":
        bounded(data["question"], capacity.message_bytes)
    actual = attach("attach", target)
    if (any(actual.get(k) != target[k] for k in ("activation", "thread", "session")) or
            actual.get("profile", target["profile"]) != target["profile"] or
            actual.get("role") != "Sub" or actual.get("state") != "ACTIVE"):
        raise InterfaceError("Reconnect the original Notebook Sub.")
    context = dict(principal=principal, target=target, notebook=notebook)
    if step != "status":
        # The owner must also revalidate atomically when it accepts the job.
        plan = owner("preview", **context, question=data["question"])
        keys = ("owner", "workspace", "inputs", "base_sha256", "tools", "scope", "verification", "missing")
        fields(plan, keys)
        for k in keys:
            bounded(plan[k], capacity.fragment_bytes, blank=k == "missing")
        if not re.fullmatch(r"[a-f0-9]{64}", plan["base_sha256"]):
            raise InterfaceError("The task owner did not identify a valid input digest.")
        if plan["scope"] != "scratch-only":
            raise InterfaceError("Only a separate working copy can be requested here.")
        pin = digest(encode([principal, target, notebook, data["question"], [plan[k] for k in keys]]))
        if step == "preview":
            return {"plan": plan, "plan_sha256": pin}
        if pin != data["plan_sha256"] or plan["missing"].strip():
            raise InterfaceError("Notebook preflight refused: resolve missing evidence or review the changed plan.")
        result = owner("start", **context, operation=data["operation"], question=data["question"], plan=plan)
    else:
        result = owner("status", **context, operation=data["operation"])
    fields(result, ["operation", "state"], ["diff", "verification", "message", "artifact", "base_sha256"])
    if (result["operation"] != data["operation"] or result["state"] not in
            ("accepted", "running", "blocked", "cancelled", "failed", "completed")):
        raise InterfaceError("Check the original task at the owner. Its receipt was not confirmed.")
    for value in result.values():
        bounded(value, capacity.answer_bytes, blank=True)
    if result["state"] == "completed":
        base = result.get("base_sha256", "")
        if (not re.fullmatch(r"[a-f0-9]{64}", base) or (step == "start" and base != plan["base_sha256"])
                or not result.get("diff", "").strip() or not result.get("verification", "").strip()):
            raise InterfaceError("Check the original task. Completion needs a matching base, diff and verification.")
    bounded(encode(result), capacity.answer_bytes)
    return result

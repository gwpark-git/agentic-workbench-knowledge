"""Explicit, reviewed Host-only stages. Never an installer or approval checker.

No ambient file/kernel/environment context, retries, start, saving returned code
or execution. Sandbox routing is an explicit separate candidate, not ambient
SSH configuration or a claim of completed Host deployment.
"""
import argparse
import hashlib
import json
import time

from wb_client import Client, ClientError, SSHTransport, SandboxSSHTransport, __version__


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=("read", "submit", "result"))
    for name in ("host", "user"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--transport", choices=("direct", "sandbox"), default="direct")
    p.add_argument("--known-hosts")
    p.add_argument("--identity-file")
    p.add_argument("--sbx-home", help="Explicit trusted sbx state home, not model context")
    p.add_argument("--sbx-executable")
    p.add_argument("--hostname")
    p.add_argument("--host-key-alias")
    p.add_argument("--port", type=int, default=22)
    p.add_argument("--timeout", type=float, default=15)
    p.add_argument("--profile")
    p.add_argument("--thread", help="Exact authorized Thread for submit/result")
    p.add_argument("--handle", help="Published request handle for result")
    p.add_argument("--message", help="Explicit synthetic message for submit; no file input")
    p.add_argument("--context", action="append", default=[], help="Explicit text only")
    p.add_argument("--resume", action="store_true", help="Explicit same-ID mutation on submit only")
    p.add_argument("--artifact-id", help="Registered ID for result; never a path")
    return p


def probe(client, args):
    # Refuse mixed-stage effects before the first exchange. These are operation
    # guards, not proof of user review, Host location or approval.
    if args.stage != "submit" and (args.message is not None or args.context or args.resume):
        raise ClientError("invalid_probe", "Mutation arguments are valid only in submit stage.")
    if args.stage != "result" and (args.handle is not None or args.artifact_id is not None):
        raise ClientError("invalid_probe", "Request/artifact retrieval is a separate result stage.")
    if args.stage == "read":
        if args.thread is not None:
            raise ClientError("invalid_probe", "Initial read stage inspects Profile registry only, without Session recovery or native calls.")
        profiles = [p.name for p in client.profiles()]
        inspected = client.profile(args.profile).inspect() if args.profile is not None else None
        return {"stage": "read", "profiles": profiles, "selected_profile": inspected}
    if args.thread is None:
        raise ClientError("invalid_probe", "Select an explicit expected native Thread.")
    if args.stage == "submit":
        if args.profile is None or args.message is None:
            raise ClientError("invalid_probe", "Select Profile, Thread and explicit synthetic message.")
        session = client.attach(args.profile, args.thread)  # No implicit resume.
        started = time.monotonic()
        request = session.submit(args.message, context=args.context, resume=args.resume)
        return {"stage": "submit", "request_handle": request.handle, "native": request.native,
                "ack_elapsed_seconds": time.monotonic() - started,
                "acceptance": "native_acknowledged", "completion_observed": False}
    if args.handle is None:
        raise ClientError("invalid_probe", "Supply the previously published request handle.")
    request = client.request(args.handle)
    status = request.status()
    if status["native"]["thread_id"] != args.thread or (
            args.profile is not None and status["native"]["profile"] != args.profile):
        raise ClientError("native_identity_mismatch", "Handle does not match the explicitly expected selection.")
    events = request.events()
    output = {"stage": "result", "request_handle": args.handle, "native": request.native,
              "state": status["state"], "active_flags": status["active_flags"], "event_count": len(events["events"])}
    if status["state"] in {"completed", "failed", "interrupted"}:
        result = request.result()
        # Report metadata/digests only; do not log returned messages/code by default.
        output.update(message_count=len(result["messages"]), artifact_count=len(result["artifacts"]),
                      message_sha256=[hashlib.sha256(m["text"].encode()).hexdigest() for m in result["messages"]],
                      code_execution=result["code_execution"])
        if args.artifact_id is not None:
            artifact = request.artifact(args.artifact_id)
            output["artifact"] = artifact.descriptor
    return output


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if __version__ != "0.2.3":
            raise ClientError("version_mismatch", "This reviewed probe requires wb-client 0.2.3.")
        if args.transport == "sandbox":
            if args.known_hosts is not None or args.identity_file is not None:
                raise ClientError("invalid_probe", "Sandbox route uses only the fixed sbx trust/proxy helpers.")
            transport = SandboxSSHTransport(args.host, user=args.user, port=args.port,
                                            timeout=args.timeout, sbx_home=args.sbx_home,
                                            sbx_executable=args.sbx_executable, hostname=args.hostname,
                                            host_key_alias=args.host_key_alias)
        else:
            if any(value is not None for value in (args.sbx_home, args.sbx_executable,
                                                   args.hostname, args.host_key_alias)):
                raise ClientError("invalid_probe", "Sandbox options require the explicit Sandbox route.")
            transport = SSHTransport(args.host, user=args.user, port=args.port, timeout=args.timeout,
                                     known_hosts=args.known_hosts, identity_file=args.identity_file)
        with Client(transport) as client:
            output = probe(client, args)
        print(json.dumps({"client_version": __version__, **output}))
        return 0
    except ClientError as error:
        print(json.dumps({"client_version": __version__, "error": error.as_dict()}))
        return 3  # Never resubmit/resume/start automatically after an error.


if __name__ == "__main__":
    raise SystemExit(main())

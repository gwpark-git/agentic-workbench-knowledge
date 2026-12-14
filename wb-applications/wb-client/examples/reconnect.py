"""Explicit actual route required; this is never run by source tests/install."""
import argparse
import json
import sys
from wb_client import Client, SSHTransport, SandboxSSHTransport


def main(argv=None):
    parser = argparse.ArgumentParser()
    routes = parser.add_subparsers(dest="route")
    direct = routes.add_parser("direct")
    sandbox = routes.add_parser("sandbox")
    for route in (direct, sandbox):
        route.add_argument("--host", required=True)
        route.add_argument("--user", required=True)
        route.add_argument("--port", type=int, default=22)
        route.add_argument("--handle", help="Existing published application handle")
    direct.add_argument("--known-hosts", required=True)
    direct.add_argument("--identity-file", required=True)
    sandbox.add_argument("--sbx-home", required=True)
    sandbox.add_argument("--sbx-executable")
    # Preserve the earlier direct example syntax without a route subcommand.
    arguments = list(sys.argv[1:] if argv is None else argv)
    if not arguments or arguments[0] not in ("direct", "sandbox", "-h", "--help"):
        arguments.insert(0, "direct")
    args = parser.parse_args(arguments)
    if args.route == "sandbox":
        transport = SandboxSSHTransport(args.host, user=args.user, port=args.port,
                                        sbx_home=args.sbx_home, sbx_executable=args.sbx_executable)
    else:
        transport = SSHTransport(args.host, user=args.user, port=args.port,
                                 known_hosts=args.known_hosts, identity_file=args.identity_file)
    with Client(transport) as client:
        if args.handle:
            request = client.request(args.handle)
            status = request.status()
            print(json.dumps(status))
            if status["state"] in {"completed", "failed", "interrupted"}:
                print(json.dumps(request.result()))
        else:
            print(json.dumps({"profiles": [profile.name for profile in client.profiles()]}))


if __name__ == "__main__":
    main()

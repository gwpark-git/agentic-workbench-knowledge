"""Pure ordinary-Python generated-code parsing; no transport or code execution."""
import json

from wb_client import Client, parse_generated_result


class NoExchange:
    def exchange(self, _):
        raise AssertionError("This pure example must not perform transport I/O")


def main():
    proposal = {
        "schema": "wb.generated-result.v1", "explanation": "A synthetic scalar function.",
        "code": [{"id": "square", "language": "python", "source": "def square(x):\n    return x * x\n"}],
        "dependencies": [], "validation": {"status": "not_run", "evidence": []},
    }
    parsed = parse_generated_result(json.dumps(proposal))
    assert parsed["code_execution"] == "inert_text_only"
    assert parsed["validation_provenance"]["independently_verified"] is False
    print(json.dumps({"static_capabilities": Client(NoExchange()).capabilities(), "proposal": parsed}, indent=2))


if __name__ == "__main__":
    main()

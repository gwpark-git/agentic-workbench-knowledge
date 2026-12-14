"""Pure ordinary-Python example: no SSH, files, Codex or Jupyter required."""
import json
from wb_client.contract import selected_request

def main():
    request = selected_request("Return an inert reusable scalar function.",
                               context=["Synthetic interface: one finite number in and out."])
    print(json.dumps({"selected_request": request, "submitted": False}, indent=2))


if __name__ == "__main__":
    main()

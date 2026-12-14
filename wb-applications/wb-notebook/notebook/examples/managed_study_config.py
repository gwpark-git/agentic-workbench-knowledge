"""Dedicated single-user Notebook 7 entry for an operator-provisioned study socket."""
import os

from wb_jupyter.studies import configure_study_server

configure_study_server(
    c,
    principal=os.environ["WB_STUDY_PRINCIPAL"],
    socket_path=os.environ["WB_STUDY_SOCKET"],
    broker_uid=int(os.environ["WB_STUDY_BROKER_UID"]),
    visit_socket_path=os.environ.get("WB_VISIT_SOCKET"),
    visit_broker_uid=int(os.environ["WB_VISIT_BROKER_UID"]) if "WB_VISIT_BROKER_UID" in os.environ else None,
    notebook_path=os.environ.get("WB_RULE_NOTEBOOK_PATH"),
    forward_saved_rule_rows=os.environ.get("WB_AUTHENTICATED_RULE_ROWS") == "1",
    notebook_cells=os.environ.get("WB_STUDY_NOTEBOOK_CELLS") == "1",
)
c.ServerApp.ip = "127.0.0.1"
c.ServerApp.port_retries = 0

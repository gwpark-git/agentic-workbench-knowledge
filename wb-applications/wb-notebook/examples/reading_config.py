"""Optional single-user Notebook example for a fresh local environment.

Run with a dedicated token, a new workbook directory and trusted renderer paths.
This adds only the reading interface. Jupyter kernels retain normal user access.
"""
from pathlib import Path
import os

from wb_jupyter.authority import DedicatedTokenIdentityProvider

def executable(variable):
    p = Path(os.environ[variable])
    if not p.is_absolute() or not p.is_file() or not os.access(p, os.X_OK):
        raise ValueError(f"{variable} must be an absolute path to a reviewed executable.")
    return str(p.resolve(strict=True))

c = get_config()
c.ServerApp.ip = "127.0.0.1"
c.ServerApp.open_browser = False
c.ServerApp.port_retries = 0
c.ServerApp.identity_provider_class = DedicatedTokenIdentityProvider
c.DedicatedTokenIdentityProvider.user_id = "user-reader"
settings = dict(c.ServerApp.get("tornado_settings", {}))
if any(key.startswith("wb_") for key in settings):
    raise ValueError("Use a fresh Jupyter configuration for this single-user example.")
settings["wb_documentation"] = {"principal": "user-reader", "quarto": executable("WB_QUARTO")}
if os.environ.get("WB_CHROMIUM"):
    settings["wb_documentation"]["chromium"] = executable("WB_CHROMIUM")
c.ServerApp.tornado_settings = settings

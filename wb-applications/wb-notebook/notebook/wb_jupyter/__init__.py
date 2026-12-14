"""Explicit optional IPython extension; importing performs no wb/transport I/O.

"""
from IPython import get_ipython
from IPython.core.error import UsageError

from .magics import WBMagics

__version__ = "0.8.0rc8"
__all__ = ["configure", "load_ipython_extension", "unload_ipython_extension", "WBMagics"]


def load_ipython_extension(shell):
    existing = shell.find_line_magic("wb")
    for method in (existing, shell.find_cell_magic("wb")):
        if method is not None and not isinstance(getattr(method, "__self__", None), WBMagics):
            raise UsageError("Another extension owns %wb or %%wb; unload it explicitly first.")
    if existing is None:
        shell.register_magics(WBMagics(shell))


def configure(client, *, catalog=None, frontend=None, shell=None):
    """Bind a caller-owned Client; no connection, selection or permission grant."""
    shell = shell if shell is not None else get_ipython()
    if shell is None:
        raise UsageError("Load wb_jupyter in an IPython shell first.")
    method = shell.find_line_magic("wb")
    owner = getattr(method, "__self__", None)
    if not isinstance(owner, WBMagics):
        raise UsageError("Run %load_ext wb_jupyter before configure(client).")
    owner.configure(client, catalog=catalog, frontend=frontend)
    return owner


def unload_ipython_extension(shell):
    method = shell.find_line_magic("wb")
    owner = getattr(method, "__self__", None)
    if isinstance(owner, WBMagics):
        for kind in ("line", "cell"):
            registered = shell.magics_manager.magics[kind].get("wb")
            if getattr(registered, "__self__", None) is owner:
                shell.magics_manager.magics[kind].pop("wb")
        shell.magics_manager.registry.pop(type(owner).__name__, None)
        owner._clear_references()
        owner.client = owner.catalog = owner.frontend = None
        # Client lifetime remains with its explicit caller; no native cancellation.


def _jupyter_server_extension_points():
    return [{"module": "wb_jupyter"}]


def _load_jupyter_server_extension(serverapp):
    from .server import _load_jupyter_server_extension as load
    load(serverapp)

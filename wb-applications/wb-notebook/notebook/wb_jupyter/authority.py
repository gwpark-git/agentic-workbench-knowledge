"""Authenticated bindings for a dedicated single-user Jupyter server.

Provision a separate OS/container security realm, token and cookie secret per
user. The Workbench factory receives Jupyter's authenticated username. Notebook
requests never supply an account, role, shell command endpoint or policy path.
"""
from hmac import compare_digest
import re

from jupyter_server.auth import IdentityProvider, User
from traitlets import Unicode

from .bridge import Workbench


class DedicatedTokenIdentityProvider(IdentityProvider):
    """Use one server-managed token for one stable Workbench user identity."""

    user_id = Unicode("", config=True, help="Workbench identity of this dedicated single-user server.")

    def validate_security(self, app, ssl_options=None):
        super().validate_security(app, ssl_options)
        if not self.token or not re.fullmatch(r"user-[A-Za-z0-9_-]{1,64}", self.user_id):
            raise ValueError("Configure a nonempty private token and stable user ID for this server.")

    def _identity(self, presented):
        if self.token and presented and self.user_id and compare_digest(presented.encode(), self.token.encode()):
            return User(username=self.user_id)
        return None

    async def get_user_token(self, handler):
        return self._identity(self.get_token(handler))

    def process_login_form(self, handler):
        return self._identity(handler.get_argument("password", default=""))

    def get_user_cookie(self, handler):
        user = super().get_user_cookie(handler)
        if self.token and user and user.username == self.user_id:
            return user
        return None


def principal_workbenches(admin_id, admin_factory):
    """Pass only the configured admin's authenticated requests to the native Client."""
    if not isinstance(admin_id, str) or not re.fullmatch(r"user-[A-Za-z0-9_-]{1,64}", admin_id):
        raise ValueError("A stable Workbench admin identity is required.")

    def factory(principal):
        if principal == admin_id and admin_factory is not None:
            wb = admin_factory(principal)
            if wb.client is None:
                raise ValueError("The admin binding requires a configured native Workbench Client.")
            wb.account = {"user_id": principal, "role": "Admin"}
            wb.native_tasks = True
            return wb
        wb = Workbench()
        wb.account = {"user_id": principal, "role": "Restricted"}
        return wb

    return factory

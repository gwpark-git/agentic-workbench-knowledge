"""Sanitized client errors; no SSH command/config/credential or stderr dump."""


class ClientError(ValueError):
    def __init__(self, code, message, *, acceptance_unknown=False, known_reference=None,
                 native_acknowledged=False, request_handle=None):
        self.code = code
        self.message = message
        self.acceptance_unknown = acceptance_unknown
        self.known_reference = known_reference
        self.native_acknowledged = native_acknowledged
        self.request_handle = request_handle
        super().__init__(message)

    def as_dict(self):
        value = {"code": self.code, "message": self.message, "acceptance_unknown": self.acceptance_unknown}
        if self.known_reference:
            value["known_native_reference"] = dict(self.known_reference)
        if self.native_acknowledged:
            value["native_acknowledged"] = True
        if self.request_handle:
            value["request_handle"] = self.request_handle
        return value


class TransportError(ClientError):
    """Partial stdout is private parsing evidence, omitted from public errors."""
    def __init__(self, code, message, *, partial_stdout=b"", truncated=False):
        super().__init__(code, message)
        self.partial_stdout = partial_stdout
        self.truncated = truncated


def require(condition, code, message):
    if not condition:
        raise ClientError(code, message)

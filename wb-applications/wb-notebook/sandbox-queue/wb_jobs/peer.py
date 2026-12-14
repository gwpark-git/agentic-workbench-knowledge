"""Opt-in extension of an authenticated, single-account managed peer."""

from wb_python.errors import WorkbenchError, require
from wb_interactive import ProtocolError

from . import ACTION, Jobs


class JobPeer:
    """The host remains the sole owner of identity, authorization and study dispatch."""

    def __init__(self, base, root, generation):
        self.base = base

        def admit():
            require(base.verify(), "permission_denied", "Recheck the commissioned principal.")
            return generation()

        self.jobs = Jobs(root, admit)

    def __call__(self, studies, action, data, *, notebook_cells=False):
        if action != ACTION:
            return self.base(studies, action, data, notebook_cells=notebook_cells)
        require(notebook_cells and studies.principal == self.base.principal and self.base.verify(),
                "permission_denied", "Recheck the commissioned principal.")
        try:
            return self.jobs.request(data)
        except ProtocolError as error:
            raise WorkbenchError(error.code, "Check the original sandbox job.") from None
        except WorkbenchError:
            raise
        except (ValueError, KeyError, TypeError, RecursionError, OverflowError, OSError):
            raise WorkbenchError("job_unavailable", "Check the original sandbox job.") from None

    def close(self):
        self.jobs.close()

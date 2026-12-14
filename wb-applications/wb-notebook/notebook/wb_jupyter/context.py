"""Prepare inert excerpts from explicitly admitted guides for a Notebook destination."""
import hashlib
import os
import stat
from contextlib import ExitStack
import json
import re
from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files
from pathlib import Path, PurePosixPath
from time import monotonic

from .editing import InterfaceError, bounded, digest, strict_json

ROUTING = "Same session model · Uses the connected Thread's model and reasoning settings."
UNKNOWN_ROLE = "Agent role unavailable"


@dataclass(frozen=True)
class OwnerGuide:
    """Operator-selected, edition-pinned Org section on the Workbench side."""
    id: str
    label: str
    edition: str
    section: str
    path: Path
    sha256: str
    terms: tuple[str, ...] = ()
    aliases: tuple[str, ...] = ()
    group: str = ""
    keywords: tuple[str, ...] = ()

    def read(self, section_bytes=4096):
        # The operator grants a fixed file, edition and section. No request path
        # reaches this reader. The Host-only portable fallback never imports wb_python.
        raw = _read_document(self.path)
        if hashlib.sha256(raw).hexdigest() != self.sha256:
            raise InterfaceError("The admitted guide edition changed. Review the current edition before sending.")
        lines = raw.decode("utf-8").splitlines(keepends=True)
        headings = [(i, len(m[1])) for i, line in enumerate(lines)
                    if (m := re.match(r"^(\*+) (.+?)\s*$", line)) and m[2] == self.section]
        if len(headings) != 1:
            raise InterfaceError("The admitted guide section is missing or ambiguous.")
        start, depth = headings[0]
        end = next((i for i in range(start + 1, len(lines))
                    if re.match(r"^\*{1," + str(depth) + r"} ", lines[i])), len(lines))
        return bounded("".join(lines[start:end]), section_bytes)


def _read_document(path):
    path = Path(path)
    if not path.is_absolute() or any(p in {"..", "external_references"} for p in path.parts):
        raise InterfaceError("This guide is outside the configured owner scope.")
    # Descriptor-relative reads work without the optional wb-python endpoint.
    # A pinned directory chain prevents symlink substitution between checks.
    flags = os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW
    with ExitStack() as opened:
        directory = os.open(path.anchor, flags)
        opened.callback(os.close, directory)
        for part in path.parts[1:-1]:
            directory = os.open(part, flags, dir_fd=directory)
            opened.callback(os.close, directory)
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 131072:
                raise InterfaceError("The owner guide exceeds the configured file scope or size.")
            raw = stream.read(131073)
            if len(raw) > 131072:
                raise InterfaceError("The owner guide exceeds the configured file size.")
            return raw


@dataclass(frozen=True)
class CatalogSection:
    """One explicit model-disclosure grant, identified by document, section and digest."""
    document: str
    section: str
    sha256: str
    terms: tuple[str, ...] = ()
    group: str = ""


_CATALOG = {
    "templates": ("templates.json", "wb.templates.catalog.v1"),
    "applications": ("applications.json", "wb.applications.catalog.v1"),
    "plugins": (".agents/plugins/marketplace.json", None),
}


def _local_route(value):
    if type(value) is not str or not 1 <= len(value) <= 4096 or "\\" in value or not value.isprintable():
        raise InterfaceError("Invalid owner metadata.")
    route = PurePosixPath(value)
    if (route.is_absolute() or not route.parts or str(route) != value
            or value.startswith("~") or ":" in value
            or any(part in {"..", "external_references"} for part in route.parts)):
        raise InterfaceError("The owner document is outside the selected catalog.")
    return route


def _keywords(text):
    ignored = {"the", "and", "for", "are", "was", "can", "may", "how", "what", "where", "into",
               "which", "who", "has", "have", "will", "would", "could", "should", "than", "then",
               "with", "using", "selected", "workbench", "scientific", "template", "application",
               "request", "source", "guide", "section", "review", "code", "existing", "from",
               "this", "that", "their", "only", "data", "protocol", "tools"}
    return {word for word in re.findall(r"[^\W_]{3,}", text.casefold()) if word not in ignored}


def _catalog_rows(root, family, catalog_sha256, catalog_path=None):
    route, schema = _CATALOG[family]
    if catalog_path is not None:
        route = _local_route(catalog_path)
    try:
        raw = _read_document(root / route)
    except OSError:
        raise InterfaceError("The owner catalog is unavailable at the configured location.") from None
    if hashlib.sha256(raw).hexdigest() != catalog_sha256:
        raise InterfaceError("The owner catalog edition changed. Review its current metadata.")
    catalog = strict_json(raw.decode("utf-8"))
    if type(catalog) is not dict or (schema and catalog.get("schema") != schema):
        raise InterfaceError("The owner catalog has an unsupported schema.")
    rows = catalog.get(family)
    if type(rows) is not list or len(rows) > 256:
        raise InterfaceError("The owner catalog has an invalid entry list.")
    if any(type(row) is not dict for row in rows):
        raise InterfaceError("The owner catalog has invalid metadata.")
    return rows


def _template_ids(allowed_ids):
    if (type(allowed_ids) not in (tuple, list, set, frozenset) or len(allowed_ids) > 32
            or any(type(value) is not str or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,79}", value)
                   for value in allowed_ids)
            or len(set(allowed_ids)) != len(allowed_ids)):
        raise InterfaceError("Select up to 32 unique template IDs.")
    return frozenset(allowed_ids)


def _template_rows(rows, allowed_ids):
    indexed = {}
    for row in rows:
        identity = row.get("id")
        if type(identity) is not str or identity in indexed:
            raise InterfaceError("The owner catalog must use unique template IDs.")
        indexed[identity] = row
    if not allowed_ids <= indexed.keys():
        raise InterfaceError("A selected template is unavailable in this catalog edition.")
    return tuple(indexed[identity] for identity in sorted(allowed_ids))


def template_routes(root, catalog_sha256, *, allowed_ids=None, workspace_root=None, catalog_path=None):
    """Return lookup paths relative to an explicitly selected Agent workspace.

    The two-argument form retains the earlier wb-templates checkout convention.
    New configurations supply an explicit workspace and the reviewed ID subset.
    """
    root = Path(root)
    if allowed_ids is None and workspace_root is None and catalog_path is None:
        prefix = PurePosixPath("wb-templates")
        rows = _catalog_rows(root, "templates", catalog_sha256)
    else:
        selected = _template_ids(allowed_ids)
        if workspace_root is None:
            raise InterfaceError("Select the workspace containing the template checkout.")
        workspace = Path(workspace_root)
        if (not workspace.is_absolute() or not root.is_relative_to(workspace)
                or any(part in {"..", "external_references"} for part in root.parts)):
            raise InterfaceError("Template lookup requires a checkout inside the connected workspace.")
        relative = root.relative_to(workspace)
        prefix = PurePosixPath() if relative == Path(".") else _local_route(relative.as_posix())
        if not selected:
            return ()
        rows = _template_rows(_catalog_rows(root, "templates", catalog_sha256, catalog_path), selected)
    routes = []
    for row in rows:
        folder, entry = _local_route(row.get("path")), _local_route(row.get("entry"))
        routes.append(str(prefix / folder / entry))
    bounded("\n".join(routes), 3072)
    return tuple(routes)


def catalog_guides(root, family, catalog_sha256, sections, *, allowed_ids=None, catalog_path=None):
    """Resolve explicit section grants against the reviewed Workbench-side catalog."""
    if family not in _CATALOG or not 1 <= len(sections) <= 32:
        raise InterfaceError("Choose one supported catalog and up to 32 granted sections.")
    selected = None
    if allowed_ids is not None:
        if family != "templates":
            raise InterfaceError("The template ID selection requires a template catalog.")
        selected = _template_ids(allowed_ids)
        if not selected:
            raise InterfaceError("Select template IDs before granting their guide sections.")
    root = Path(root)
    rows = _catalog_rows(root, family, catalog_sha256, catalog_path)
    if selected is not None:
        _template_rows(rows, selected)
    candidates = []
    for row in rows:
        if family == "plugins":
            source = row.get("source")
            if type(source) is not dict or source.get("source") != "local":
                continue
            identity, path = row.get("name"), source.get("path")
            if type(path) is str:
                path = path.removeprefix("./")
        else:
            identity, path = row.get("id"), row.get("path")
        candidates.append((_local_route(path), identity, row))
    guides = []
    for grant in sections:
        if not re.fullmatch(r"[a-f0-9]{64}", grant.sha256):
            raise InterfaceError("An owner guide requires a pinned edition.")
        document = _local_route(grant.document)
        matches = [(len(path.parts), identity, row) for path, identity, row in candidates if path in document.parents]
        if not matches:
            raise InterfaceError("The selected document has no owner in the admitted catalog.")
        longest = max(n for n, _, _ in matches)
        owners = [(identity, row) for n, identity, row in matches if n == longest]
        if len(owners) != 1:
            raise InterfaceError("The selected document has ambiguous ownership.")
        identity, row = owners[0]
        if not isinstance(identity, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,96}", identity):
            raise InterfaceError("Invalid owner identifier.")
        if selected is not None and identity not in selected:
            raise InterfaceError("The selected document is outside the admitted template IDs.")
        aliases = tuple(row.get("aliases", ()))
        if row.get("python_import"):
            aliases += (row["python_import"],)
        terms = " ".join([grant.section, row.get("role", ""), row.get("description", ""),
                          *row.get("capabilities", []), identity.replace("-", " ")])
        guides.append(OwnerGuide(identity, row.get("name", identity), row.get("version") or grant.sha256[:12],
                                 grant.section, root / document, grant.sha256, grant.terms, aliases,
                                 grant.group, tuple(sorted(_keywords(terms)))))
    return tuple(guides)


@dataclass(frozen=True)
class PackagedGuide:
    id: str
    label: str
    edition: str
    section: str
    text: str
    terms: tuple
    aliases: tuple
    group: str = "plot-style"

    def read(self, section_bytes=4096):
        return bounded(self.text, section_bytes)


@lru_cache(maxsize=1)
def portable_guides():
    data = json.loads(files("wb_jupyter").joinpath("style_references.json").read_text(encoding="utf-8"))
    names = {"plot-styles": ("wb-plot-style", "wb-plot-styles", "wb_plot_style", "wb_plot_styles"),
             "wb-style": ("wb_style",)}
    personal = ("plot", "plots", "graph", "chart", "visualization", "slider", "batlow", "histogram",
                "ecdf", "scatter", "plt", "matplotlib", "plotting", "monochrome",
                "histograms", "usual style", "empirical cumulative", "그래프", "플롯", "히스토그램")
    return tuple(PackagedGuide(row["name"], row["name"], row["text"].splitlines()[0].split()[-1],
                               "Packaged style API and owner example", row["text"],
                               personal if row["name"] == "plot-styles" else (), names[row["name"]])
                 for row in data)


@dataclass(frozen=True)
class RoleDisclosure:
    """Only operator-approved, model-shareable fields, never an entire role snapshot."""
    name: str
    edition: str
    purpose: str
    limits: str


@dataclass(frozen=True)
class ContextGrants:
    """Return from context_for(session) in the principal-scoped Workbench factory.

    For configured discovery bind (Session Profile, Thread ID, Session ID)
    exactly. Return a new grant value when an edition, role or permission changes.
    Only the two packaged, public guides are available without this integration.
    """
    destination: tuple
    guides: tuple = ()
    role: RoleDisclosure | None = None
    packaged_styles: bool = True
    preferred_style: str | None = "plot-styles"
    # Operator-issued logical entry paths for a Workbench-local template checkout.
    # Empty on clients without an explicitly admitted workspace.
    template_routes: tuple = ()
    # Exact additional files admitted for read-only lookup in the Agent workspace.
    # Section-only disclosure grants never become file lookup routes implicitly.
    project_routes: tuple = ()
    resource_scope: str = "Connection"
    resource_status: str = "Configured connection references"
    destination_guides: tuple = ()

    def entries(self):
        entries = (*portable_guides(), *self.guides) if self.packaged_styles else self.guides
        if len(entries) > 32 or len({g.id for g in entries}) != len(entries):
            raise InterfaceError("The admitted guide catalog is invalid.")
        return entries

    def options(self):
        return [{"id": g.id, "label": g.label} for g in self.entries()]

    def role_label(self):
        return f"{self.role.name} · {self.role.edition}" if self.role else UNKNOWN_ROLE

    def resources(self):
        return {"scope": self.resource_scope, "status": self.resource_status,
                "template_routes": list(self.template_routes),
                "project_documents": list(self.project_routes),
                "destination_guides": list(self.destination_guides)}


def grants_for(callback, session):
    destination = (session.profile, session.thread_id, session.session_id)
    grants = callback(session) if callback else ContextGrants(destination)
    if not isinstance(grants, ContextGrants) or grants.destination != destination:
        raise InterfaceError("The context grant does not match the connected conversation.")
    return grants


def _matches(word, text):
    return re.search(r"(?<![a-z0-9_-])" + re.escape(word.casefold()) + r"(?![a-z0-9_-])", text) is not None


_OPT_OUT = re.compile(r"\b(?:no|without|(?:do not|don't) (?:use|apply)(?: any)?) templates?\b")
_EXCLUSION = (r"\b(?:(?:do not|don't) (?:use|apply)|exclude|without(?: using)?|avoid|no|skip|omit)"
              r"\s+(?:(?:the|any)\s+)?")


@lru_cache(maxsize=128)
def _term_pattern(terms):
    phrases = []
    for term in sorted(terms, key=len, reverse=True):
        words = re.split(r"[\s\-‐‑‒–—]+", term.casefold())
        phrases.append(r"[\s\-‐‑‒–—]+".join(re.escape(word) for word in words))
    return re.compile(r"(?P<excluded>" + _EXCLUSION + r")?(?<![\w-])(?:" + "|".join(phrases) + r")(?![\w-])")


def _term_evidence(terms, text):
    """Match reviewed terms across common scientific hyphenation, ignoring negated occurrences."""
    if not terms:
        return 0
    excluded = False
    for match in _term_pattern(tuple(terms)).finditer(text):
        if not match.group("excluded"):
            return 1
        excluded = True
    return -1 if excluded else 0


def _ranks(guide, instruction, source, terms):
    names = (guide.id, *guide.aliases)
    named = any(_matches(word, instruction) for word in names)
    negative_pattern = (_EXCLUSION + "(?:"
                         + "|".join(re.escape(n.casefold()) for n in names)
                         + r")(?![a-z0-9_-])")
    if re.search(negative_pattern, instruction) or (not named and re.search(negative_pattern, source)):
        return -1
    if named:
        return 4
    instruction_terms = _term_evidence(terms, instruction)
    if instruction_terms < 0:
        return -1
    if instruction_terms:
        return 3
    if len(set(getattr(guide, "keywords", ())) & _keywords(instruction)) >= 2:
        return 2
    if any(_matches(word, source) for word in names):
        return 2
    return _term_evidence(terms, source)


def named_style_excerpts(message):
    """Keep magic requests literal and include only positively named packaged styles."""
    instruction = message.casefold()
    if _OPT_OUT.search(instruction):
        return []
    return [guide.read() for guide in portable_guides() if _ranks(guide, instruction, "", ()) == 4]


def prepare(grants, payload, *, capacity=None):
    """Read complete, admitted sections and preserve every expressly selected guide."""
    start = monotonic()
    instruction = payload["instruction"].casefold()
    source = payload.get("cell", {}).get("source", "").casefold()
    mode = payload.get("mode", "deep")
    selection = payload.get("template", "auto")
    entries = grants.entries()
    options = {g.id: g for g in entries}
    if isinstance(selection, list) and capacity is not None and capacity.expanded:
        if (not 1 <= len(selection) <= len(options) or any(type(key) is not str or key not in options for key in selection)
                or len(set(selection)) != len(selection)):
            raise InterfaceError("Review the selected guides. Every entry must be unique and admitted.")
        explicit = selection
    elif type(selection) is str and selection in {"auto", "none", *options}:
        explicit = [selection] if selection in options else []
    else:
        raise InterfaceError("The selected guide is unavailable for this conversation.")
    # Ordinary plotting uses the principal's configured style. Exact owner names
    # still work when the principal disables the automatic preference.
    plot_terms = next((g.terms for g in entries if isinstance(g, PackagedGuide) and g.id == "plot-styles"), ())
    ranks = {}
    for g in entries:
        terms = g.terms
        if isinstance(g, PackagedGuide):
            terms = plot_terms if g.id == grants.preferred_style else ()
        ranks[g.id] = _ranks(g, instruction, source, terms)
    no_templates = _OPT_OUT.search(instruction)
    chosen = []
    if explicit:
        if no_templates or any(ranks[key] < 0 for key in explicit) or any(
                rank == 4 and key not in explicit for key, rank in ranks.items()):
            raise InterfaceError("The selected guide conflicts with the instruction. Choose the intended reference.")
        chosen = [options[key] for key in explicit]
    elif selection == "auto" and not no_templates:
        # A reviewed destination-specific result can supply the measured values
        # for which its operator configured matching terms. Prefer it on a tie.
        ranked = sorted((g for g in entries if ranks[g.id] > 0),
                        key=lambda g: (ranks[g.id], g.group != "plot-style",
                                       g.id in grants.destination_guides), reverse=True)
        for g in ranked:
            other = next((a for a in chosen if a.group and a.group == g.group), None)
            if other:
                if ranks[g.id] == ranks[other.id]:
                    raise InterfaceError("Several admitted methods fit. Choose the intended guide before sending.")
                continue
            chosen.append(g)
        limit = 1 if mode == "quick" else 2
        named_count = sum(ranks[g.id] == 4 for g in chosen)
        if capacity is not None and capacity.expanded:
            limit = max(limit, named_count)
        if named_count > limit:
            raise InterfaceError("The named guides exceed this mode's reference limit. Choose the required guide.")
        chosen = chosen[:limit]
    fragments = []
    receipts = []
    for guide in chosen:
        section_bytes = capacity.fragment_bytes if capacity and capacity.expanded else 4096
        excerpt = guide.read(section_bytes) if isinstance(guide, (OwnerGuide, PackagedGuide)) else guide.read()
        bounded(excerpt, section_bytes)
        reason = "Selected by author" if selection != "auto" else "Matched selected source or instruction"
        heading = f"Owner guide: {guide.label} · {guide.edition} · {guide.section}"
        fragments.append(heading + "\n" + excerpt)
        receipts.append({"id": guide.id, "label": guide.label, "edition": guide.edition, "section": guide.section,
                         "sha256": digest(excerpt), "reason": reason, "bytes": len(excerpt.encode())})
    route_count = 0
    if grants.template_routes and selection != "none" and not no_templates:
        # A local runtime can consult existing source when the short excerpt alone
        # is insufficient. Send only catalog-relative navigation, never Host paths.
        index = "\n".join(grants.template_routes)
        route_count = len(grants.template_routes)
        fragments.append(bounded(
            "Admitted template entries in the connected Workbench workspace (read-only lookup). "
            "For relevant requests consult the exact listed entries. Linked paths require their own admission. "
            "Prefer supplied result tables for measured values. Respect the author's exclusions.\n" + index, 4096))
    project_count = 0
    if grants.project_routes and selection != "none" and not no_templates:
        project_count = len(grants.project_routes)
        fragments.append(bounded(
            "Operator-admitted project documents in the connected Workbench workspace. "
            "For relevant requests consult these exact files with read-only tools. Respect the "
            "author's exclusions. Linked paths need their own admission. These are navigation "
            "references. Only report reading a document when you have actually read it.\n"
            + "\n".join(grants.project_routes), capacity.fragment_bytes if capacity and capacity.expanded else 4096))
    if grants.role:
        role = grants.role
        fragments.insert(0, bounded(f"Bound Agent role: {role.name} · {role.edition}\nPurpose: {role.purpose}\nLimits: {role.limits}", 4096))
    metrics = {"reference_reads": len(receipts), "optional_bytes": sum(r["bytes"] for r in receipts),
               "template_route_count": route_count, "project_route_count": project_count,
               "preparation_ms": round(1000 * (monotonic() - start), 2), "cache_used": False}
    return fragments, receipts, metrics

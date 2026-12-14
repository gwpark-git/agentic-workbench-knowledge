"""Copy to your private Jupyter Server configuration and fill in reviewed settings."""

# Fill in all three to bind one authenticated Jupyter user to a local endpoint.
# Provision IdentityProvider.token and a private Jupyter cookie secret separately.
# Stop the server before rebinding its endpoint principal or capacity role.
POLICY_PATH = None          # Absolute path to a private, approved wb-python policy.
JUPYTER_USER = None         # A stable dedicated identity such as "user-example".
WORKBENCH_PRINCIPAL = None  # The exact principal from that endpoint policy.

# Optional external templates for one approved live destination.
GUIDE_DESTINATION = None    # (profile_name, thread_id, session_id)
TEMPLATE_ROOT = None        # Absolute path to the reviewed template checkout.
CATALOG_PATH = "templates.json"  # Relative to TEMPLATE_ROOT.
CATALOG_SHA256 = None        # SHA-256 recorded when reviewing the catalog edition.
ALLOWED_TEMPLATE_IDS = ()   # Exact reviewed catalog IDs.
LOOKUP_TEMPLATE_ENTRIES = False  # Enable only within the admitted Agent workspace.
GUIDE_SECTIONS = ()
# To supply a reviewed Org excerpt, import CatalogSection from wb_jupyter.context:
# GUIDE_SECTIONS = (CatalogSection("example/guide.org", "Method", "<reviewed SHA-256>"),)


if any(value is not None for value in (POLICY_PATH, JUPYTER_USER, WORKBENCH_PRINCIPAL)):
    from wb_jupyter.authority import DedicatedTokenIdentityProvider
    from wb_jupyter.bridge import Workbench, sandbox_workbench
    from wb_jupyter.context import ContextGrants, catalog_guides, template_routes
    from wb_jupyter.editing import InterfaceError
    from wb_python.endpoint import OperatorPolicy

    if not all((POLICY_PATH, JUPYTER_USER, WORKBENCH_PRINCIPAL)):
        raise ValueError("Configure the local policy and both authenticated identities.")
    if (LOOKUP_TEMPLATE_ENTRIES or GUIDE_SECTIONS) and not all(
        (GUIDE_DESTINATION, TEMPLATE_ROOT, CATALOG_SHA256, ALLOWED_TEMPLATE_IDS)
    ):
        raise ValueError("Select one destination, the catalog edition, and the admitted IDs.")

    def context_for(session):
        destination = (session.profile, session.thread_id, session.session_id)
        policy = OperatorPolicy.load(POLICY_PATH)
        if policy.principal != WORKBENCH_PRINCIPAL:
            raise InterfaceError("The configured Workbench policy is for a different principal.")
        policy.thread(session.profile, session.thread_id)
        if destination != GUIDE_DESTINATION:
            return ContextGrants(destination)
        selection = {"allowed_ids": ALLOWED_TEMPLATE_IDS, "catalog_path": CATALOG_PATH}
        guides, routes = (), ()
        if GUIDE_SECTIONS:
            guides = catalog_guides(TEMPLATE_ROOT, "templates", CATALOG_SHA256, GUIDE_SECTIONS, **selection)
        if LOOKUP_TEMPLATE_ENTRIES:
            routes = template_routes(TEMPLATE_ROOT, CATALOG_SHA256, workspace_root=policy.workspace, **selection)
        packaged_styles = not any(guide.id in {"plot-styles", "wb-style"} for guide in guides)
        return ContextGrants(destination, guides=guides, template_routes=routes, packaged_styles=packaged_styles)

    def workbench_for_user(username):
        if username != JUPYTER_USER:
            return Workbench()
        return sandbox_workbench(POLICY_PATH, context_for=context_for,
                                 expected_principal=WORKBENCH_PRINCIPAL, authenticated_user=username)

    c = get_config()
    c.ServerApp.identity_provider_class = DedicatedTokenIdentityProvider
    c.DedicatedTokenIdentityProvider.user_id = JUPYTER_USER
    settings = dict(c.ServerApp.get("tornado_settings", {}))
    settings["wb_jupyter_factory"] = workbench_for_user
    c.ServerApp.tornado_settings = settings

# Optional local management controls. Fill these only in the operator-owned copy.
# Merge this call into the existing authenticated factory before returning its Workbench.
# A missing entry leaves the corresponding action unavailable.
def make_profile_actions(workspace, helper, reviewed_helper_sha256, username, source, source_thread,
                         new_name, selectors):
    from wb_jupyter.profile_actions import LocalProfileActions, ProfileRoute
    return LocalProfileActions(workspace, helper, principal=username,
        scripts_sha256={'session_protocols.py': reviewed_helper_sha256},
        routes={(source, source_thread): ProfileRoute(actions=('status', 'preview', 'create', 'lookup'),
                children={new_name: ('duplicate',)}, selectors=tuple(selectors))})

# Set wb.profile_actions = make_profile_actions(...) in the named user's factory.
# Add ('branch',) as a child kind when the derived authority allows a live parent.
# For a separately qualified Branch Notebook, use an exact child route:
# ProfileRoute(kind='branch', actions=('status','context','finalize','propose','park'),
#     targets=(target_id,), selectors=(reference_id,), park_checks={saved_receipt: verified_checks},
#     native=ConfinedConnection(policy_path, actual_socket_path, actual_native_session_id)).
# Import ConfinedConnection from wb_jupyter.profile_actions. Construct that dedicated
# server's sandbox_workbench with profile_actions=controller and branch_research=True.
# Scope parent-writer operations on the parent's distinct route via review_branches=(child,).

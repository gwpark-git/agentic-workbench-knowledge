# Getting started with Agentic Workbench

[AI-generated text](#credits-and-scope) · Gunwoo Park · Agentic Workbench 1.0.0 · 14 December 2026

**Read a research conversation first.** [Brownian motion](demonstrations/Brownian_motion/README.md) follows a single tracer from the Stokes–Einstein relation to molecular dynamics. [Colloid CS](demonstrations/colloid_CS/README.md) asks how measured osmotic pressure constrains collective diffusion. Both show saved figures without installing anything. For the Jupyter interface, see [the illustrated tour](wb-applications/wb-notebook/interface-guide/README.md).

## Prepare the sources

Use Python 3.11 or newer on a POSIX system. Review [bootstrap.py](bootstrap.py) and [releases.json](releases.json) from a trusted copy first. Use an ordinary user account and a fresh directory. The repository includes both [applications](wb-applications/README.md). A standard GitHub source download still needs the two external collections.

```sh
git clone https://github.com/gwpark-git/agentic-workbench-knowledge.git
cd agentic-workbench-knowledge
python3 -IB bootstrap.py
```

When starting from a prepared copy, skip the clone and enter its root. With Git and HTTPS access the last command downloads missing Plugins and Templates at their exact commits, checks their contents and places plain source directories beside `wb-applications`. It reuses matching folders. It never updates an existing folder in place. If a folder differs, preserve it and use a new directory. No hooks, packages, kernels, agents or services are activated.

**Full source ZIP** — extract with executable permissions and hidden files intact. Run the following offline from its root. This checks source integrity only. Installing optional dependencies may still need a package index.

```sh
python3 -IB bootstrap.py --check
python3 -IB wb-applications/wb-notebook/verify.py
```

## Choose a first task

Before running the Installer, read `wb-plugins/wb-plugin-installer/INSTALLATION.org` and `references/first-use.org` in that package. Review the helper and Security Intake as inert sources. Org files are plain text. Asterisks mark headings, `#+title:` gives the title and `[[file:...]]` marks a link. Examples are for reading until you choose to run them.

| Goal | Command after review | What to look for |
|---|---|---|
| Start small | `python3 -IB bootstrap.py --plan minimum` | Essential Profile tools, an Ontology exercise and an offline Notebook reading |
| Prepare the whole collection | `python3 -IB bootstrap.py --plan normal` | Regular Plugins and Templates, Notebook and compatible Client sources |

Both commands check local files and run the existing Installer's `start` preview offline. Look for `planned`. An `attention` message identifies the missing or inconsistent source. The Installer may ask for a separately obtained Client. This edition supplies the [matching source](wb-applications/README.md#using-the-bundled-client).

To continue in Codex, choose a model and effort appropriate to your budget. Give the agent the reviewed source directory and a separate receiving workspace. For example:

> Prepare wb-applications in minimum mode for this workspace. Follow the Installer's first-use guide, show the proposed changes and request the required review before installing. Plan Session Protocols separately. Finish with doctor and show me how to resume my first Session Profile.

Replace `minimum` with `normal` for the larger selection. Select only the hooks and services you intend to use. After choosing a Session Profile, expect a short explanation of its scope and recovery path. An optional User Profile such as `user-JD` helps distinguish personal comments such as `# JD:`. If the summary is missing, use the recovery instructions in the first-use guide. For a connected Notebook, follow the [application setup](wb-applications/README.md).

## Release record

Run `python3 -IB bootstrap.py --version` to read the main distribution's `version` and release date offline, even before fetching the collections. This reports the edition of the source copy. Use `--check` to verify its contents. The individual packages keep their own versions, including wb-client 0.2.5 and the wb-notebook 0.8.0rc8 release candidate.

The `release` date identifies the combination. Schema 1 specifies each external repository, immutable Git commit and source SHA-256. The bundled versions are checked against package metadata. `applications_sha256` covers the applications directory and catalog. Each directory digest covers sorted UTF-8 POSIX relative file paths, each followed by a zero byte, an executable marker (`x` or `-`) and the raw SHA-256 of the file. Finder's `.DS_Store` is ignored by bootstrap. The stricter Notebook check requires a pristine copy without Finder metadata. Keep verified directories clean and work in copies. These checks rely on a trusted main release and cannot authenticate a modified release record.

## Credits and scope

Dr. Gunwoo Park directs Agentic Workbench. OpenAI Codex assisted with the release tooling, navigation and preparation of the two Notebook readings. See the [demonstration provenance](demonstrations/PROVENANCE.json). The [repository license](LICENSE) covers original project material subject to package-specific grants. Keep the [application licenses and notices](wb-applications/README.md), each collection's LICENSE, LICENSE_SCOPE.md and third-party notices. Git and Python are prerequisites under their own licenses. No service credentials, external account, research environment or Host connection are included.

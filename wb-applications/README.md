# Jupyter and the Host Client

[AI-generated text](../INSTALL.md#credits-and-scope) · Project direction by Gunwoo Park

These two source packages ship with [Agentic Workbench](../INSTALL.md). The [catalog](applications.json) lets the Installer find them. These are release snapshots from independent maintainers. Their upstream Git histories stay separate. Each package retains its own version, license and operating requirements.

| What would you like to do? | Start here |
|---|---|
| See a saved plot alongside its explanation | Open the [worked note](wb-notebook/interface-guide/examples/reading.html) locally or read [Brownian motion](../demonstrations/Brownian_motion/README.md) on GitHub. No account or running kernel is needed. |
| Try an Org file in Notebook 7 | Follow the [Org example](wb-notebook/examples/README.md#start-with-org-alone). The companion runs independently. |
| Turn selected cells into a document | Read the [illustrated guide](wb-notebook/interface-guide/README.md) and [Notebook instructions](wb-notebook/README.md). Quarto generates the reading copy. PDF also requires Chromium. |
| Connect an approved workspace | Review the [Client](wb-client/README.md) and [connection boundaries](wb-notebook/notebook/SECURITY.md). A running service, identity and grants are separate requirements. |

## Using the bundled Client

The standalone Notebook guide asks for a separately supplied Client wheel. This edition supplies its **0.2.5 source** in [wb-client](wb-client/README.md). Use the [Client review inventory](client-sources.sha256) to compare every source member. From inside `wb-client`, run `shasum -a 256 -c ../client-sources.sha256` on macOS or `sha256sum -c ../client-sources.sha256` on Linux. Read [Host review](wb-client/docs/HOST_REVIEW.org) before any Host installation or execution. On an approved system, use a fresh, trusted copy outside sandbox-writable mounts. With setuptools 77 or later, pip and the wheel build tooling in an isolated build environment, start in `wb-applications`. Build from a disposable copy because build tools write into their input tree.

```sh
build=$(mktemp -d)
cp -R ./wb-client "$build/wb-client"
python3 -m pip wheel --no-deps --no-build-isolation --no-index --wheel-dir "$build" "$build/wb-client"
export CLIENT_WHEEL="$build/wb_client-0.2.5-py3-none-any.whl"
export TEMPLATES="$PWD/../wb-templates"
```

Check the wheel before use. Keep the two absolute paths when following [Add Notebook and Quarto](wb-notebook/examples/README.md#add-notebook-and-quarto). The current distribution is **wb-notebook 0.8.0rc8**. Its Python import is `wb_jupyter`. The legacy `wb-jupyter` distribution overlaps with it. Start in a fresh environment.

The [Client MIT license](wb-client/LICENSE), [Client notices](wb-client/NOTICE.md), [Notebook license](wb-notebook/LICENSE) and notices inside each component travel with their respective packages.

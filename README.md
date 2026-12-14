# Unreal Colab Compute Bridge

UCCB prepares bounded procedural asset jobs, runs them on CPU or approved CUDA runtimes, and verifies the returned archives before staging them outside Unreal Content. Antigravity can discover UCCB as a separate local MCP server.

## Start locally

Use Python 3.12 on Windows with the dependencies in the supplied lockfile. Run `python -B -m unittest discover -s tests -v` and `python -B -m uccb.sync_contracts --check`. The Windows installation script checks installed dependencies and prints an additive MCP configuration fragment.

Prepare a neutral CPU test with `python -m uccb.cli --root .uccb-data prepare examples/terrain.json`. Run it locally with `python -m uccb.cli --root .uccb-data run-cpu JOB_ID`, or use the sanitized Colab notebook and stage the returned ZIP with `python -m uccb.cli --root .uccb-data stage JOB_ID archive.zip`.

## Status

Local tests cover the job lifecycle, verification, MCP stdio, manual account observations and reversible mode state with a test adapter. The Unreal commandlet fixture tests transient static mesh and texture import in a disposable project. Bridge-driven import, Landscape integration, viewport adaptation and mode benchmarking require separate live validation.

CUDA routes supported tensor work. Mesh simplification and height-derived normal baking currently run on CPU. GPU baking and pretrained-model inference remain experimental. Use a dedicated browser profile for each authorized Colab account and select it manually. See [architecture](ARCHITECTURE.md) and [security](SECURITY.md).

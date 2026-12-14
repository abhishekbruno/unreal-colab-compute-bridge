# Official Colab automation

Google's browser-connected Colab MCP server is the practical next integration for Windows. It requires a local MCP host that supports tool-list change notifications and uses a browser connection to an authenticated Colab session. Install and configure it as a separate MCP server after verifying host compatibility. Keep UCCB responsible for immutable job manifests and result validation.

- [Official browser-connected Colab MCP server](https://github.com/googlecolab/colab-mcp)
- [Official Colab CLI](https://github.com/googlecolab/google-colab-cli) currently lists Linux and macOS support. The Windows workstation has no native CLI installation.
- [Colab API MCP reference](https://developers.google.com/colab/api/reference/mcp) documents authenticated runtime and session tools. Do not enable a new billing project for this workflow.

Keep the runtime budget and concurrency constraints enforced by Colab. Preserve its authentication and browser session boundaries. Run only the intended cells and disconnect the specific UCCB runtime after verification. A tool change will not increase available sessions.

## Bounded cell handoff

The installed official server passed a local stdio handshake and advertised
`open_colab_browser_connection`. This is a connectivity check before browser
authorization. An Antigravity session must still confirm worksheet access,
runtime selection and post-connection tools.

Prepare a job with the existing CLI. Generate its Python cell using
`python -m uccb.cli --root DATA colab-cell JOB_ID`. Use `--allow-cuda` only for
an explicitly approved existing CUDA runtime. Run the cell in the authorized
notebook using the browser or a connected official MCP client.

For an archive up to 64 KiB, save the complete `UCCB-ZIP` and `UCCB-CHUNK`
output lines as plain ASCII and run
`python -m uccb.cli --root DATA colab-accept JOB_ID OUTPUT.txt`.
The receiver verifies the archive length and digest before the ledger applies
the existing job binding and file-format checks. If the client truncates output,
use the ordinary notebook ZIP transfer and `stage` command. Results above the
inline cap use the notebook download action.

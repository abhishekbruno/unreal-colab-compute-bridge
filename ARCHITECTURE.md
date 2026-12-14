# Architecture and protocol

```mermaid
flowchart LR
  A[Antigravity local] --> M[Local UCCB MCP / CLI]
  A --> U[Existing Unreal MCP]
  M --> Q[Local immutable job queue]
  Q -->|manual upload or private Drive| C[Colab notebook finite batch]
  C --> W[Allowlisted asset handlers CPU or GPU]
  W --> R[Result ZIP + manifest + checksums]
  R -->|download / sync| V[Local verifier + staging]
  V --> P[Reviewed import plan]
  P --> U
  U --> E[Local Unreal Editor]
  O[Local VRAM optimizer] --> E
```

## Responsibilities
Local MCP is the control plane. Colab is an optional data plane, not an Unreal renderer. Existing Unreal bridge is the only route to editor mutations after authorization. Keep both MCP servers separate until tool compatibility is verified; an orchestration skill can call both. Cloud inputs are neutral interchange assets or prompts, never entire `.uproject`, `.uasset`, `.umap`, auth files or Git metadata by default. UE remains local and owns authoritative assets.

## Job lifecycle
DRAFT → VALIDATED → QUEUED → TRANSFERRED → RUNNING → RESULT_READY → VERIFIED → IMPORT_PLANNED → APPROVED → IMPORTED → RECONCILED. Terminal FAILED/CANCELLED/EXPIRED; RETRY creates new attempt ID linked to original immutable job. No implicit progression on timeout. Manual transfer can record OPERATOR_CONFIRMATION; do not claim Colab status until receipt or explicit operator evidence. Single operator/worker per batch; no concurrent queue claims in starter. Future private Drive layout: `UCCB/jobs/<job_id>/<attempt>/input.zip`, `job.json`, `ready.json`; `results/<job_id>/<attempt>/result.zip`, `complete.json`. Copy to VM scratch before processing; write artifacts and hashes first, publish completion marker last, verify after sync. Do not assume atomic Drive rename. Use local SQLite ledger with transactions, a uniqueness constraint on job+attempt, and idempotent import based on verified result hash and actual package existence.

## Trust and resource controls
Use canonical paths under explicit roots, safe archive member allowlist, no symlinks, bounded compressed/uncompressed bytes, file counts, expansion ratios, dimensions, triangles and processing time. Validate contents and license, not just filename. SHA-256 detects corruption, not malicious provenance: bind expected job ID and job manifest hash; use authenticated private transport, operator-reviewed source. Only approved workers produce results. Stage before importing; sanitize filenames, never execute model output or text embedded in assets. Audit event timestamp UTC, actor, job, attempt, recipe, engine/project identity, status and error; redact tokens and private paths from exports. Local logs and pending work survive notebook loss. For production, cap concurrent jobs at one until benchmarks; define per-session time cap and explicit batch size; stop before balance depletion. Do not retry endlessly or silently fall back to paid infrastructure.

## Decisions
Manual upload/download is first transport, private Drive optional. Colab notebook is user operated, not a service endpoint. Python is initial local and cloud language; C++ is optional for native editor telemetry after API discovery. Preserve existing bridge as a separate dependency. No cloud viewport rendering in scope. The starter implements a subset of this design, not all states or safeguards.

# Repository guidance

## Scope and canonical architecture

- Treat `backend`, `app`, and `rag_providers/pipeline_rag` as the current product path.
- Treat `rag_providers/old-provider/agent_rag` and `rag_providers/old-provider/naive_rag` as archived implementations. Do not extend them unless a historical reproduction explicitly requires it.
- Removed experimental providers may be recovered from the macOS Trash snapshot documented in the latest task handoff; they are not part of the product path.
- Keep implementation claims in `README.md`, `DOCUMENTAZIONE.md`, and the thesis drafts (the working thesis is on Google Docs; reference PDFs and plans live in `TESI/`) aligned with the current code. Qualify experimental or unverified claims.
- `_old/` holds superseded material (old reports, benchmarks, screenshots, thesis drafts). Do not extend it; `rag_providers/old-provider` stays in place because the local Electron/VS Code launch uses `old-provider/agent_rag/.venv` to run `pipeline_rag`.
- Thesis work: `TESI/piano-lavoro.md` (plan and who does what), `TESI/tesi-evidenze-v3.md` (evidence log), `TESI/ricerca/` (literature research). Evaluation scripts are in `test/eval/` (run them with `test/eval/run.sh`).

## Scientific comparisons

- Pipeline comparisons must consume the same versioned ingestion/chunk artifact. Change one experimental variable at a time.
- Preserve exact generation context, retrieval scores, model revisions, prompts, corpus hash, and dataset hash for every benchmark run.
- Annotate retrieval golds with the stable chunk IDs exposed by `/projects/<id>/chunks`; report source/page metrics separately from chunk-level Recall@k and nDCG.
- Never report snapshot RSS as peak memory or a custom metric as official RAGAS without a clear qualifier.
- Keep local-only, web-enabled, and cloud-model results separate.

## Data and generated artifacts

- Do not commit virtual environments, model weights, runtime vector stores, Docling/RAGAnything outputs, uploaded private documents, or benchmark secrets.
- Use small, licensed fixtures for automated tests. Preserve user data and existing experiment outputs unless deletion is explicitly requested.
- Use project-relative identifiers in stored metadata; validate resolved paths before filesystem access.
- PDF ingestion is shared by all eight pipelines and uses Docling for layout, OCR, tables, reading order, figures, and coordinates. `PDF_PARSER=pdfium` is only the reproducible text/OCR baseline; query-time visual retrieval and VLM analysis remain specific to `selective_multimodal` and the final visual level of `escalation_cascade`.
- Docling ingestion applies a per-page text-quality gate: corrupted or missing PDF text layers are replaced by full-page `ita+eng` OCR only when the OCR quality score is materially better. Keep `ocr_quality.json` in the generated document artifacts for auditability.
- Vision inference is cloud-only through OpenAI with a per-request API key. Keep OCR, parsing, crops, and CLIP preselection local; send only adaptive top-k images, never persist the credential, and log provider/model/detail for every visual route. Do not reintroduce an Ollama/local VLM in the active provider.
- Treat screenshot/schermata wording (including close `screenshot` typos) as an explicit visual intent. When a meaningful query token matches a filename, focus visual candidates on that source before adaptive-k to avoid sending unrelated pages to the cloud.
- In the local Docker setup, `DOCUMENTS_DIR` must bind-mount the user's canonical document parent into `/documents`; avoid maintaining a second copied corpus. The file tree polls every five seconds and automatically prepares the union of artifacts required by all pipelines after a corpus change. There is no manual “Prepara confronto” action in the UI.

## Verification

- For Python changes, run syntax/tests relevant to the engine and backend, including `test/test_pipeline_core.py`.
- For frontend changes, run `npm run build` from `app/renderer`.
- For deployment changes, run `docker compose config --quiet`.
- For retrieval changes, run a retrieval-level evaluation before interpreting end-to-end answer scores.
- Keep the model selector capability-driven: expose only Ollama tags whose `/api/show` succeeds and includes the `completion` capability; do not hard-code retired cloud links into the UI.

## Frontend visual system

- The product uses one fixed midnight theme with saturated blue accents and bundled Bricolage Grotesque typography; the settings panel is reserved for runtime integrations such as API credentials, not theme selection.
- Use the shared SVG system in `app/renderer/src/components/UIIcon.jsx` for interface iconography. Do not use emoji as UI icons.
- Preserve the compact research-workspace hierarchy: navigation in the fixed left rail, pipeline controls in the command bar, and the evidence/chat workspace as the dominant surface.
- Show the destructive current-chat action as the final red command-bar icon only while a persisted conversation is open, and require confirmation before deletion.

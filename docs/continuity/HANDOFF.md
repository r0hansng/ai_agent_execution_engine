# HANDOFF — Rolling Session Snapshot

> Overwrite at end of every session/phase.

**Updated:** 2027-01-01 · **Phase:** 03 VERIFIED → starting 04 · **Branch:** `main`

## Completed (Phase 03)

- `app/llm/schemas.py`, `base.py`, `errors.py`, `openai_provider.py`, `fake_provider.py`.
- Engine control errors added to `core/exceptions.py`.
- `tests/unit/test_openai_provider.py` (15). Full suite **63 passed**.

## Verification

- `uv run ruff check . && ruff format --check .` clean; `uv run pytest` → 63 passed.
- OpenAI provider tested with injected stub `AsyncOpenAI` client; zero network. Error translation verified for rate-limit/timeout/connection/auth/5xx/context-length/bad-request.

## Exact next action — PHASE 04 (in order)

1. `app/tools/base.py`:
   - `ToolContext` Pydantic/frozen dataclass with `user_id: UUID`, `execution_id: UUID`, `upload_dir: Path` (read-only). NO session/request.
   - `ToolResult`? Plan uses dict return; define `ToolResult` TypedDict/dataclass `{ok: bool, output: dict, error: str|None}` OR tools return plain dict and exceptions signal errors. The orchestrator expects dict output. Define `BaseTool` ABC: class attrs `name: str`, `description: str`, `args_schema: type[BaseModel]` (with `model_config = ConfigDict(extra="forbid")` on each schema), `timeout_seconds: int = 10`, `retry_safe: bool = False`; abstract `async execute(self, arguments: BaseModel, context: ToolContext) -> dict[str, Any]`. Add helper `json_schema()` returning the OpenAI function schema and `parameters_schema()` = args_schema.model_json_schema().
2. `app/tools/registry.py`: `ToolRegistry` with `register` (duplicate `DuplicateToolError` — add to core/exceptions or tools/base), `get`, `list_tools`, `schemas_for(names)` → `[{"type":"function","function":{"name","description","parameters"}}]`, `public_metadata(tool)` → `ToolPublicMetadata` schema (Phase04 schema). Provide a process-wide `tool_registry` singleton and `build_default_registry()` registering the three tools.
3. Implementations:
   - `calculator.py`: `CalculatorArgs` with `operation: Literal[...]`, `a: float`, `b: float|None=None`; finite validation (`math.isfinite`), divide-by-zero error, exponent cap (e.g. abs exponent <= 100 and result finite), sqrt of negative rejected. Ops: add/subtract/multiply/divide/power/sqrt/percentage_change. `percentage_change` = `((new-old)/old)*100` with old != 0. Return `{"operation":..., "result":...}`. Raise `ToolExecutionError`/`ValueError` with safe message on invalid math.
   - `date_time.py`: `DateTimeArgs(timezone: str="UTC")`; validate via `zoneinfo.ZoneInfo` (catch ZoneInfoNotFoundError → safe error). Return `{timezone, iso_timestamp, date, time, unix?}`. Use `datetime.now(tz)`.
   - `text_file_reader.py`: args `filename: str` (min1 max255). Root = `context.upload_dir / str(context.user_id)`; resolve target = (root / filename).resolve(); ensure `target.is_relative_to(root.resolve())` (also reject absolute paths / `..` escape). Allowed suffixes `.txt/.md/.csv/.json`; if file missing → safe `ToolExecutionError("File not found.")`; if not a file → error; size <= settings.max_upload_file_bytes (check stat); read bytes, decode utf-8 (errors replace or strict→safe error); truncate to settings.max_tool_output_chars chars; return `{filename, content, truncated, bytes_read}`. Note upload_dir from context (executor passes settings.upload_dir_resolved).
4. `app/schemas/tool.py`: `ToolPublicMetadata` (`name, description, input_schema, timeout_seconds, retry_safe`), maybe `ToolListResponse`.
5. `app/services/tool_service.py`: list from registry (and/or DB). The API should return registered tools with schemas. Use the registry singleton as source of truth for executable metadata; optionally merge DB `is_enabled`. For v1, list registry tools and their schemas. `get_tool(name)` 404 via `ResourceNotFoundError`.
6. `app/api/routes/tools.py`: `GET /tools` (list), `GET /tools/{tool_name}` (detail incl input_schema). Auth required. Mount at `/api/v1`.
7. Startup sync in `main.py` lifespan: build/import default registry; upsert each tool's metadata into `tools` table (name unique): insert or update description/input_schema/is_enabled. Use a SHORT session (`async_session_factory`) and commit; never hold across anything. This makes Phase02 agent tool validation accept calculator/date_time/text_file_reader.
   - Put sync logic in `app/services/tool_service.py` as `sync_registry_to_db(session)` and call from lifespan with its own session.
8. Tests:
   - `tests/unit/test_tool_registry.py`: register/get/list/schemas_for shape, duplicate raises, unknown schema omitted/raises.
   - `tests/unit/test_tools.py`: calculator each op + divide zero + NaN/Inf + bad exponent + percentage; date_time default UTC + valid tz + invalid tz; text reader: write file under tmp upload dir/<user_id>/, read ok; traversal `../../etc/passwd` blocked; disallowed extension blocked; missing file error; truncation (set low max chars via monkeypatch/settings or create long file and pass context with a small limit? Tool reads settings.max_tool_output_chars; monkeypatch settings attr). Use `ToolContext(user_id=uuid4, execution_id=uuid4, upload_dir=tmp_path)`.
   - `tests/integration/test_tools_api.py`: after app startup? ASGITransport doesn't run lifespan. So call the sync function in a fixture (or the test) to populate `tools`, OR the tools API reads from registry directly (no DB needed) — then API tests don't need DB sync. But agent validation needs DB rows. For tools API tests, registry-backed endpoint works without lifespan. Add an integration fixture that runs `sync_registry_to_db` once per test? The truncate fixture clears tools; add autouse? Better: a `synced_tools` fixture that calls sync and is used by tools API + agent tests that need real tools. For Phase04 tools API test, just call endpoints (registry). Add one test that syncs to DB and confirms agent create with the three real tool names succeeds end-to-end.
9. Gate: ruff + full pytest (63 + new); commit `feat(phase-04): ...`; tag `phase-04`.

## Watchouts

- Tools must NEVER receive a DB session or Request; only `ToolContext`.
- No `eval`; calculator is explicit branching.
- Path containment: resolve both root and target; use `Path.is_relative_to`; reject symlink escape (resolve handles symlinks).
- Tool JSON schema for OpenAI: Pydantic `model_json_schema()` includes `title`/`$defs`; acceptable. Ensure `additionalProperties:false`? Pydantic extra=forbid yields `additionalProperties: false` in schema. Good.
- The registry `schemas_for` must return the wrapped `{type:function,function:{...}}` format the provider expects.
- Keep engine untouched in Phase04 (orchestrator is Phase05).
- Settings is a cached singleton; tests can `monkeypatch.setattr(settings, "max_tool_output_chars", n)` since tools import the same settings object (import `get_settings()` at module load → same cached instance).

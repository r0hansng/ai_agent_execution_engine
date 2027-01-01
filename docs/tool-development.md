# Tool Development Guide

Tools are the only way the agent affects the world in v1. Adding one requires
**no changes to `engine/orchestrator.py`** — the loop discovers tools through
the `ToolRegistry`.

## The contract

```python
# app/tools/base.py
class BaseTool(ABC):
    name: ClassVar[str]
    description: ClassVar[str]
    args_schema: ClassVar[type[BaseModel]]
    timeout_seconds: ClassVar[int] = 10
    retry_safe: ClassVar[bool] = False

    @abstractmethod
    async def execute(self, arguments: BaseModel, context: ToolContext) -> dict: ...
```

`ToolContext` is a frozen dataclass with only:

- `user_id: UUID`
- `execution_id: UUID`
- `upload_dir: Path`

**Never** pass a database session, request object, or settings object into a
tool. Tools return JSON-serializable dicts; raise
`app.core.exceptions.ToolExecutionError` with a safe message for expected
failures.

Argument schemas must set `model_config = ConfigDict(extra="forbid")` so
unexpected keys are rejected before execution.

## Tutorial: add a `word_count` tool (Demo B)

### 1. Create the implementation

`backend/app/tools/implementations/word_count.py`:

```python
from pydantic import BaseModel, ConfigDict, Field
from ...core.exceptions import ToolExecutionError
from ..base import BaseTool, ToolContext


class WordCountArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=20_000)


class WordCountTool(BaseTool):
    name = "word_count"
    description = "Count words and characters in the provided text."
    args_schema = WordCountArgs
    timeout_seconds = 5
    retry_safe = True

    async def execute(self, arguments: WordCountArgs, context: ToolContext) -> dict:
        words = arguments.text.split()
        return {
            "words": len(words),
            "characters": len(arguments.text),
        }
```

### 2. Register it

In `backend/app/tools/registry.py`, import and register it in
`build_default_registry()`:

```python
from .implementations.word_count import WordCountTool

def build_default_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(CalculatorTool())
    registry.register(DateTimeTool())
    registry.register(TextFileReaderTool())
    registry.register(WordCountTool())   # ← new
    return registry
```

### 3. Sync metadata

The application lifespan upserts registry metadata into the `tools` table on
startup. For a running dev server, just restart it; or run:

```bash
cd backend && uv run python -m app.scripts.seed_demo
```

`GET /api/v1/tools` now includes `word_count` with its JSON Schema, and the
agent edit form shows a `word_count` checkbox. Enable it for an agent and the
model can call it.

### 4. Add a unit test

`backend/tests/unit/test_word_count.py`:

```python
from uuid import uuid4
from pathlib import Path
from app.tools.base import ToolContext
from app.tools.implementations.word_count import WordCountTool, WordCountArgs

async def test_word_count():
    tool = WordCountTool()
    ctx = ToolContext(user_id=uuid4(), execution_id=uuid4(), upload_dir=Path("/tmp"))
    result = await tool.execute(WordCountArgs(text="hello world"), ctx)
    assert result == {"words": 2, "characters": 11}
```

Run `uv run pytest tests/unit/test_word_count.py`.

## Safety rules

- **No `eval()` / `exec()` / shell calls.** Implement arithmetic with explicit
  operations (see `calculator.py`).
- **Filesystem access must stay inside** `context.upload_dir / str(user_id)`:
  resolve the target and verify `resolved.is_relative_to(user_root.resolve())`
  (see `text_file_reader.py`).
- Validate all inputs in the Pydantic schema; keep error messages free of
  secrets, paths outside the sandbox, or stack traces.
- Mark `retry_safe=True` only for deterministic, read-only tools.
- Keep outputs small; the orchestrator bounds and redacts previews, but tools
  should still avoid returning huge payloads.

## How schemas reach the model

`ToolRegistry.schemas_for(names)` emits the OpenAI function format:

```json
{
  "type": "function",
  "function": {
    "name": "word_count",
    "description": "Count words and characters ...",
    "parameters": { "...JSON Schema from args_schema..." }
  }
}
```

The orchestrator passes these to the LLM and validates each returned call with
`guardrails/tool_policy.py` before invoking `execute`.

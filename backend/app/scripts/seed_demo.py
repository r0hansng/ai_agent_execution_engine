"""Idempotent demo seed: user + Research Assistant agent + sample file.

Run from ``backend/``::

    uv run python -m app.scripts.seed_demo

Safe to run repeatedly: the demo user, agent, and sample file are reused
rather than duplicated.
"""

from __future__ import annotations

import asyncio

from sqlalchemy import select

from ..api.deps import async_session_factory
from ..core.config import get_settings
from ..core.security import hash_password
from ..models.agent import Agent, AgentTool
from ..models.user import User
from ..repositories.tool_repo import ToolRepository
from ..services.tool_service import ToolService

DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "DemoPass123!"
AGENT_NAME = "Research Assistant"
AGENT_DESCRIPTION = (
    "A deterministic research helper with calculator, date/time, and sandboxed text-file tools."
)
AGENT_SYSTEM_PROMPT = (
    "You are the Research Assistant. Use the available tools whenever a "
    "calculation, date/time, or file lookup is needed; never invent tool "
    "results. For percentage change use the calculator with the original "
    "value as a and the new value as b. After receiving a tool result, "
    "summarize it clearly and concisely for the user."
)
ENABLED_TOOLS = ["calculator", "date_time", "text_file_reader"]

SAMPLE_FILE = """Research Notes — Sample Dataset
================================

Quarterly active users (thousands):
- January: 80
- February: 100
- March: 124

Reference values:
- Baseline metric: 80
- Updated metric: 100
- Target metric: 120

Use the calculator for percentage changes and arithmetic. This file can be
read with the text_file_reader tool as "sample.txt".
"""


async def seed() -> None:
    settings = get_settings()

    # 1) Ensure tool metadata exists (same sync as application lifespan).
    async with async_session_factory() as session:
        tool_count = await ToolService(session).sync_registry_to_db()
    print(f"[seed] tool metadata synced ({tool_count} tools)")

    # 2) Demo user.
    async with async_session_factory() as session:
        result = await session.execute(select(User).where(User.email == DEMO_EMAIL))
        user = result.scalar_one_or_none()
        if user is None:
            user = User(email=DEMO_EMAIL, password_hash=hash_password(DEMO_PASSWORD))
            session.add(user)
            await session.commit()
            await session.refresh(user)
            print(f"[seed] created user {DEMO_EMAIL} ({user.id})")
        else:
            print(f"[seed] reused user {DEMO_EMAIL} ({user.id})")

        # 3) Research Assistant agent (idempotent by name + owner).
        agent_result = await session.execute(
            select(Agent).where(Agent.user_id == user.id, Agent.name == AGENT_NAME)
        )
        agent = agent_result.scalar_one_or_none()

        if agent is None:
            agent = Agent(
                user_id=user.id,
                name=AGENT_NAME,
                description=AGENT_DESCRIPTION,
                system_prompt=AGENT_SYSTEM_PROMPT,
                model=settings.openai_default_model,
                max_iterations=8,
                timeout_seconds=90,
                token_budget=None,
                is_enabled=True,
            )
            session.add(agent)
            await session.flush()

            tools = await ToolRepository(session).get_by_names(ENABLED_TOOLS)
            found = {tool.name: tool for tool in tools}
            for tool_name in ENABLED_TOOLS:
                tool = found.get(tool_name)
                if tool is not None:
                    session.add(AgentTool(agent_id=agent.id, tool_id=tool.id))
            await session.commit()
            print(f"[seed] created agent '{AGENT_NAME}' ({agent.id})")
        else:
            print(f"[seed] reused agent '{AGENT_NAME}' ({agent.id})")

        user_id = user.id

    # 4) Deterministic sample file in the user's sandbox folder.
    user_dir = settings.upload_dir_resolved / str(user_id)
    user_dir.mkdir(parents=True, exist_ok=True)
    sample_path = user_dir / "sample.txt"
    if not sample_path.exists():
        sample_path.write_text(SAMPLE_FILE, encoding="utf-8")
        print(f"[seed] wrote sample file {sample_path}")
    else:
        print(f"[seed] sample file already present ({sample_path})")

    print("[seed] done.")
    print(f"[seed] login: {DEMO_EMAIL} / {DEMO_PASSWORD}")


if __name__ == "__main__":
    asyncio.run(seed())

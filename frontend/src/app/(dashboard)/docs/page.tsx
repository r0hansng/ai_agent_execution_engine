"use client";

import { Card, PageHeader } from "@/components/ui";
import { API_BASE_URL } from "@/lib/api-client";

const SWAGGER_URL = API_BASE_URL.replace("/api/v1", "/docs");
const HEALTH_URL = API_BASE_URL.replace("/api/v1", "/health/ready");

const STEPS = [
  {
    title: "1. Create an agent",
    body: "Go to Agents → New agent. Set a system prompt, choose a model and limits, and enable tools such as calculator, date_time, or text_file_reader.",
  },
  {
    title: "2. Run a task",
    body: "Open Run Agent, pick the agent, and submit a task. The engine runs a bounded loop: LLM call → validation → permission check → tool execution → result → repeat.",
  },
  {
    title: "3. Inspect the trace",
    body: "Open the execution to see metrics, the final answer, and an ordered timeline of every LLM call, tool call, guardrail block, retry, and error with redacted JSON previews.",
  },
  {
    title: "4. Review history",
    body: "The Dashboard shows real aggregates and recent runs. Executions lets you filter by status or agent and paginate through history.",
  },
];

export default function DocsPage() {
  return (
    <div className="max-w-3xl space-y-6">
      <PageHeader title="Docs" description="How the console and the execution engine fit together." />

      <div className="grid gap-4 sm:grid-cols-2">
        <a href={SWAGGER_URL} target="_blank" rel="noreferrer" className="block">
          <Card className="h-full p-5 transition-colors hover:border-black">
            <h2 className="text-sm font-semibold text-black">Interactive API docs ↗</h2>
            <p className="mt-1 text-sm text-neutral-600">
              OpenAPI / Swagger UI for every endpoint and schema.
            </p>
            <p className="mt-2 break-all font-mono text-[11px] text-neutral-500">{SWAGGER_URL}</p>
          </Card>
        </a>
        <a href={HEALTH_URL} target="_blank" rel="noreferrer" className="block">
          <Card className="h-full p-5 transition-colors hover:border-black">
            <h2 className="text-sm font-semibold text-black">Health endpoint ↗</h2>
            <p className="mt-1 text-sm text-neutral-600">
              Readiness probe that verifies database connectivity.
            </p>
            <p className="mt-2 break-all font-mono text-[11px] text-neutral-500">{HEALTH_URL}</p>
          </Card>
        </a>
      </div>

      <Card className="divide-y divide-slate-100">
        {STEPS.map((step) => (
          <div key={step.title} className="p-5">
            <h2 className="text-sm font-semibold text-slate-900">{step.title}</h2>
            <p className="mt-1 text-sm leading-relaxed text-slate-600">{step.body}</p>
          </div>
        ))}
      </Card>

      <Card className="p-5">
        <h2 className="text-sm font-semibold text-slate-900">Safety model</h2>
        <ul className="mt-2 list-disc space-y-1.5 pl-5 text-sm leading-relaxed text-slate-600">
          <li>No agent frameworks — the loop is plain, readable Python in <code>engine/orchestrator.py</code>.</li>
          <li>Every user-owned query is scoped by user; missing or foreign resources return 404.</li>
          <li>Tools never receive a database session; the file tool is sandboxed per user.</li>
          <li>Secrets and stack traces are redacted from traces and API responses.</li>
          <li>All automated tests run offline against the deterministic FakeLLMProvider.</li>
        </ul>
        <p className="mt-3 text-xs text-slate-400">
          Backend base URL: <span className="font-mono">{API_BASE_URL}</span>
        </p>
      </Card>
    </div>
  );
}

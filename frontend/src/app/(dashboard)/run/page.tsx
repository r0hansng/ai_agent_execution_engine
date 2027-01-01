"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { ApiError, api } from "@/lib/api-client";
import { useApi } from "@/lib/use-api";
import { formatDuration, formatNumber } from "@/lib/format";
import type { Agent, Execution, Paginated } from "@/lib/types";
import {
  Alert,
  Badge,
  Button,
  Card,
  EmptyState,
  PageHeader,
  Spinner,
  StatusBadge,
  TextArea,
} from "@/components/ui";

const SUGGESTED_TASK =
  "What was the percentage increase from 80 to 100? Use the calculator.";

export default function RunAgentPage() {
  const { data, loading: agentsLoading } = useApi<Paginated<Agent>>(
    "/agents?page=1&page_size=100",
  );
  const agents = useMemo(() => data?.items ?? [], [data]);

  const [agentId, setAgentId] = useState<string>("");
  const [task, setTask] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<Execution | null>(null);

  useEffect(() => {
    if (!agentId && agents.length > 0) {
      const enabled = agents.find((a) => a.is_enabled) ?? agents[0];
      setAgentId(enabled.id);
    }
  }, [agents, agentId]);

  const selectedAgent = agents.find((a) => a.id === agentId) ?? null;

  async function handleRun(event: React.FormEvent) {
    event.preventDefault();
    if (!agentId || !task.trim()) return;
    setSubmitting(true);
    setError(null);
    setResult(null);
    try {
      const execution = await api.post<Execution>("/executions", {
        agent_id: agentId,
        task: task.trim(),
      });
      setResult(execution);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Execution failed to start.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="max-w-3xl">
      <PageHeader
        title="Run agent"
        description="Submit a task. The engine runs a bounded LLM ↔ tool loop and records every step."
      />

      {agentsLoading && (
        <div className="flex justify-center py-20">
          <Spinner />
        </div>
      )}

      {!agentsLoading && agents.length === 0 && (
        <Card>
          <EmptyState
            title="Create an agent first"
            description="You need at least one agent with tools enabled before you can run a task."
            action={
              <Link href="/agents/new">
                <Button>Create agent</Button>
              </Link>
            }
          />
        </Card>
      )}

      {!agentsLoading && agents.length > 0 && (
        <form onSubmit={handleRun} className="space-y-5">
          <Card className="space-y-4 p-5">
            <div className="space-y-1.5">
              <label htmlFor="agent" className="block text-sm font-medium text-slate-700">
                Agent
              </label>
              <select
                id="agent"
                value={agentId}
                onChange={(e) => setAgentId(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm shadow-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-100"
              >
                {agents.map((agent) => (
                  <option key={agent.id} value={agent.id} disabled={!agent.is_enabled}>
                    {agent.name}
                    {!agent.is_enabled ? " (disabled)" : ""}
                  </option>
                ))}
              </select>
              {selectedAgent && (
                <div className="flex flex-wrap items-center gap-1.5 pt-1">
                  <Badge className="font-mono text-[11px]">{selectedAgent.model}</Badge>
                  {selectedAgent.enabled_tools.map((tool) => (
                    <Badge key={tool} className="font-mono text-[11px]">
                      {tool}
                    </Badge>
                  ))}
                  <span className="text-[11px] text-slate-400">
                    max {selectedAgent.max_iterations} iterations · {selectedAgent.timeout_seconds}s timeout
                  </span>
                </div>
              )}
            </div>

            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <label htmlFor="task" className="block text-sm font-medium text-slate-700">
                  Task
                </label>
                <button
                  type="button"
                  onClick={() => setTask(SUGGESTED_TASK)}
                  className="text-xs font-medium text-indigo-600 hover:text-indigo-500"
                >
                  Use example: 80 → 100
                </button>
              </div>
              <TextArea
                id="task"
                value={task}
                onChange={(e) => setTask(e.target.value)}
                placeholder="Describe the task for the agent…"
                className="min-h-[140px]"
                required
              />
            </div>

            {error && <Alert>{error}</Alert>}

            <div className="flex items-center gap-3">
              <Button type="submit" loading={submitting} disabled={!task.trim() || !agentId}>
                {submitting ? "Running…" : "Run task"}
              </Button>
              {submitting && (
                <span className="flex items-center gap-2 text-sm text-slate-500">
                  <Spinner className="h-4 w-4" /> The agent may call tools and iterate…
                </span>
              )}
            </div>
          </Card>
        </form>
      )}

      {result && (
        <Card className="mt-6 animate-fade-in">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
            <div className="flex items-center gap-3">
              <h2 className="text-sm font-semibold text-slate-900">Result</h2>
              <StatusBadge status={result.status} />
            </div>
            <Link
              href={`/executions/${result.id}`}
              className="text-sm font-medium text-indigo-600 hover:text-indigo-500"
            >
              View trace timeline →
            </Link>
          </div>

          <div className="space-y-4 p-5">
            {result.final_output ? (
              <div className="whitespace-pre-wrap rounded-lg bg-slate-50 p-4 text-sm leading-relaxed text-slate-800 ring-1 ring-slate-200">
                {result.final_output}
              </div>
            ) : (
              <Alert tone="error">
                {result.error_message ?? "The run did not produce a final answer."}
                {result.error_code ? ` (${result.error_code})` : ""}
              </Alert>
            )}

            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <Metric label="Duration" value={formatDuration(result.duration_ms)} />
              <Metric label="LLM calls" value={formatNumber(result.llm_call_count)} />
              <Metric label="Tool calls" value={formatNumber(result.tool_call_count)} />
              <Metric
                label="Tokens"
                value={
                  result.usage.total_tokens === null
                    ? "n/a"
                    : formatNumber(result.usage.total_tokens)
                }
              />
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-slate-200 px-3 py-2">
      <p className="text-[11px] font-medium uppercase tracking-wide text-slate-400">{label}</p>
      <p className="mt-0.5 text-sm font-semibold tabular-nums text-slate-800">{value}</p>
    </div>
  );
}

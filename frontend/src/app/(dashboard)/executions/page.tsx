"use client";

import Link from "next/link";
import { useState } from "react";
import { buildQuery } from "@/lib/api-client";
import { useApi } from "@/lib/use-api";
import { formatDateTime, formatDuration, truncate } from "@/lib/format";
import type { Agent, Execution, Paginated } from "@/lib/types";
import {
  Button,
  Card,
  EmptyState,
  PageHeader,
  Select,
  Spinner,
  StatusBadge,
} from "@/components/ui";

const PAGE_SIZE = 10;
const STATUS_OPTIONS = ["completed", "failed", "timed_out", "running", "queued", "cancelled"];

export default function ExecutionsPage() {
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState("");
  const [agentId, setAgentId] = useState("");

  const query = buildQuery({
    page,
    page_size: PAGE_SIZE,
    status: status || undefined,
    agent_id: agentId || undefined,
  });
  const { data, loading, error, reload } = useApi<Paginated<Execution>>(`/executions${query}`);
  const { data: agentsData } = useApi<Paginated<Agent>>("/agents?page=1&page_size=100");
  const agents = agentsData?.items ?? [];
  const totalPages = data?.meta.total_pages ?? 1;

  function resetPage() {
    setPage(1);
  }

  return (
    <div>
      <PageHeader title="Executions" description="Every run, its status, token usage, and timing." />

      <Card className="mb-4 p-4">
        <div className="grid gap-3 sm:grid-cols-[1fr_1fr_auto]">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-500">Status</label>
            <Select
              value={status}
              onChange={(e) => {
                setStatus(e.target.value);
                resetPage();
              }}
            >
              <option value="">All statuses</option>
              {STATUS_OPTIONS.map((s) => (
                <option key={s} value={s}>
                  {s.replace(/_/g, " ")}
                </option>
              ))}
            </Select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-500">Agent</label>
            <Select
              value={agentId}
              onChange={(e) => {
                setAgentId(e.target.value);
                resetPage();
              }}
            >
              <option value="">All agents</option>
              {agents.map((agent) => (
                <option key={agent.id} value={agent.id}>
                  {agent.name}
                </option>
              ))}
            </Select>
          </div>
          <div className="flex items-end">
            <Button variant="secondary" onClick={reload}>
              Refresh
            </Button>
          </div>
        </div>
      </Card>

      <Card>
        {loading && (
          <div className="flex justify-center py-20">
            <Spinner />
          </div>
        )}

        {error && (
          <div className="p-5 text-sm text-red-600">
            {error.message}{" "}
            <button onClick={reload} className="font-medium underline">
              Retry
            </button>
          </div>
        )}

        {data && data.items.length === 0 && (
          <EmptyState
            title="No executions found"
            description="Run an agent to see its execution history and trace."
            action={
              <Link href="/run">
                <Button>Run agent</Button>
              </Link>
            }
          />
        )}

        {data && data.items.length > 0 && (
          <>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[820px] text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-100 text-xs uppercase tracking-wide text-slate-400">
                    <th className="px-5 py-3 font-medium">Task</th>
                    <th className="px-3 py-3 font-medium">Agent</th>
                    <th className="px-3 py-3 font-medium">Status</th>
                    <th className="px-3 py-3 font-medium">Tokens</th>
                    <th className="px-3 py-3 font-medium">Duration</th>
                    <th className="px-5 py-3 font-medium">Created</th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((execution) => (
                    <tr key={execution.id} className="border-b border-slate-50 last:border-0 hover:bg-slate-50/70">
                      <td className="px-5 py-3.5">
                        <Link
                          href={`/executions/${execution.id}`}
                          className="font-medium text-slate-800 hover:text-indigo-600"
                        >
                          {truncate(execution.task, 72)}
                        </Link>
                      </td>
                      <td className="px-3 py-3.5 text-slate-500">
                        {execution.agent_name_snapshot}
                      </td>
                      <td className="px-3 py-3.5">
                        <StatusBadge status={execution.status} />
                      </td>
                      <td className="px-3 py-3.5 tabular-nums text-slate-500">
                        {execution.usage.total_tokens ?? "—"}
                      </td>
                      <td className="px-3 py-3.5 tabular-nums text-slate-500">
                        {formatDuration(execution.duration_ms)}
                      </td>
                      <td className="px-5 py-3.5 whitespace-nowrap text-xs text-slate-400">
                        {formatDateTime(execution.created_at)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="flex items-center justify-between border-t border-slate-100 px-5 py-3 text-sm text-slate-500">
              <span>
                {data.meta.total} run{data.meta.total === 1 ? "" : "s"}
              </span>
              <div className="flex items-center gap-2">
                <Button
                  variant="secondary"
                  className="px-2.5 py-1.5 text-xs"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                >
                  Previous
                </Button>
                <span className="tabular-nums">
                  {page} / {totalPages}
                </span>
                <Button
                  variant="secondary"
                  className="px-2.5 py-1.5 text-xs"
                  disabled={page >= totalPages}
                  onClick={() => setPage((p) => p + 1)}
                >
                  Next
                </Button>
              </div>
            </div>
          </>
        )}
      </Card>
    </div>
  );
}

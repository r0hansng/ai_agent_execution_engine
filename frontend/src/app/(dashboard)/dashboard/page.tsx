"use client";

import Link from "next/link";
import { useApi } from "@/lib/use-api";
import { formatDateTime, formatDuration, truncate } from "@/lib/format";
import type { DashboardSummary } from "@/lib/types";
import {
  Alert,
  Button,
  Card,
  EmptyState,
  PageHeader,
  Spinner,
  StatusBadge,
} from "@/components/ui";

function StatCard({ label, value, accent }: { label: string; value: number; accent?: string }) {
  return (
    <Card className="px-5 py-4">
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
      <p className={`mt-1 text-2xl font-semibold tabular-nums ${accent ?? "text-slate-900"}`}>
        {value}
      </p>
    </Card>
  );
}

export default function DashboardPage() {
  const { data, loading, error, reload } = useApi<DashboardSummary>("/dashboard/summary");

  return (
    <div>
      <PageHeader
        title="Dashboard"
        description="Real-time overview of your agents and executions."
        action={
          <Link href="/run">
            <Button>Run an agent</Button>
          </Link>
        }
      />

      {loading && (
        <div className="flex justify-center py-20">
          <Spinner />
        </div>
      )}

      {error && (
        <Alert>
          <div className="flex items-center justify-between gap-3">
            <span>{error.message}</span>
            <Button variant="secondary" onClick={reload}>
              Retry
            </Button>
          </div>
        </Alert>
      )}

      {data && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
            <StatCard label="Total runs" value={data.total_executions} />
            <StatCard label="Completed" value={data.completed_executions} accent="text-emerald-600" />
            <StatCard label="Failed" value={data.failed_executions} accent="text-red-600" />
            <StatCard label="Timed out" value={data.timed_out_executions} accent="text-amber-600" />
            <StatCard label="Agents" value={data.agent_count} accent="text-indigo-600" />
          </div>

          <Card>
            <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
              <h2 className="text-sm font-semibold text-slate-900">Recent executions</h2>
              <Link href="/executions" className="text-sm font-medium text-indigo-600 hover:text-indigo-500">
                View all
              </Link>
            </div>

            {data.recent_executions.length === 0 ? (
              <EmptyState
                title="No executions yet"
                description="Create an agent and run your first task to see traces, token usage, and results here."
                action={
                  <div className="flex gap-2">
                    <Link href="/agents/new">
                      <Button variant="secondary">Create agent</Button>
                    </Link>
                    <Link href="/run">
                      <Button>Run agent</Button>
                    </Link>
                  </div>
                }
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[640px] text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-100 text-xs uppercase tracking-wide text-slate-400">
                      <th className="px-5 py-2.5 font-medium">Task</th>
                      <th className="px-3 py-2.5 font-medium">Agent</th>
                      <th className="px-3 py-2.5 font-medium">Status</th>
                      <th className="px-3 py-2.5 font-medium">Duration</th>
                      <th className="px-5 py-2.5 font-medium">When</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.recent_executions.map((execution) => (
                      <tr
                        key={execution.id}
                        className="border-b border-slate-50 transition-colors last:border-0 hover:bg-slate-50/70"
                      >
                        <td className="px-5 py-3">
                          <Link
                            href={`/executions/${execution.id}`}
                            className="font-medium text-slate-800 hover:text-indigo-600"
                          >
                            {truncate(execution.task, 64)}
                          </Link>
                        </td>
                        <td className="px-3 py-3 text-slate-500">
                          {execution.agent_name_snapshot}
                        </td>
                        <td className="px-3 py-3">
                          <StatusBadge status={execution.status} />
                        </td>
                        <td className="px-3 py-3 tabular-nums text-slate-500">
                          {formatDuration(execution.duration_ms)}
                        </td>
                        <td className="px-5 py-3 whitespace-nowrap text-slate-400">
                          {formatDateTime(execution.created_at)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}

"use client";

import Link from "next/link";
import { useState } from "react";
import { ApiError, api, buildQuery } from "@/lib/api-client";
import { useApi } from "@/lib/use-api";
import { formatDateTime } from "@/lib/format";
import type { Agent, Paginated } from "@/lib/types";
import {
  Alert,
  Badge,
  Button,
  Card,
  EmptyState,
  PageHeader,
  Spinner,
  StatusBadge,
} from "@/components/ui";

const PAGE_SIZE = 10;

export default function AgentsPage() {
  const [page, setPage] = useState(1);
  const query = buildQuery({ page, page_size: PAGE_SIZE });
  const { data, loading, error, reload } = useApi<Paginated<Agent>>(`/agents${query}`);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  async function handleDelete(agent: Agent) {
    if (!window.confirm(`Delete agent "${agent.name}"? Past executions keep their name snapshot.`)) {
      return;
    }
    setActionError(null);
    setDeletingId(agent.id);
    try {
      await api.delete(`/agents/${agent.id}`);
      reload();
    } catch (err) {
      setActionError(err instanceof ApiError ? err.message : "Failed to delete agent.");
    } finally {
      setDeletingId(null);
    }
  }

  const totalPages = data?.meta.total_pages ?? 1;

  return (
    <div>
      <PageHeader
        title="Agents"
        description="Configure instructions, model, limits, and allowed tools."
        action={
          <Link href="/agents/new">
            <Button>New agent</Button>
          </Link>
        }
      />

      {actionError && (
        <div className="mb-4">
          <Alert>{actionError}</Alert>
        </div>
      )}

      <Card>
        {loading && (
          <div className="flex justify-center py-20">
            <Spinner />
          </div>
        )}

        {error && (
          <div className="p-5">
            <Alert>
              <div className="flex items-center justify-between gap-3">
                <span>{error.message}</span>
                <Button variant="secondary" onClick={reload}>
                  Retry
                </Button>
              </div>
            </Alert>
          </div>
        )}

        {data && data.items.length === 0 && (
          <EmptyState
            title="No agents yet"
            description="Create your first agent and enable the safe built-in tools to run multi-step tasks."
            action={
              <Link href="/agents/new">
                <Button>Create agent</Button>
              </Link>
            }
          />
        )}

        {data && data.items.length > 0 && (
          <>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[760px] text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-100 text-xs uppercase tracking-wide text-slate-400">
                    <th className="px-5 py-3 font-medium">Name</th>
                    <th className="px-3 py-3 font-medium">Tools</th>
                    <th className="px-3 py-3 font-medium">Model</th>
                    <th className="px-3 py-3 font-medium">Status</th>
                    <th className="px-3 py-3 font-medium">Updated</th>
                    <th className="px-5 py-3 text-right font-medium">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((agent) => (
                    <tr key={agent.id} className="border-b border-slate-50 last:border-0 hover:bg-slate-50/70">
                      <td className="px-5 py-3.5">
                        <Link
                          href={`/agents/${agent.id}`}
                          className="font-medium text-slate-900 hover:text-indigo-600"
                        >
                          {agent.name}
                        </Link>
                        {agent.description && (
                          <p className="mt-0.5 max-w-[280px] truncate text-xs text-slate-500">
                            {agent.description}
                          </p>
                        )}
                      </td>
                      <td className="px-3 py-3.5">
                        <div className="flex max-w-[220px] flex-wrap gap-1">
                          {agent.enabled_tools.length === 0 && (
                            <span className="text-xs text-slate-400">none</span>
                          )}
                          {agent.enabled_tools.map((tool) => (
                            <Badge key={tool} className="font-mono text-[11px]">
                              {tool}
                            </Badge>
                          ))}
                        </div>
                      </td>
                      <td className="px-3 py-3.5 font-mono text-xs text-slate-600">{agent.model}</td>
                      <td className="px-3 py-3.5">
                        <StatusBadge status={agent.is_enabled ? "completed" : "cancelled"} />
                      </td>
                      <td className="px-3 py-3.5 whitespace-nowrap text-xs text-slate-400">
                        {formatDateTime(agent.updated_at)}
                      </td>
                      <td className="px-5 py-3.5">
                        <div className="flex justify-end gap-2">
                          <Link href={`/agents/${agent.id}`}>
                            <Button variant="secondary" className="px-2.5 py-1.5 text-xs">
                              Edit
                            </Button>
                          </Link>
                          <Button
                            variant="ghost"
                            className="px-2.5 py-1.5 text-xs text-red-600 hover:bg-red-50"
                            loading={deletingId === agent.id}
                            onClick={() => void handleDelete(agent)}
                          >
                            Delete
                          </Button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="flex items-center justify-between border-t border-slate-100 px-5 py-3 text-sm text-slate-500">
              <span>
                {data.meta.total} agent{data.meta.total === 1 ? "" : "s"}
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

"use client";

import { use } from "react";
import Link from "next/link";
import { useApi } from "@/lib/use-api";
import { formatDateTime, formatDuration, formatNumber } from "@/lib/format";
import type { Execution, ExecutionStep } from "@/lib/types";
import { ExecutionTimeline } from "@/components/ExecutionTimeline";
import {
  Alert,
  Button,
  Card,
  PageHeader,
  Spinner,
  StatusBadge,
} from "@/components/ui";

function Metric({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white px-3.5 py-2.5">
      <p className="text-[11px] font-medium uppercase tracking-wide text-slate-400">{label}</p>
      <p className="mt-0.5 text-sm font-semibold tabular-nums text-slate-800">{value}</p>
    </div>
  );
}

export default function ExecutionDetailPage({
  params,
}: {
  params: Promise<{ executionId: string }>;
}) {
  const { executionId } = use(params);
  const executionQuery = useApi<Execution>(`/executions/${executionId}`);
  const stepsQuery = useApi<ExecutionStep[]>(`/executions/${executionId}/steps`);

  const execution = executionQuery.data;

  return (
    <div>
      <PageHeader
        title="Execution detail"
        description={execution ? `${execution.agent_name_snapshot} · ${formatDateTime(execution.created_at)}` : undefined}
        action={
          <Link href="/executions">
            <Button variant="secondary">Back to executions</Button>
          </Link>
        }
      />

      {(executionQuery.loading || stepsQuery.loading) && (
        <div className="flex justify-center py-20">
          <Spinner />
        </div>
      )}

      {executionQuery.error && (
        <Alert>
          <div className="flex items-center justify-between gap-3">
            <span>{executionQuery.error.message}</span>
            <Link href="/executions">
              <Button variant="secondary">Back</Button>
            </Link>
          </div>
        </Alert>
      )}

      {execution && (
        <div className="space-y-6">
          <Card className="p-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0">
                <p className="text-xs font-medium uppercase tracking-wide text-slate-400">Task</p>
                <p className="mt-1 whitespace-pre-wrap text-sm text-slate-800">{execution.task}</p>
              </div>
              <StatusBadge status={execution.status} />
            </div>

            <div className="mt-4 grid grid-cols-2 gap-2.5 sm:grid-cols-4 lg:grid-cols-7">
              <Metric label="Duration" value={formatDuration(execution.duration_ms)} />
              <Metric label="Iterations" value={formatNumber(execution.iteration_count)} />
              <Metric label="LLM calls" value={formatNumber(execution.llm_call_count)} />
              <Metric label="Tool calls" value={formatNumber(execution.tool_call_count)} />
              <Metric label="Input tok" value={formatNumber(execution.input_tokens)} />
              <Metric label="Output tok" value={formatNumber(execution.output_tokens)} />
              <Metric label="Total tok" value={formatNumber(execution.usage.total_tokens)} />
            </div>
          </Card>

          {execution.error_message && (
            <Alert tone="error">
              <span className="font-mono text-xs font-semibold">{execution.error_code}: </span>
              {execution.error_message}
            </Alert>
          )}

          <Card className="p-5">
            <h2 className="mb-2 text-sm font-semibold text-slate-900">Final output</h2>
            {execution.final_output ? (
              <div className="whitespace-pre-wrap rounded-lg bg-slate-50 p-4 text-sm leading-relaxed text-slate-800 ring-1 ring-slate-200">
                {execution.final_output}
              </div>
            ) : (
              <p className="text-sm text-slate-500">No final output was recorded.</p>
            )}
          </Card>

          <div>
            <h2 className="mb-4 text-sm font-semibold text-slate-900">
              Trace timeline
              <span className="ml-2 text-xs font-normal text-slate-400">
                {stepsQuery.data?.length ?? 0} ordered steps
              </span>
            </h2>
            {stepsQuery.error ? (
              <Alert>{stepsQuery.error.message}</Alert>
            ) : stepsQuery.data ? (
              <ExecutionTimeline steps={stepsQuery.data} />
            ) : (
              <div className="flex justify-center py-10">
                <Spinner />
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

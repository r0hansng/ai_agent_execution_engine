"use client";

import type { ExecutionStep, StepPreview } from "@/lib/types";
import { formatDuration } from "@/lib/format";
import { Badge, Card, StatusBadge, cn } from "@/components/ui";

const STEP_META: Record<string, { label: string; dot: string }> = {
  llm_call: { label: "LLM call", dot: "bg-indigo-500" },
  tool_call: { label: "Tool call", dot: "bg-emerald-500" },
  tool_error: { label: "Tool error", dot: "bg-red-500" },
  final_response: { label: "Final response", dot: "bg-emerald-600" },
  guardrail_block: { label: "Guardrail block", dot: "bg-amber-500" },
  retry: { label: "Retry", dot: "bg-violet-500" },
};

function PreviewBlock({ title, preview }: { title: string; preview: StepPreview }) {
  return (
    <details className="mt-2 group">
      <summary className="cursor-pointer select-none text-xs font-medium text-slate-500 transition-colors hover:text-slate-900">
        {title}
        {preview.truncated ? " · truncated" : ""}
      </summary>
      <pre className="mt-1.5 max-h-72 overflow-auto whitespace-pre-wrap break-words rounded-lg bg-slate-950/[0.04] p-3 font-mono text-[11px] leading-relaxed text-slate-800 ring-1 ring-slate-200">
        {preview.preview}
      </pre>
    </details>
  );
}

export function ExecutionTimeline({ steps }: { steps: ExecutionStep[] }) {
  if (steps.length === 0) {
    return (
      <Card className="p-6 text-center text-sm text-slate-500">
        No trace steps were recorded for this execution.
      </Card>
    );
  }

  return (
    <ol className="relative space-y-4 border-l border-slate-200 pl-6">
      {steps.map((step) => {
        const meta = STEP_META[step.step_type] ?? {
          label: step.step_type,
          dot: "bg-slate-400",
        };
        return (
          <li key={step.id} className="relative">
            <span
              className={cn(
                "absolute -left-[31px] top-4 h-3.5 w-3.5 rounded-full ring-4 ring-[#f6f7f9]",
                meta.dot,
              )}
            />
            <Card className="p-4">
              <div className="flex flex-wrap items-center gap-2.5">
                <span className="font-mono text-[11px] font-semibold text-slate-400">
                  #{step.sequence_number}
                </span>
                <h3 className="text-sm font-semibold text-slate-900">{meta.label}</h3>
                {step.tool_name && (
                  <Badge className="font-mono text-[11px]">{step.tool_name}</Badge>
                )}
                <StatusBadge status={step.status} />
                {step.duration_ms !== null && (
                  <span className="ml-auto text-xs tabular-nums text-slate-400">
                    {formatDuration(step.duration_ms)}
                  </span>
                )}
              </div>

              {step.error_message && (
                <p className="mt-2 rounded-md bg-red-50 px-2.5 py-1.5 text-xs text-red-700 ring-1 ring-red-100">
                  {step.error_code ? <span className="font-mono font-semibold">{step.error_code}: </span> : null}
                  {step.error_message}
                </p>
              )}

              {step.input_preview && (
                <PreviewBlock title="Input" preview={step.input_preview} />
              )}
              {step.output_preview && (
                <PreviewBlock title="Output" preview={step.output_preview} />
              )}
            </Card>
          </li>
        );
      })}
    </ol>
  );
}

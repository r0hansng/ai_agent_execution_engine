"use client";

import { useState } from "react";
import { useApi } from "@/lib/use-api";
import type { ToolInfo } from "@/lib/types";
import {
  Badge,
  Card,
  EmptyState,
  JsonBlock,
  PageHeader,
  Spinner,
} from "@/components/ui";

function ToolCard({ tool }: { tool: ToolInfo }) {
  const [showSchema, setShowSchema] = useState(false);
  return (
    <Card className="flex flex-col p-5">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="font-mono text-sm font-semibold text-slate-900">{tool.name}</h2>
          <p className="mt-1 text-sm leading-relaxed text-slate-600">{tool.description}</p>
        </div>
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-slate-500">
        <Badge>timeout {tool.timeout_seconds}s</Badge>
        <Badge>{tool.retry_safe ? "retry-safe" : "no auto-retry"}</Badge>
      </div>

      <div className="mt-4 border-t border-slate-100 pt-3">
        <button
          type="button"
          onClick={() => setShowSchema((v) => !v)}
          className="text-xs font-medium text-black underline underline-offset-2"
        >
          {showSchema ? "Hide JSON schema" : "View JSON schema"}
        </button>
        {showSchema && (
          <div className="mt-2">
            <JsonBlock value={tool.input_schema} />
          </div>
        )}
      </div>
    </Card>
  );
}

export default function ToolsPage() {
  const { data: tools, loading, error } = useApi<ToolInfo[]>("/tools");

  return (
    <div>
      <PageHeader
        title="Tools"
        description="Deterministic, sandboxed tools the engine can call. Schemas are exported to the model."
      />

      {loading && (
        <div className="flex justify-center py-20">
          <Spinner />
        </div>
      )}

      {error && <p className="text-sm font-medium text-black">{error.message}</p>}

      {tools && tools.length === 0 && (
        <Card>
          <EmptyState title="No tools registered" description="The backend registry is empty." />
        </Card>
      )}

      {tools && tools.length > 0 && (
        <div className="grid gap-4 md:grid-cols-2">
          {tools.map((tool) => (
            <ToolCard key={tool.name} tool={tool} />
          ))}
        </div>
      )}
    </div>
  );
}

"use client";

import { use } from "react";
import Link from "next/link";
import { AgentForm } from "@/components/AgentForm";
import { Alert, Button, PageHeader, Spinner } from "@/components/ui";
import { useApi } from "@/lib/use-api";
import type { Agent } from "@/lib/types";

export default function EditAgentPage({
  params,
}: {
  params: Promise<{ agentId: string }>;
}) {
  const { agentId } = use(params);
  const { data: agent, loading, error, reload } = useApi<Agent>(`/agents/${agentId}`);

  return (
    <div>
      <PageHeader
        title="Edit agent"
        description="Update instructions, limits, and enabled tools."
        action={
          <Link href="/agents">
            <Button variant="secondary">Back to agents</Button>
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

      {agent && <AgentForm agent={agent} />}
    </div>
  );
}

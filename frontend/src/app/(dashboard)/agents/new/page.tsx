"use client";

import { AgentForm } from "@/components/AgentForm";
import { PageHeader } from "@/components/ui";

export default function NewAgentPage() {
  return (
    <div>
      <PageHeader
        title="New agent"
        description="Define the model, guardrails, and tools this agent can use."
      />
      <AgentForm />
    </div>
  );
}

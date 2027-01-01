"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { ApiError, api } from "@/lib/api-client";
import { useApi } from "@/lib/use-api";
import { AGENT_LIMITS, MODEL_OPTIONS } from "@/lib/constants";
import type { Agent, AgentCreatePayload, ToolInfo } from "@/lib/types";
import {
  Alert,
  Button,
  Card,
  Field,
  Spinner,
  TextArea,
  TextInput,
} from "@/components/ui";

export function AgentForm({ agent }: { agent?: Agent }) {
  const router = useRouter();
  const isEdit = Boolean(agent);
  const { data: tools, loading: toolsLoading } = useApi<ToolInfo[]>("/tools");

  const [name, setName] = useState(agent?.name ?? "");
  const [description, setDescription] = useState(agent?.description ?? "");
  const [systemPrompt, setSystemPrompt] = useState(agent?.system_prompt ?? "");
  const [model, setModel] = useState(agent?.model ?? MODEL_OPTIONS[0]);
  const [maxIterations, setMaxIterations] = useState(
    String(agent?.max_iterations ?? AGENT_LIMITS.maxIterations.default),
  );
  const [timeoutSeconds, setTimeoutSeconds] = useState(
    String(agent?.timeout_seconds ?? AGENT_LIMITS.timeoutSeconds.default),
  );
  const [tokenBudget, setTokenBudget] = useState(
    agent?.token_budget ? String(agent.token_budget) : "",
  );
  const [isEnabled, setIsEnabled] = useState(agent?.is_enabled ?? true);
  const [enabledTools, setEnabledTools] = useState<string[]>(agent?.enabled_tools ?? []);

  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  function toggleTool(name: string) {
    setSaved(false);
    setEnabledTools((current) =>
      current.includes(name) ? current.filter((t) => t !== name) : [...current, name],
    );
  }

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setSaved(false);

    const iterations = Number(maxIterations);
    const timeout = Number(timeoutSeconds);
    const budget = tokenBudget.trim() === "" ? null : Number(tokenBudget);

    if (!name.trim() || !systemPrompt.trim()) {
      setError("Name and system prompt are required.");
      return;
    }
    if (
      !Number.isFinite(iterations) ||
      iterations < AGENT_LIMITS.maxIterations.min ||
      iterations > AGENT_LIMITS.maxIterations.max
    ) {
      setError(`Max iterations must be between ${AGENT_LIMITS.maxIterations.min} and ${AGENT_LIMITS.maxIterations.max}.`);
      return;
    }
    if (
      !Number.isFinite(timeout) ||
      timeout < AGENT_LIMITS.timeoutSeconds.min ||
      timeout > AGENT_LIMITS.timeoutSeconds.max
    ) {
      setError(`Timeout must be between ${AGENT_LIMITS.timeoutSeconds.min} and ${AGENT_LIMITS.timeoutSeconds.max} seconds.`);
      return;
    }
    if (
      budget !== null &&
      (!Number.isFinite(budget) ||
        budget < AGENT_LIMITS.tokenBudget.min ||
        budget > AGENT_LIMITS.tokenBudget.max)
    ) {
      setError(`Token budget must be between ${AGENT_LIMITS.tokenBudget.min} and ${AGENT_LIMITS.tokenBudget.max}, or empty.`);
      return;
    }

    const payload: AgentCreatePayload = {
      name: name.trim(),
      description: description.trim(),
      system_prompt: systemPrompt.trim(),
      model,
      max_iterations: iterations,
      timeout_seconds: timeout,
      token_budget: budget,
      is_enabled: isEnabled,
      enabled_tools: enabledTools,
    };

    setSubmitting(true);
    try {
      if (isEdit && agent) {
        await api.patch(`/agents/${agent.id}`, payload);
        setSaved(true);
      } else {
        await api.post<Agent>("/agents", payload);
        router.push("/agents");
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save agent.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
      <Card className="space-y-5 p-5">
        {error && <Alert>{error}</Alert>}
        {saved && <Alert tone="success">Agent saved successfully.</Alert>}

        <Field label="Name" htmlFor="name">
          <TextInput id="name" value={name} onChange={(e) => setName(e.target.value)} maxLength={120} required />
        </Field>

        <Field label="Description" htmlFor="description" hint="A short human-readable summary.">
          <TextInput
            id="description"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            maxLength={2000}
          />
        </Field>

        <Field label="System prompt" htmlFor="system_prompt" hint="Instructions that define the agent's behavior.">
          <TextArea
            id="system_prompt"
            value={systemPrompt}
            onChange={(e) => setSystemPrompt(e.target.value)}
            maxLength={8000}
            required
            className="min-h-[180px]"
          />
        </Field>

        <div className="grid gap-4 sm:grid-cols-3">
          <Field label="Model" htmlFor="model">
            <select
              id="model"
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm shadow-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-100"
              value={model}
              onChange={(e) => setModel(e.target.value)}
            >
              {MODEL_OPTIONS.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Max iterations" htmlFor="max_iterations">
            <TextInput
              id="max_iterations"
              type="number"
              min={AGENT_LIMITS.maxIterations.min}
              max={AGENT_LIMITS.maxIterations.max}
              value={maxIterations}
              onChange={(e) => setMaxIterations(e.target.value)}
            />
          </Field>
          <Field label="Timeout (seconds)" htmlFor="timeout">
            <TextInput
              id="timeout"
              type="number"
              min={AGENT_LIMITS.timeoutSeconds.min}
              max={AGENT_LIMITS.timeoutSeconds.max}
              value={timeoutSeconds}
              onChange={(e) => setTimeoutSeconds(e.target.value)}
            />
          </Field>
        </div>

        <Field
          label="Token budget (optional)"
          htmlFor="token_budget"
          hint={`Leave empty for no cap. When set, ${AGENT_LIMITS.tokenBudget.min}–${AGENT_LIMITS.tokenBudget.max} tokens.`}
        >
          <TextInput
            id="token_budget"
            type="number"
            min={AGENT_LIMITS.tokenBudget.min}
            max={AGENT_LIMITS.tokenBudget.max}
            value={tokenBudget}
            onChange={(e) => setTokenBudget(e.target.value)}
            placeholder="No limit"
          />
        </Field>

        <label className="flex items-center gap-2.5 text-sm font-medium text-slate-700">
          <input
            type="checkbox"
            checked={isEnabled}
            onChange={(e) => setIsEnabled(e.target.checked)}
            className="h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
          />
          Agent enabled (disabled agents cannot be run)
        </label>
      </Card>

      <div className="space-y-4">
        <Card className="p-5">
          <h2 className="text-sm font-semibold text-slate-900">Enabled tools</h2>
          <p className="mt-1 text-xs text-slate-500">
            The agent may only call tools checked here. Tool schemas are sent to the model.
          </p>
          <div className="mt-4 space-y-2.5">
            {toolsLoading && (
              <div className="flex items-center gap-2 text-sm text-slate-400">
                <Spinner className="h-4 w-4" /> Loading tools…
              </div>
            )}
            {tools?.map((tool) => {
              const checked = enabledTools.includes(tool.name);
              return (
                <label
                  key={tool.name}
                  className={`flex cursor-pointer items-start gap-3 rounded-lg border p-3 transition-colors ${
                    checked ? "border-indigo-300 bg-indigo-50/60" : "border-slate-200 hover:bg-slate-50"
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => toggleTool(tool.name)}
                    className="mt-0.5 h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                  />
                  <span>
                    <span className="block font-mono text-xs font-semibold text-slate-800">
                      {tool.name}
                    </span>
                    <span className="mt-0.5 block text-xs leading-relaxed text-slate-500">
                      {tool.description}
                    </span>
                  </span>
                </label>
              );
            })}
          </div>
        </Card>

        <div className="flex gap-2">
          <Button type="submit" loading={submitting} className="flex-1">
            {isEdit ? "Save changes" : "Create agent"}
          </Button>
          <Button type="button" variant="secondary" onClick={() => router.push("/agents")}>
            Cancel
          </Button>
        </div>
      </div>
    </form>
  );
}

export const MODEL_OPTIONS = ["gpt-4o-mini", "gpt-4.1-mini", "gpt-4o"] as const;

export const AGENT_LIMITS = {
  maxIterations: { min: 1, max: 15, default: 6 },
  timeoutSeconds: { min: 5, max: 120, default: 60 },
  tokenBudget: { min: 100, max: 50000 },
} as const;

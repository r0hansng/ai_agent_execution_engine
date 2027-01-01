// Shared API types mirroring the backend Pydantic schemas.

export interface User {
  id: string;
  email: string;
  created_at: string;
}

export interface AuthResponse {
  user: User;
  access_token: string;
  token_type: string;
  expires_in: number;
}

export interface PageMeta {
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
}

export interface Paginated<T> {
  items: T[];
  meta: PageMeta;
}

export interface Agent {
  id: string;
  name: string;
  description: string;
  system_prompt: string;
  model: string;
  max_iterations: number;
  timeout_seconds: number;
  token_budget: number | null;
  is_enabled: boolean;
  enabled_tools: string[];
  created_at: string;
  updated_at: string;
}

export interface AgentCreatePayload {
  name: string;
  description?: string;
  system_prompt: string;
  model: string;
  max_iterations: number;
  timeout_seconds: number;
  token_budget?: number | null;
  is_enabled: boolean;
  enabled_tools: string[];
}

export type AgentUpdatePayload = Partial<AgentCreatePayload>;

export interface ToolInfo {
  name: string;
  description: string;
  input_schema: Record<string, unknown>;
  timeout_seconds: number;
  retry_safe: boolean;
}

export type ExecutionStatus =
  | "queued"
  | "running"
  | "completed"
  | "failed"
  | "timed_out"
  | "cancelled";

export interface UsageStats {
  input_tokens: number | null;
  output_tokens: number | null;
  total_tokens: number | null;
}

export interface Execution {
  id: string;
  agent_id: string | null;
  agent_name_snapshot: string;
  task: string;
  status: ExecutionStatus | string;
  final_output: string | null;
  started_at: string | null;
  finished_at: string | null;
  duration_ms: number | null;
  input_tokens: number | null;
  output_tokens: number | null;
  iteration_count: number;
  llm_call_count: number;
  tool_call_count: number;
  error_code: string | null;
  error_message: string | null;
  idempotency_key: string | null;
  created_at: string;
  usage: UsageStats;
}

export type StepType =
  | "llm_call"
  | "tool_call"
  | "tool_error"
  | "final_response"
  | "guardrail_block"
  | "retry";

export interface StepPreview {
  truncated: boolean;
  preview: string;
}

export interface ExecutionStep {
  id: string;
  sequence_number: number;
  step_type: StepType | string;
  tool_name: string | null;
  status: "ok" | "error" | "blocked" | "timed_out" | "retrying" | string;
  input_preview: StepPreview | null;
  output_preview: StepPreview | null;
  started_at: string;
  finished_at: string | null;
  duration_ms: number | null;
  error_code: string | null;
  error_message: string | null;
}

export interface DashboardSummary {
  total_executions: number;
  completed_executions: number;
  failed_executions: number;
  timed_out_executions: number;
  agent_count: number;
  recent_executions: Execution[];
}

export interface ApiErrorBody {
  code: string;
  message: string;
  request_id: string;
}

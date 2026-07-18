export type Journey = {
  journey_id: string;
  app_name: string;
  environment: string;
  status: "running" | "completed" | "failed" | "cancelled";
  user_prompt: string;
  intended_outcome: string | null;
  started_at: string;
  completed_at: string | null;
  model_provider: string | null;
  model_name: string | null;
  total_tokens: number;
  total_cost: number | null;
  outcome_status: "unknown" | "passed" | "failed" | "partial";
  event_count: number;
  metadata: Record<string, unknown>;
};

export type JourneyEvent = {
  event_id: string;
  journey_id: string;
  sequence: number;
  event_type: string;
  occurred_at: string;
  ingested_at: string;
  source: string;
  parent_event_id: string | null;
  payload: Record<string, unknown>;
  metadata: Record<string, unknown>;
};

export type JourneyDetail = { journey: Journey; events: JourneyEvent[] };

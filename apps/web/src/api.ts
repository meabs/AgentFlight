import type { Journey, JourneyDetail } from "./types";

const API_URL = import.meta.env.VITE_AGENTFLIGHT_API_URL ?? "http://127.0.0.1:8000";

async function request<T>(path: string): Promise<T> {
  const response = await fetch(`${API_URL}${path}`);
  if (!response.ok) throw new Error(`AgentFlight API returned ${response.status}`);
  return response.json() as Promise<T>;
}

export const getJourneys = () => request<Journey[]>("/v1/journeys?limit=100");
export const getJourney = (id: string) => request<JourneyDetail>(`/v1/journeys/${id}`);

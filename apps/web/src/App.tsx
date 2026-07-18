import {
  Activity,
  Bot,
  Braces,
  Check,
  ChevronDown,
  ChevronRight,
  CircleAlert,
  Clock3,
  Cpu,
  DatabaseZap,
  Gauge,
  KeyRound,
  Plane,
  RefreshCw,
  Route,
  Search,
  ShieldCheck,
  Sparkles,
  Wrench,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { getJourney, getJourneys } from "./api";
import type { Journey, JourneyDetail, JourneyEvent } from "./types";

const eventIcons: Record<string, typeof Activity> = {
  journey: Plane,
  agent: Bot,
  model: Sparkles,
  tool: Wrench,
  policy: ShieldCheck,
  evaluation: Check,
};

const eventTones: Record<string, string> = {
  journey: "blue",
  agent: "violet",
  model: "amber",
  tool: "cyan",
  policy: "green",
  evaluation: "green",
};

function elapsed(journey: Journey): string {
  if (!journey.completed_at) return "In flight";
  const milliseconds = Date.parse(journey.completed_at) - Date.parse(journey.started_at);
  return milliseconds < 1000 ? `${milliseconds} ms` : `${(milliseconds / 1000).toFixed(2)} s`;
}

function time(value: string): string {
  return new Intl.DateTimeFormat(undefined, {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    fractionalSecondDigits: 3,
  }).format(new Date(value));
}

function label(eventType: string): string {
  return eventType
    .split(".")
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" · ");
}

function eventSummary(event: JourneyEvent): string {
  const payload = event.payload;
  if (typeof payload.tool_name === "string") return payload.tool_name;
  if (typeof payload.model === "string") return payload.model;
  if (typeof payload.agent_name === "string") return payload.agent_name;
  if (typeof payload.last_agent === "string") return payload.last_agent;
  if (typeof payload.status === "string") return payload.status;
  return event.source;
}

function EventRow({ event, isLast }: { event: JourneyEvent; isLast: boolean }) {
  const [open, setOpen] = useState(false);
  const family = event.event_type.split(".")[0];
  const Icon = eventIcons[family] ?? Activity;
  const tone = eventTones[family] ?? "slate";

  return (
    <div className={`event ${isLast ? "last" : ""}`}>
      <div className={`event-marker ${tone}`}><Icon size={15} /></div>
      <button className="event-card" onClick={() => setOpen((value) => !value)}>
        <div className="event-main">
          <span className="event-sequence">{String(event.sequence).padStart(2, "0")}</span>
          <div>
            <div className="event-title">{label(event.event_type)}</div>
            <div className="event-summary">{eventSummary(event)}</div>
          </div>
        </div>
        <div className="event-meta">
          <span>{time(event.occurred_at)}</span>
          {open ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
        </div>
        {open && (
          <div className="event-json" onClick={(event) => event.stopPropagation()}>
            <div className="json-heading"><Braces size={14} /> Recorded payload</div>
            <pre>{JSON.stringify(event.payload, null, 2)}</pre>
            <div className="event-identifiers">
              <span>event {event.event_id}</span>
              <span>source {event.source}</span>
            </div>
          </div>
        )}
      </button>
    </div>
  );
}

function EmptyState() {
  return (
    <div className="empty-state">
      <div className="empty-icon"><Route size={28} /></div>
      <h2>No journeys recorded yet</h2>
      <p>Run <code>./scripts/demo.sh</code> to send a real Agents SDK journey through the recorder.</p>
    </div>
  );
}

export default function App() {
  const [journeys, setJourneys] = useState<Journey[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<JourneyDetail | null>(null);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setError(null);
    try {
      const items = await getJourneys();
      setJourneys(items);
      setSelectedId((current) => current ?? items[0]?.journey_id ?? null);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to load journeys");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);
  useEffect(() => {
    if (!selectedId) return;
    void getJourney(selectedId).then(setDetail).catch((cause: unknown) => {
      setError(cause instanceof Error ? cause.message : "Unable to load the journey");
    });
  }, [selectedId]);

  const filtered = useMemo(() => {
    const normalized = query.toLowerCase();
    return journeys.filter((journey) =>
      `${journey.user_prompt} ${journey.app_name} ${journey.model_name ?? ""}`
        .toLowerCase().includes(normalized),
    );
  }, [journeys, query]);

  const selected = detail?.journey;
  const tokenTotal = detail?.events
    .filter((event) => event.event_type === "model.responded")
    .reduce((total, event) => {
      const usage = event.payload.usage as Record<string, unknown> | undefined;
      return total + (typeof usage?.total_tokens === "number" ? usage.total_tokens : 0);
    }, 0) ?? 0;

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><div className="brand-mark"><Plane size={20} /></div><span>AgentFlight</span></div>
        <div className="sidebar-label">Journey recorder</div>
        <div className="search"><Search size={16} /><input aria-label="Search journeys" placeholder="Search journeys" value={query} onChange={(event) => setQuery(event.target.value)} /></div>
        <div className="journey-count"><span>Recent journeys</span><span>{filtered.length}</span></div>
        <div className="journey-list">
          {filtered.map((journey) => (
            <button key={journey.journey_id} className={`journey-item ${selectedId === journey.journey_id ? "selected" : ""}`} onClick={() => setSelectedId(journey.journey_id)}>
              <div className="journey-item-top"><span className={`status-dot ${journey.status}`} /><span>{journey.app_name}</span><time>{time(journey.started_at).slice(0, 5)}</time></div>
              <p>{journey.user_prompt}</p>
              <div className="journey-tags"><span>{journey.model_name ?? "unreported model"}</span><span>{journey.event_count} events</span></div>
            </button>
          ))}
        </div>
        <div className="sidebar-foot"><DatabaseZap size={15} /><span>Append-only event store</span></div>
      </aside>

      <main>
        <header className="topbar">
          <div><div className="eyebrow">Observable intent → action</div><h1>Journey timeline</h1></div>
          <button className="refresh" onClick={() => void refresh()}><RefreshCw size={15} /> Refresh</button>
        </header>

        {error && <div className="error"><CircleAlert size={18} />{error}</div>}
        {loading ? <div className="loading"><div className="spinner" /> Loading flight data…</div> : !selected ? <EmptyState /> : (
          <div className="content">
            <section className="hero-card">
              <div className="hero-copy"><div className="journey-id"><span className={`status-pill ${selected.status}`}>{selected.status}</span><span>{selected.journey_id}</span></div><h2>{selected.user_prompt}</h2><p><strong>Intended outcome</strong> {selected.intended_outcome ?? "Not supplied"}</p></div>
              <div className="outcome"><Check size={18} /><div><span>Outcome</span><strong>{selected.outcome_status}</strong></div></div>
            </section>

            <section className="stats">
              <div className="stat"><Clock3 /><div><span>Duration</span><strong>{elapsed(selected)}</strong></div></div>
              <div className="stat"><Activity /><div><span>Events</span><strong>{selected.event_count}</strong></div></div>
              <div className="stat"><Cpu /><div><span>Model</span><strong>{selected.model_name ?? "Unknown"}</strong></div></div>
              <div className="stat"><Gauge /><div><span>Tokens</span><strong>{tokenTotal.toLocaleString()}</strong></div></div>
            </section>

            <section className="timeline-panel">
              <div className="panel-heading"><div><span className="eyebrow">Black box record</span><h3>Execution timeline</h3></div><div className="integrity"><KeyRound size={14} /> Ordered · immutable</div></div>
              <div className="timeline">
                {detail.events.map((event, index) => <EventRow key={event.event_id} event={event} isLast={index === detail.events.length - 1} />)}
              </div>
            </section>
          </div>
        )}
      </main>
    </div>
  );
}

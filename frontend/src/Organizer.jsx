import { useState } from "react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  LineChart,
  Line,
  CartesianGrid,
} from "recharts";
import Venue, { pct, SelectZone } from "./Venue";
function Chart({ data, title, field, bars = false }) {
  const ChartType = bars ? BarChart : LineChart;
  const Mark = bars ? Bar : Line;
  return (
    <section className="panel">
      <h3>{title}</h3>
      <ResponsiveContainer width="100%" height={200} minWidth={0}>
        <ChartType data={data} margin={{ right: 20 }}>
          <CartesianGrid vertical={false} stroke="#d6ded9" />
          <XAxis dataKey="label" fontSize={11} />
          <YAxis width={42} fontSize={12} />
          <Tooltip />
          <Mark
            dataKey={field}
            stroke="#24655d"
            strokeWidth={2}
            fill="#397D75"
            dot={false}
            isAnimationActive={false}
          />
        </ChartType>
      </ResponsiveContainer>
      <details>
        <summary>Chart values</summary>
        {data.map((v, i) => (
          <p key={i}>
            {v.label} · {v[field]}
          </p>
        ))}
      </details>
    </section>
  );
}
const fields = {
  strategy: "Strategy",
  allocated: "Allocated",
  unallocated: "Unallocated",
  distance: "Walk m",
  sensory: "Sensory",
  crowd: "Crowd",
  peak: "Peak demand %",
  rejected: "Rejected proposals",
  no_route: "No route",
  admitted_peak: "Peak admitted %",
  violations: "Capacity breaches",
  invalid: "Invalid",
  latency_ms: "ms / visitor",
  reroute_ms: "Replan ms",
};
function Results({ rows }) {
  return (
    <>
      <div
        className="scroll"
        tabIndex={0}
        role="region"
        aria-label="Strategy comparison"
      >
        <table>
          <thead>
            <tr>
              {Object.values(fields).map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.strategy}>
                {Object.keys(fields).map((k) => (
                  <td key={k}>{r[k] ?? "—"}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {rows[2]?.paths && (
        <details open>
          <summary>Dynamic allocation by walk</summary>
          {Object.entries(rows[2].paths).map(([k, v]) => (
            <p key={k}>
              {v} visitors · {k}
            </p>
          ))}
        </details>
      )}
    </>
  );
}
function Queue({ items, type, venue, perform, busy, call, pageControls }) {
  return (
    <div className="stack">
      {pageControls(items, type === "alerts" ? "alerts" : "requests")}
      {!items.length && <p>No records yet.</p>}
      {items.map((item) => (
        <article className="panel" key={item.id}>
          <div className="actions">
            <h3>
              {item.category || item.severity} · {venue.zones[item.zone].name}
            </h3>
            <span className="tag">{item.status}</span>
          </div>
          <p>
            {new Date(item.created * 1000).toLocaleString()} ·{" "}
            {item.explanation || item.message || "No message"}
          </p>
          {item.evidence && (
            <p>
              {item.evidence.noise} dB · {item.evidence.density} people/m² ·
              Occupancy change {pct(item.evidence.growth)} ·{" "}
              {item.evidence.persistent} consecutive high samples
            </p>
          )}
          <div className="actions">
            {["acknowledged", "resolved"]
              .filter((s) => item.status !== "resolved" && s !== item.status)
              .map((s) => (
                <button
                  key={s}
                  disabled={busy}
                  onClick={() =>
                    perform(() =>
                      call(
                        "/organizer/" + type + "/" + item.id,
                        { status: s },
                        "PATCH",
                      ),
                    )
                  }
                >
                  {s === "resolved" ? "Resolve" : "Acknowledge"}
                </button>
              ))}
          </div>
        </article>
      ))}
    </div>
  );
}

export default function Organizer(props) {
  const { venue, requests, alerts, analytics, call, busy, perform } = props;
  const [tab, show] = useState("Overview");
  const [selected, select] = useState("stage");
  const [count, setCount] = useState(150);
  const { history, scenarios, evaluation, benchmark } = analytics;
  const zones = Object.values(venue.zones);
  const name = (id) => venue.zones[id].name;
  const sum = (a, f) => a.reduce((n, v) => n + f(v), 0);
  const usage = (e) => (e.occupancy + e.reserved) / e.capacity;
  const open = venue.edges.filter((e) => e.open);
  const active = analytics.counts.active;
  const waiting = analytics.counts.waiting;
  const metrics = {
    Attendance: sum(zones, (z) => z.count),
    "Active alerts": active,
    "Critical zones": zones.filter((z) => z.risk === "CRITICAL").length,
    "Quiet seats": sum(
      zones.filter((z) => z.category === "quiet" && z.risk !== "UNKNOWN"),
      (z) => z.capacity - z.count - z.reserved,
    ),
    "Pending help": waiting,
    "Path use": open.length ? pct(sum(open, usage) / open.length) : "Closed",
    Unallocated: evaluation?.rows[2].unallocated ?? "—",
  };
  const series = history.map((v) => ({
    ...v.zones[selected],
    occupancy: Math.round(v.zones[selected].ratio * 100),
    label: new Date(v.time * 1000).toLocaleTimeString(),
  }));
  const simulate = (scenario) =>
    perform(() => call("/organizer/scenarios", { scenario }));
  return (
    <div className="stack">
      <div className="metrics">
        {Object.entries(metrics).map(([k, v]) => (
          <div key={k}>
            {k}
            <h2>{v}</h2>
          </div>
        ))}
      </div>
      <div className="actions tabs">
        {[
          "Overview",
          "Analytics",
          "Alerts",
          "Assistance",
          "Scenario Lab",
          "Allocation",
        ].map((k) => (
          <button
            className={tab === k ? "" : "secondary"}
            key={k}
            disabled={busy}
            onClick={() => show(k)}
          >
            {k}
            {k === "Assistance"
              ? " (" + waiting + ")"
              : k === "Alerts"
                ? " (" + active + ")"
                : ""}
          </button>
        ))}
      </div>
      <strong role="status">
        Scenario · {scenarios[venue.scenario]} · Sample {venue.step}
      </strong>
      {tab === "Overview" && (
        <div className="overview">
          <Venue venue={venue} selected={selected} onSelect={select} />
          <section className="panel">
            <h2>Pathway controls</h2>
            <p>Paths connected to {name(selected)}</p>
            {venue.edges
              .filter((e) => [e.from, e.to].includes(selected))
              .map((e) => (
                <div className="row" key={e.id}>
                  <p>
                    {name(e.from)} {e.oneway ? "→" : "↔"} {name(e.to)}
                    <br />
                    {e.occupancy} present + {e.reserved} reserved / {e.capacity}{" "}
                    · {e.accessible ? "Step-free" : "Steps"}
                  </p>
                  <button
                    disabled={busy}
                    className="secondary"
                    onClick={() =>
                      perform(() =>
                        call(
                          "/organizer/pathways/" + e.id,
                          { open: !e.open },
                          "PATCH",
                        ),
                      )
                    }
                  >
                    {e.open ? "Close" : "Reopen"}
                  </button>
                </div>
              ))}
          </section>
        </div>
      )}
      {tab === "Analytics" && (
        <>
          <div className="location">
            <SelectZone
              venue={venue}
              label="Zone trends"
              value={selected}
              change={select}
            />
          </div>
          <div className="grid2">
            <Chart data={series} title="Occupancy (%)" field="occupancy" />
            <Chart data={series} title="Noise (dB)" field="noise" />
            <Chart data={series} title="Movement (m/s)" field="speed" />
            <Chart
              data={open.map((e) => ({
                label: e.id,
                use: Math.round(usage(e) * 100),
              }))}
              title="Open path use (%)"
              field="use"
              bars
            />
            <Chart
              data={[...new Set(zones.map((z) => z.risk))].map((label) => ({
                label,
                zones: zones.filter((v) => v.risk === label).length,
              }))}
              title="Congestion distribution"
              field="zones"
              bars
            />
            {evaluation ? (
              <Chart
                data={evaluation.rows.map((r) => ({ ...r, label: r.strategy }))}
                title="Visitors allocated"
                field="allocated"
                bars
              />
            ) : (
              <button onClick={() => show("Allocation")}>
                Run an allocation comparison
              </button>
            )}
          </div>
        </>
      )}
      {tab === "Alerts" && <Queue {...props} items={alerts} type="alerts" />}
      {tab === "Assistance" && (
        <Queue {...props} items={requests} type="checkins" />
      )}
      {tab === "Scenario Lab" && (
        <>
          <div className="panel">
            <h2>Scenario Lab</h2>
            <p>
              Choose a preset to replace the current simulation. A complete
              reset also reopens manual closures and cancels active walks.
            </p>
            <div className="actions">
              {Object.entries(scenarios).map(([k, v]) => (
                <button
                  disabled={busy}
                  key={k}
                  className={venue.scenario === k ? "" : "secondary"}
                  onClick={() => simulate(k)}
                >
                  {v}
                </button>
              ))}
              <button
                disabled={busy}
                onClick={() =>
                  perform(() => call("/organizer/simulation/tick", {}))
                }
              >
                Next sample
              </button>
            </div>
          </div>
          {venue.scenario === "mass" && (
            <button onClick={() => show("Allocation")}>
              See allocation results
            </button>
          )}
          <Venue venue={venue} selected={selected} onSelect={select} />
        </>
      )}
      {tab === "Allocation" && (
        <>
          <form
            className="panel"
            onSubmit={(e) => {
              e.preventDefault();
              perform(() => call("/organizer/evaluate", { count: +count }));
            }}
          >
            <h2>Collective routing</h2>
            <p>
              Main Entrance → Christmas Gift Market · Mixed preferences · All
              methods see earlier reservations in this trial
            </p>
            <label>
              Visitors
              <input
                type="number"
                value={count}
                onChange={(e) => setCount(e.target.value)}
                min="1"
                max="1000"
                required
              />
            </label>
            <button disabled={busy}>Compare strategies</button>
          </form>
          {evaluation && (
            <section className="panel">
              <h2>Last trial · {evaluation.count} visitors</h2>
              <Results rows={evaluation.rows} />
            </section>
          )}
          <section className="panel">
            <h2>Seeded benchmark</h2>
            <p>
              Peak demand includes rejected proposals. Peak admitted counts
              actual pathway use plus accepted holds. Breaches count resources
              above capacity after admission. Distance and exposure use accepted
              walks only.
            </p>
            {benchmark ? (
              <>
                <strong>Means across {benchmark.scenarios} scenarios</strong>
                <p>
                  Primary comparison with equal feedback. Every method sees
                  prior reservations.
                </p>
                <Results rows={benchmark.rows} />
                <details>
                  <summary>Comparison without feedback</summary>
                  <Results
                    rows={benchmark.controls.filter((row) => !row.feedback)}
                  />
                </details>
                <details>
                  <summary>Historical comparison with unequal feedback</summary>
                  <p>
                    Only dynamic routing saw earlier reservations. This
                    comparison cannot isolate the effect of route weighting.
                  </p>
                  <Results rows={benchmark.legacy} />
                </details>
              </>
            ) : (
              <p>Run the local benchmark to load results.</p>
            )}
          </section>
        </>
      )}
    </div>
  );
}

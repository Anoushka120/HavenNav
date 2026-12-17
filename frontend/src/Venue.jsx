import { useState } from "react";
import {
  Gift,
  TreePine,
  Music2,
  Utensils,
  Sparkles,
  CupSoda,
  DoorOpen,
  LogIn,
  LifeBuoy,
  Snowflake,
  Leaf,
  CircleX,
} from "lucide-react";
const icons = {
  entry: LogIn,
  market: Gift,
  music: Music2,
  food: Utensils,
  lights: Sparkles,
  cafe: CupSoda,
  exit: DoorOpen,
  help: LifeBuoy,
  ice: Snowflake,
  quiet: Leaf,
};
export const pct = (v) => Math.round(v * 100) + "%";
export function SelectZone({
  venue,
  value,
  change,
  label = "Current location",
}) {
  return (
    <label>
      {label}
      <select value={value} onChange={(e) => change(e.target.value)}>
        {Object.values(venue.zones).map((z) => (
          <option key={z.id} value={z.id}>
            {z.name}
          </option>
        ))}
      </select>
    </label>
  );
}
export default function Venue({
  venue,
  route,
  trip,
  setTrip,
  selected,
  onSelect,
}) {
  const [focus, choose] = useState("stage");
  const zones = venue.zones;
  const z = zones[selected || focus];
  const select = onSelect || choose;
  const points = (path) =>
    path.map((k) => zones[k].x + "," + zones[k].y).join(" ");
  return (
    <section className="panel map">
      <div className="flex items-center justify-between flex-wrap gap-2">
        <h2>{route ? "SensoryMap" : "Venue heatmap"}</h2>
        <span className="tag">
          Simulated · {new Date(venue.updated * 1000).toLocaleTimeString()}
        </span>
      </div>
      <div className="scroll">
        <svg
          className="venue"
          viewBox="0 0 900 620"
          aria-label="Interactive venue. Choose a zone for conditions and accessibility."
          role="group"
        >
          <path
            d="M0 325 Q360 225 210 0 M660 0Q571 165 900 170 M0 595Q480 362 900 596"
            fill="none"
            stroke="#d4e7e3"
            strokeWidth="66"
          />
          {[
            [44, 250],
            [417, 155],
            [602, 69],
            [624, 318],
            [220, 470],
            [670, 556],
            [845, 174],
            [47, 480],
            [480, 557],
          ].map(([x, y]) => (
            <g key={x} stroke="#81aaa0">
              <TreePine x={x} y={y} size={33} />
              <TreePine x={x + 26} y={y + 14} size={24} />
            </g>
          ))}
          {venue.edges.map((e) => (
            <polyline
              key={e.id}
              points={points([e.from, e.to])}
              stroke={e.open ? "#b5c9c1" : "#a13a2b"}
              strokeWidth={e.open ? 8 : 4}
              strokeDasharray={e.open ? "" : "7 5"}
            />
          ))}
          {route?.baseline.available && (
            <polyline
              points={points(route.baseline.path)}
              stroke="#52605e"
              fill="none"
              strokeWidth="5"
              strokeDasharray="10 8"
              transform="translate(0 -7)"
            />
          )}
          {route?.available && (
            <polyline
              points={points(route.path)}
              stroke="#00776c"
              strokeLinejoin="round"
              fill="none"
              strokeWidth="8"
            />
          )}
          {venue.edges
            .filter((e) => !e.open)
            .map((e) => (
              <CircleX
                key={e.id}
                x={(zones[e.from].x + zones[e.to].x) / 2 - 13}
                y={(zones[e.from].y + zones[e.to].y) / 2 - 13}
                color="#a13a2b"
                fill="white"
                size={26}
              />
            ))}
          {Object.values(zones).map((v) => {
            const Icon = icons[v.category];
            const marker = !route
              ? ""
              : v.id === trip.start
                ? "You · "
                : v.id === trip.end
                  ? "Goal · "
                  : "";
            const color =
              {
                CRITICAL: "#943523",
                CONGESTED: "#95500c",
                MODERATE: "#805014",
                UNKNOWN: "#596470",
              }[v.risk] || "#18554c";
            return (
              <g
                key={v.id}
                role="button"
                tabIndex="0"
                aria-description={v.name + ", light " + v.light + " out of 100"}
                transform={"translate(" + v.x + " " + v.y + ")"}
                onClick={() => select(v.id)}
                onKeyDown={(e) => {
                  if (["Enter", " "].includes(e.key)) {
                    e.preventDefault();
                    select(v.id);
                  }
                }}
              >
                <rect
                  x="-85"
                  y="-42"
                  width="170"
                  height="84"
                  rx="15"
                  stroke={color}
                  strokeWidth={marker || v === z ? 3 : 1}
                  fill={
                    v.risk === "CRITICAL"
                      ? "#ffe2d7"
                      : v.risk === "CONGESTED"
                        ? "#ffedc5"
                        : marker
                          ? "#cef3e4"
                          : "#fffef9"
                  }
                />
                <Icon size={19} x="-9" y="-35" color={color} />
                <text
                  textAnchor="middle"
                  fill={color}
                  fontSize="14"
                  fontWeight="700"
                  y="1"
                >
                  {v.category === "help" ? "Rest & Help Desk" : v.name}
                </text>
                <text textAnchor="middle" fill={color} fontSize="12" y="18">
                  {marker}
                  {pct(v.ratio)} · {v.noise} dB · ☼ {v.light}
                </text>
                <text
                  textAnchor="middle"
                  fill={color}
                  fontSize="10"
                  fontWeight="800"
                  y="33"
                >
                  {v.risk}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
      {route && (
        <div className="legend">
          <span>━ Recommended</span>
          <span>┄ Shortest</span>
          <span>⊗ Closed</span>
          <span>☼ Light / 100</span>
        </div>
      )}
      <SelectZone
        venue={venue}
        value={z.id}
        change={select}
        label="Inspect zone"
      />
      <p>
        {z.description} · {z.accessible ? "Step-free" : "Steps"} ·{" "}
        {z.flash ? "Flashing lights" : "No flashing"} · {z.count}/{z.capacity}{" "}
        visitors · {z.noise} dB · Light {z.light}/100 · {z.risk}
      </p>
      {route && (
        <div className="actions">
          <button
            className="secondary"
            onClick={() => setTrip({ ...trip, start: z.id })}
          >
            Start here
          </button>
          <button onClick={() => setTrip({ ...trip, end: z.id })}>
            Go here
          </button>
        </div>
      )}
    </section>
  );
}

import { useEffect, useRef, useState } from "react";
import {
  ArrowRight,
  VolumeX,
  Users,
  Sun,
  Leaf,
  HandHeart,
  DoorOpen,
  Clock,
  MessageCircleOff,
  ArrowDownUp,
} from "lucide-react";
import { Link } from "react-router-dom";
import Venue, { SelectZone, pct } from "./Venue";
const cards = [
  "Too loud",
  "Too crowded",
  "Too bright",
  "Need quiet space",
  "Need staff assistance",
  "Help me exit",
  "I need time to recover",
  "I prefer non-verbal communication",
];
const icons = [
  VolumeX,
  Users,
  Sun,
  Leaf,
  HandHeart,
  DoorOpen,
  Clock,
  MessageCircleOff,
];
function Stats({ r }) {
  return (
    <>
      <p>{r.names.join(" → ")}</p>
      <strong>
        {r.distance} m · {r.minutes} min
      </strong>
      <p>
        Sensory {r.sensory}/100 · Crowd {r.crowd}/100
      </p>
    </>
  );
}
function Walk(props) {
  const {
    venue,
    trip,
    setTrip,
    route: r,
    perform,
    call,
    bookings,
    busy,
  } = props;
  const last = bookings[0];
  const prior = useRef(r.path.join());
  const bookingKey = useRef(null);
  const [change, notify] = useState("");
  useEffect(() => {
    if (prior.current !== r.path.join()) {
      notify(
        "Conditions changed. " +
          (r.available
            ? "Review the new walk below."
            : "No suitable route remains."),
      );
      prior.current = r.path.join();
    }
  }, [r]);
  const finish = (done) =>
    perform(async () => {
      await call(
        "/reservations/" + last.id + (done ? "/complete" : ""),
        undefined,
        done ? "POST" : "DELETE",
      );
      if (done) setTrip({ ...trip, start: last.path.at(-1) });
    });
  return (
    <div className="walk">
      <aside className="stack">
        <div className="panel">
          <h2>Plan your walk</h2>
          <SelectZone
            venue={venue}
            value={trip.start}
            change={(start) => setTrip({ ...trip, start })}
          />
          <button
            className="clear swap"
            aria-label="Swap locations"
            onClick={() => setTrip({ start: trip.end, end: trip.start })}
          >
            <ArrowDownUp size={18} />
          </button>
          <SelectZone
            venue={venue}
            value={trip.end}
            change={(end) => setTrip({ ...trip, end })}
            label="Destination"
          />
          <Link className="textlink" to="/passport">
            Edit Sensory Passport <ArrowRight size={15} />
          </Link>
        </div>
        {last && (
          <div className="panel" role="status">
            Walk {last.status} · {last.names.join(" → ")}
            {last.status === "active" && (
              <>
                <p>
                  Reserved until{" "}
                  {new Date(last.expires * 1000).toLocaleTimeString()}. Cancel
                  to switch routes.
                </p>
                <div className="actions">
                  <button disabled={busy} onClick={() => finish(true)}>
                    Complete
                  </button>
                  <button
                    disabled={busy}
                    className="secondary"
                    onClick={() => finish(false)}
                  >
                    Cancel
                  </button>
                </div>
              </>
            )}
          </div>
        )}
        {change && (
          <div role="status" className="warning">
            {change}
          </div>
        )}
        <section className="panel mint">
          <h2>{r.available ? "Recommended walk" : "No suitable route"}</h2>
          {r.available && <Stats r={r} />}
          <p>{r.explanation}</p>
          {r.available && r.edges.length > 0 && last?.status !== "active" && (
            <button
              disabled={busy}
              onClick={() =>
                perform(async () => {
                  if (bookingKey.current?.version !== r.version)
                    bookingKey.current = {
                      version: r.version,
                      request_id: crypto.randomUUID(),
                    };
                  await call("/reservations", {
                    ...trip,
                    path: r.path,
                    ...bookingKey.current,
                  });
                  bookingKey.current = null;
                })
              }
            >
              Reserve this walk
            </button>
          )}
          {r.baseline.available && (
            <details open>
              <summary>Shortest walk</summary>
              <Stats r={r.baseline} />
            </details>
          )}
          {!!r.alternatives.length && (
            <details>
              <summary>Other options</summary>
              {r.alternatives.map((alt) => (
                <Stats r={alt} key={alt.path.join()} />
              ))}
            </details>
          )}
        </section>
      </aside>
      <Venue {...props} />
    </div>
  );
}

function Passport({ profile, perform, busy, call, preferences }) {
  const [draft, set] = useState(profile);
  const [saved, mark] = useState(false);
  const edit = (k, v) => {
    set({ ...draft, [k]: v });
    mark(false);
  };
  return (
    <form
      className="stack"
      onSubmit={(e) => {
        e.preventDefault();
        perform(async () => {
          const result = await call("/profiles/me", draft, "PATCH");
          preferences(result);
          mark(true);
        });
      }}
    >
      <div className="grid2">
        <section className="panel">
          <h2>Comfort levels</h2>
          <p>
            Choose how strongly to avoid each condition, from 0 (no preference)
            to 5 (very sensitive).
          </p>
          {["noise", "crowd", "light"].map((k) => (
            <label key={k} className="capitalize">
              {k} sensitivity · {draft[k]}/5
              <input
                type="range"
                min="0"
                max="5"
                value={draft[k]}
                onChange={(e) => edit(k, +e.target.value)}
              />
            </label>
          ))}
          <label>
            Walking speed · {draft.pace} m/s
            <input
              type="range"
              min=".4"
              max="2"
              step=".1"
              value={draft.pace}
              onChange={(e) => edit("pace", +e.target.value)}
            />
          </label>
        </section>
        <section className="panel">
          <h2>Access & communication</h2>
          {Object.entries({
            strict: "Avoid all flashing lights",
            wheelchair: "Require wheelchair access",
            quiet: "Prefer quieter walks",
            predictable: "Avoid rapidly changing crowds",
            motion: "Reduce motion",
            contrast: "High contrast",
          }).map(([k, t]) => (
            <label key={k}>
              <input
                type="checkbox"
                checked={draft[k]}
                onChange={() => edit(k, !draft[k])}
              />
              {t}
            </label>
          ))}
          <label>
            Preferred communication
            <select
              value={draft.communication}
              onChange={(e) => edit("communication", e.target.value)}
            >
              {["Speech", "Text", "Visual cards"].map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
          </label>
          <label>
            Recovery preferences (optional, private)
            <input
              maxLength="150"
              placeholder="For example, a shaded seat"
              value={draft.recovery}
              onChange={(e) => edit("recovery", e.target.value)}
            />
          </label>
        </section>
      </div>
      <div className="actions">
        <button disabled={busy}>Save preferences</button>
        {saved && (
          <span role="status">
            Preferences saved.{" "}
            <Link className="textlink" to="/navigate">
              Review your route
            </Link>
          </span>
        )}
      </div>
    </form>
  );
}

function Assist({
  requests,
  trip,
  call,
  busy,
  perform,
  go,
  venue,
  profile,
  pageControls,
}) {
  const submission = useRef(null);
  const [category, choose] = useState("");
  const [consent, allow] = useState(false);
  const [message, edit] = useState("");
  return (
    <div className="grid2">
      <div className="stack">
        <p>
          Choose a card to show someone. Nothing is sent until you agree and
          submit.
        </p>
        <div className="cards">
          {cards.map((card, i) => {
            const Icon = icons[i];
            return (
              <button
                className="secondary"
                aria-pressed={category === card}
                key={card}
                onClick={() => {
                  if (card !== category) edit("");
                  choose(card);
                  allow(false);
                }}
              >
                <Icon />
                {card}
              </button>
            );
          })}
        </div>
        {category && (
          <div className="panel mint" role="status">
            <h1>{category}</h1>
            <p>My communication preference · {profile.communication}</p>
            <button className="secondary" onClick={() => choose("")}>
              Hide card
            </button>
          </div>
        )}
      </div>
      <div className="stack">
        {category && (
          <form
            className="panel"
            onSubmit={(e) => {
              e.preventDefault();
              perform(async () => {
                const signature = JSON.stringify([
                  trip.start,
                  category,
                  message,
                ]);
                if (submission.current?.signature !== signature)
                  submission.current = { signature, id: crypto.randomUUID() };
                await call("/checkin", {
                  request_id: submission.current.id,
                  zone: trip.start,
                  category,
                  message,
                  consent,
                });
                submission.current = null;
                allow(false);
                edit("");
                choose("");
              });
            }}
          >
            <h2>Ask for help</h2>
            <p>
              At {venue.zones[trip.start].name} · {category}
            </p>
            <label>
              Optional message
              <textarea
                maxLength="240"
                value={message}
                onChange={(e) => edit(e.target.value)}
              />
            </label>
            <label>
              <input
                type="checkbox"
                checked={consent}
                onChange={(e) => allow(e.target.checked)}
              />
              Share my anonymous ID, location, card and message with the
              simulated team.
            </label>
            <button disabled={busy || !consent}>Send request</button>
          </form>
        )}
        <h2>My requests</h2>
        {pageControls(requests, "requests")}
        {!requests.length && <p>No requests sent.</p>}
        <div aria-live="polite" className="stack">
          {requests.map((r) => (
            <section className="panel" key={r.id}>
              <strong>
                {r.category} · {r.status}
              </strong>
              <p>
                {venue.zones[r.zone].name} ·{" "}
                {new Date(r.created * 1000).toLocaleTimeString()}
              </p>
              {r.suggestion ? (
                <>
                  <p>At submission · {r.suggestion.route.names.join(" → ")}</p>
                  <button onClick={() => go(r.suggestion.zone.id)}>
                    Check live route
                  </button>
                </>
              ) : (
                ["Need quiet space", "Help me exit"].includes(r.category) && (
                  <p>No suitable walk found. Contact event staff.</p>
                )
              )}
            </section>
          ))}
        </div>
      </div>
    </div>
  );
}
function Journey({ events, venue, perform, call, busy, go }) {
  const selected = events.filter((e) => e.selected).map((e) => e.zone);
  const [only, filter] = useState(false);
  return (
    <div className="stack">
      <div className="actions">
        <button className="secondary" onClick={() => filter(!only)}>
          {only ? "Full schedule" : "My plan (" + selected.length + ")"}
        </button>
        <Link className="textlink" to="/quiet">
          Plan a quiet break
        </Link>
      </div>
      {only && !selected.length && (
        <p>Add activities from the full schedule.</p>
      )}
      {events
        .filter((e) => !only || e.selected)
        .map((e) => (
          <section className="panel timeline" key={e.zone}>
            <h2>
              {e.time} · {e.title}
            </h2>
            <p>
              {venue.zones[e.zone].description} ·{" "}
              {e.minutes != null
                ? e.minutes +
                  " min from previous planned stop or current location"
                : "Walk unavailable"}
            </p>
            <strong>Expect {e.expect.toLowerCase()}.</strong>
            {e.warning && <div className="warning">{e.warning}</div>}
            <div className="actions">
              <button
                disabled={busy}
                onClick={() =>
                  perform(() =>
                    call(
                      "/journey",
                      {
                        selected: e.selected
                          ? selected.filter((k) => k !== e.zone)
                          : [...selected, e.zone],
                      },
                      "PATCH",
                    ),
                  )
                }
              >
                {e.selected ? "Remove from plan" : "Add to plan"}
              </button>
              <button className="secondary" onClick={() => go(e.zone)}>
                View walk
              </button>
              {e.zone !== "cocoa" && (
                <button className="clear" onClick={() => go("cocoa")}>
                  Quieter option · Cocoa Alley
                </button>
              )}
            </div>
          </section>
        ))}
    </div>
  );
}
export default function Attendee(props) {
  const { page, venue, trip, setTrip, nav, quiet } = props;
  const go = (end) => {
    setTrip({ ...trip, end });
    nav("/navigate");
  };
  if (page === "navigate") return <Walk {...props} />;
  if (["settings", "passport"].includes(page)) return <Passport {...props} />;
  return (
    <div className="stack">
      <div className="location">
        <SelectZone
          venue={venue}
          value={trip.start}
          change={(start) => setTrip({ ...trip, start })}
        />
      </div>
      {page === "assist" ? (
        <Assist {...props} go={go} />
      ) : page === "journey" ? (
        <Journey {...props} go={go} />
      ) : (
        <>
          {!quiet[0].route.available && (
            <p className="warning">
              No quiet space available by a suitable route. Please check with
              staff.
            </p>
          )}
          <div className="grid2">
            {quiet.map(({ zone: z, route: r, places }, i) => (
              <section className="panel" key={z.id}>
                <h2>{z.name}</h2>
                <strong>
                  {r.available
                    ? i
                      ? "Alternative"
                      : "Recommended"
                    : "Unavailable"}
                </strong>
                <p>
                  {z.description} · {z.accessible ? "Step-free" : "Steps"}
                </p>
                <p>
                  {pct(z.ratio)} occupied · {places} free · {z.noise} dB
                </p>
                {r.available && (
                  <>
                    <Stats r={r} />
                    <p>{r.explanation}</p>
                    <button onClick={() => go(z.id)}>View route</button>
                  </>
                )}
              </section>
            ))}
          </div>
        </>
      )}
    </div>
  );
}

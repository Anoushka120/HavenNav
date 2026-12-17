import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  BrowserRouter,
  NavLink,
  useLocation,
  useNavigate,
  Link,
} from "react-router-dom";
import {
  Map,
  Leaf,
  CalendarDays,
  Settings,
  HeartHandshake,
  Volume1,
  LogOut,
  X,
} from "lucide-react";
import "@fontsource-variable/dm-sans";
import "@fontsource/fraunces/500.css";
import "@fontsource/fraunces/500-italic.css";
import "./style.css";
import Winter, { Brand } from "./Winter";
import Attendee from "./Attendee";
const Organizer = React.lazy(() => import("./Organizer"));
import { api } from "./api";

const pages = {
  navigate: ["Live navigation", Map],
  passport: ["Sensory Passport", Leaf],
  quiet: ["Quiet spaces", Volume1],
  journey: ["My Festive Journey", CalendarDays],
  assist: ["CalmAssist", HeartHandshake],
  settings: ["Settings", Settings],
};
function App() {
  const page = useLocation().pathname.slice(1);
  const nav = useNavigate();
  const org = page === "organizer";
  const role = org ? "organizer" : "attendee";
  const [auth, setAuth] = useState(0);
  const token = sessionStorage.getItem(role);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [trip, setTrip] = useState({ start: "gate", end: "market" });
  const [data, setData] = useState(null);
  const [access, setAccess] = useState(false);
  const [prefs, setPrefs] = useState(() => {
    try {
      return JSON.parse(localStorage.access || "{}") || {};
    } catch {
      return {};
    }
  });
  const revision = useRef(0);
  const [cursors, setCursors] = useState({});
  function pageControls(items, key) {
    const cursor = cursors[key];
    if (!cursor && !items.nextCursor) return null;
    return (
      <div className="actions">
        {cursor && (
          <button
            className="secondary"
            onClick={() => setCursors({ ...cursors, [key]: null })}
          >
            Latest records
          </button>
        )}
        {items.nextCursor && (
          <button
            className="secondary"
            onClick={() => setCursors({ ...cursors, [key]: items.nextCursor })}
          >
            Older records
          </button>
        )}
      </div>
    );
  }
  const call = (path, body, method) => api(path, body, method, role);
  function preferences(p) {
    const options = { motion: p.motion, contrast: p.contrast };
    localStorage.access = JSON.stringify(options);
    setPrefs(options);
  }
  async function perform(action) {
    if (busy) return;
    setBusy(true);
    setError("");
    revision.current++;
    try {
      await action();
      setAuth((v) => v + 1);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  function enter(target, password) {
    perform(async () => {
      if (!token) {
        const result = await call("/auth/login", { role, password });
        sessionStorage.setItem(role, result.token);
      }
      setData(null);
      nav(target);
    });
  }
  useEffect(() => {
    setError("");
    setCursors((old) => (Object.keys(old).length ? {} : old));
    window.scrollTo(0, 0);
  }, [page]);
  useEffect(() => {
    if (!page || !token) return;
    let cancelled = false,
      timer;
    async function load() {
      const turn = ++revision.current;
      try {
        const venue = await call("/venue");
        const extra = org
          ? {
              alerts: "/organizer/alerts",
              requests: "/organizer/checkins",
              analytics: "/organizer/analytics",
            }
          : {
              profile: "/profiles/me",
              ...(page === "navigate"
                ? { route: "/route", bookings: "/reservations/me" }
                : page === "journey"
                  ? { events: "/journey?start=" + trip.start }
                  : page === "quiet"
                    ? { quiet: "/quiet-spaces?start=" + trip.start }
                    : page === "assist"
                      ? { requests: "/checkins/me" }
                      : {}),
            };
        const entries = await Promise.all(
          Object.entries(extra).map(async ([k, url]) => [
            k,
            await call(
              cursors[k] ? url + "?before=" + cursors[k] : url,
              k === "route" ? trip : undefined,
            ),
          ]),
        );
        if (cancelled || turn !== revision.current) return;
        const next = {
          venue,
          ...Object.fromEntries(entries),
          page,
          trip,
          auth,
          cursors,
        };
        if (next.route && next.route.version !== venue.version) {
          // Don't draw a route computed after a change on top of the preceding graph.
          next.venue = await call("/venue");
          if (
            cancelled ||
            turn !== revision.current ||
            next.venue.version !== next.route.version
          )
            return;
        }
        setData((old) =>
          old?.venue.version > next.venue.version && old.page === page
            ? old
            : next,
        );
        setError((e) => (e.startsWith("Offline") ? "" : e));
      } catch (e) {
        if (!cancelled && turn === revision.current)
          setError(
            "Offline or unable to refresh. Displayed conditions may be old. " +
              e.message,
          );
      } finally {
        if (!cancelled) timer = setTimeout(load, 4000);
      }
    }
    load();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [page, trip, auth, token, cursors]);
  function signout() {
    perform(async () => {
      await call("/auth/logout", {});
      sessionStorage.removeItem(role);
      setCursors({});
      setData(null);
      nav(org ? "/organizer" : "/", { replace: true });
    });
  }
  const ready = data?.page === page && data?.trip === trip;
  const common = {
    ...data,
    call,
    busy: busy || (data && (data.auth !== auth || data.cursors !== cursors)),
    perform,
    trip,
    setTrip,
    nav,
    preferences,
    pageControls,
  };
  return (
    <div
      className={
        (prefs.contrast ? "contrast " : "") + (prefs.motion ? "still" : "")
      }
    >
      {error && (
        <div role="alert" className="error">
          {error}
          <button aria-label="Dismiss error" onClick={() => setError("")}>
            <X />
          </button>
        </div>
      )}
      {!page ? (
        <Winter enter={enter} adjust={() => setAccess(true)} />
      ) : (
        <>
          <a href="#content" className="skip">
            Skip to content
          </a>
          <header className="top">
            <Brand />
            {!org && (
              <nav>
                {Object.entries(pages).map(([path, [name, Icon]]) => (
                  <NavLink key={path} to={"/" + path}>
                    <Icon size={18} />
                    {path === "journey"
                      ? "Journey"
                      : path === "navigate"
                        ? "Navigate"
                        : name}
                  </NavLink>
                ))}
              </nav>
            )}
            {token ? (
              <button onClick={signout} className="clear" aria-label="Sign out">
                <LogOut size={20} />
              </button>
            ) : (
              <Link to="/">Home</Link>
            )}
          </header>
          <main className="shell" id="content">
            <div className="flex justify-between items-center flex-wrap gap-3 mb-6">
              <h1>
                {org
                  ? "Command Center"
                  : pages[page]?.[0] || "Page unavailable"}
              </h1>
              <span className="tag">Simulated · Winter Wonderland</span>
            </div>
            {!org && !pages[page] ? (
              <Link to="/">Return home</Link>
            ) : !token ? (
              <form
                className="panel narrow"
                onSubmit={(e) => {
                  e.preventDefault();
                  enter("/" + page, e.target.password?.value);
                }}
              >
                <h2>{org ? "Organizer sign in" : "Explore anonymously"}</h2>
                {org ? (
                  <label>
                    Local organizer password
                    <input
                      type="password"
                      name="password"
                      autoComplete="current-password"
                      required
                    />
                  </label>
                ) : (
                  <p>
                    Save your preferences and walks in this tab. Signing out
                    ends access to this anonymous session.
                  </p>
                )}
                <button disabled={busy}>{org ? "Sign in" : "Continue"}</button>
              </form>
            ) : !ready ? (
              <p role="status">Loading festival conditions…</p>
            ) : (
              <>
                {Object.values(data.venue.zones).some(
                  (z) => z.risk === "UNKNOWN",
                ) && (
                  <p className="warning">
                    Stale simulation data. Check with event staff before
                    walking.
                  </p>
                )}
                {org ? (
                  <React.Suspense fallback="Loading dashboard…">
                    <Organizer {...common} />
                  </React.Suspense>
                ) : (
                  <Attendee {...common} page={page} />
                )}
              </>
            )}
            <footer>
              All readings and staff interactions are simulated. For urgent
              help, contact on-site staff directly.
            </footer>
          </main>
        </>
      )}
      {access && (
        <dialog
          ref={(d) => {
            if (d && !d.open) d.showModal();
          }}
          onCancel={() => setAccess(false)}
        >
          <div className="panel">
            <h2>Accessibility</h2>
            {["contrast", "motion"].map((k) => (
              <label key={k}>
                <input
                  type="checkbox"
                  checked={!!prefs[k]}
                  onChange={() => preferences({ ...prefs, [k]: !prefs[k] })}
                />
                {k === "motion" ? "Reduce motion" : "High contrast"}
              </label>
            ))}
            <button onClick={() => setAccess(false)}>Done</button>
          </div>
        </dialog>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")).render(
  <BrowserRouter>
    <App />
  </BrowserRouter>,
);

import { Link } from "react-router-dom";
import {
  ArrowRight,
  Map,
  Leaf,
  HeartHandshake,
  Compass,
  PanelsTopLeft,
  Snowflake,
  Settings2,
} from "lucide-react";
const series = (n, f) =>
  Array.from({ length: n }, (_, i) => <g key={i}>{f(i)}</g>);
function Pine({ x, y, s = 1, tone = "#215953", lit = false }) {
  return (
    <g transform={"translate(" + x + " " + y + ") scale(" + s + ")"}>
      <path d="M-3 -35h6v36h-6z" fill="#493f35" />
      {series(4, (i) => (
        <g
          transform={
            "translate(0 " + (-28 - i * 20) + ") scale(" + (1 - i * 0.15) + ")"
          }
        >
          <path d="M0 -60L-34 15Q0 25 34 15Z" fill={tone} />
          <path
            d="M0 -60L-29 4L-13 -5L-8 2L0 -8L22 -1Z"
            fill="#dfefea"
            opacity=".9"
          />
          {lit &&
            series(6, (j) => (
              <circle
                cx={j * 9 - 23}
                cy={4 + 7 * Math.sin(j * 0.6)}
                r="2.3"
                fill="#ffe299"
              />
            ))}
        </g>
      ))}
    </g>
  );
}
function Cabin({ x, y, s = 1, c = "#964b39" }) {
  return (
    <g transform={"translate(" + x + " " + y + ") scale(" + s + ")"}>
      <ellipse rx="90" ry="8" fill="#669f9e" opacity=".48" />
      <path fill="#694536" d="M-61 0v-56h120V0Z" />
      <path fill={c} d="M-61 0v-53l36-37 36 37V0Z" />
      <path d="M-25 -92H29L70 -48H10Z" fill="#ccdfdc" />
      <path d="M31 -78v-24h10v34" fill="#884f40" />
      <path
        d="M-70 -46L-25 -92H30L68 -50H10L-25 -92"
        fill="none"
        stroke="#fcfaf0"
        strokeWidth="9"
        strokeLinejoin="round"
        strokeLinecap="round"
      />
      <path d="M-43 0v-37h20V0" fill="#47372d" />
      {series(4, (i) => (
        <g transform={"translate(" + (-12 + i * 19) + " -36)"}>
          <rect width="13" height="21" rx="1" fill="#ffd88e" />
          <path d="M6 0v21M0 10h13" stroke="#955c39" />
        </g>
      ))}
      <circle cx="-25" cy="-60" r="7" fill="#ffdc8d" />
      {series(13, (i) => (
        <circle cx={i * 10 - 60} cy="-43" r="2" fill="#ffdf8a" />
      ))}
    </g>
  );
}
function Scene() {
  return (
    <svg
      className="winter"
      viewBox="0 0 1440 660"
      preserveAspectRatio="xMidYMax slice"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="sky" x2="0" y2="1">
          <stop stopColor="#103d3a" />
          <stop offset=".55" stopColor="#296763" />
          <stop offset=".85" stopColor="#f5d5ab" />
        </linearGradient>
        <linearGradient id="snow" x2=".25" y2="1">
          <stop stopColor="#afcfce" />
          <stop offset="1" stopColor="#f8f5ee" />
        </linearGradient>
        <radialGradient id="halo">
          <stop stopColor="#ffeda1" stopOpacity=".55" />
          <stop offset="1" stopColor="#ffeda1" stopOpacity="0" />
        </radialGradient>
      </defs>
      <rect width="1440" height="660" fill="url(#sky)" />
      {series(195, (i) => (
        <circle
          cx={(i * 137.52) % 1440}
          cy={(i * i * 43.17) % 480}
          r={(i % 4) * 0.46 + 0.48}
          fill="#fffbe1"
          opacity={(i % 3) * 0.2 + 0.35}
        />
      ))}
      {series(19, (i) => (
        <path
          transform={
            "translate(" + ((i * 313) % 1440) + " " + ((i * 149) % 390) + ")"
          }
          fill="#ffedbd"
          d="M0 -7L1 -1 6 0 1 1 0 7 -1 1 -6 0 -1 -1Z"
        />
      ))}
      <circle cx="1150" cy="180" r="113" fill="url(#halo)" />
      <circle cx="1150" cy="180" r="37" fill="#fff0c4" />
      <path
        fill="#64928b"
        d="M0 390L175 222 310 346 366 323 594 489 934 425 1060 295 1090 324 1240 194 1440 355V660H0Z"
      />
      <path
        fill="#b8d4ca"
        d="M90 302L175 222 269 309 215 282 211 298 172 255 152 282 150 270ZM1130 289L1240 194 1370 300 1247 241 1264 277 1232 239 1192 271 1203 248Z"
      />
      <path
        fill="#386e68"
        d="M0 249Q340 390 600 520L799 550Q1100 410 1440 274V660H0Z"
      />
      {series(90, (i) => (
        <Pine
          x={i * 17}
          y={425 + 86 * Math.sin(i / 28)}
          s={0.27 + (i % 7) * 0.075}
          tone="#30645f"
        />
      ))}
      <path fill="url(#snow)" d="M0 367Q260 430 640 493T1440 349V660H0Z" />
      <path fill="#fffdf1" d="M0 542Q300 487 614 539T1440 447V660H0Z" />
      <path
        fill="#b7d4d3"
        d="M886 489Q474 550 812 575Q951 592 630 660H947Q1102 590 828 562Q595 541 886 489"
      />
      {series(13, (i) => (
        <Pine x={290 + i * 34} y={490 + i * 4} s={0.55 + (i % 4) * 0.11} />
      ))}
      <Cabin x={504} y={527} s={0.78} />
      <Cabin x={393} y={522} s={1.1} c="#b37747" />
      <Cabin x={935} y={498} s={0.75} />
      <Cabin x={1063} y={493} s={1.15} c="#976139" />
      <Pine x={1182} y={508} s={2.02} lit />
      <Pine x={241} y={527} s={2.22} lit />
      <Cabin x={1265} y={541} s={1.45} />
      <Cabin x={209} y={574} s={1.45} />
      {series(2, (k) => (
        <g transform={k ? "translate(1440 0) scale(-1 1)" : ""}>
          <Pine x={71} y={585} s={3.4} tone="#133f3b" />
          <Pine x={12} y={652} s={2.6} />
          <Pine x={355} y={587} s={1.37} />
          <path
            d="M0 242Q240 504 605 507"
            stroke="#183f39"
            strokeWidth="3"
            fill="none"
          />
          {series(20, (i) => {
            let t = i / 20;
            return (
              <g
                transform={
                  "translate(" +
                  (480 * t + 125 * t * t) +
                  " " +
                  (242 + 524 * t - 259 * t * t) +
                  ")"
                }
              >
                <circle cy="6" r="17" fill="url(#halo)" />
                <circle cy="6" r="4" fill="#ffe3a6" />
              </g>
            );
          })}
        </g>
      ))}
      <path
        fill="#f8f5ee"
        d="M0 577Q220 640 537 624L804 660H0ZM1440 565Q1270 620 1015 622L899 660H1440Z"
      />
    </svg>
  );
}
export function Brand() {
  return (
    <Link className="brand" to="/">
      <Compass size={32} strokeWidth={1.7} />
      HavenNav
    </Link>
  );
}
export default function Winter({ enter, adjust }) {
  return (
    <main>
      <section className="hero">
        <Scene />
        <header>
          <Brand />
          <div className="flex items-center gap-3">
            <button
              className="clear"
              aria-label="Accessibility settings"
              onClick={adjust}
            >
              <Settings2 />
            </button>
            <Link className="glass btn" to="/organizer">
              <PanelsTopLeft size={17} />
              Organizer portal
            </Link>
          </div>
        </header>
        <div className="intro">
          <div className="eyebrow">
            <Snowflake size={18} />
            Winter Wonderland Carnival
          </div>
          <h1>
            Celebrate Freely.
            <br />
            <i>Navigate Comfortably.</i>
          </h1>
          <p>
            Find calmer paths, plan quiet breaks and explore the festival at
            your own pace.
          </p>
          <button className="start" onClick={() => enter("/navigate")}>
            Explore the festival <ArrowRight size={20} />
          </button>
        </div>
      </section>
      <section className="features">
        {[
          [
            Map,
            "Live navigation",
            "Compare the shortest walk with a route tuned to your senses.",
            "navigate",
          ],
          [
            Leaf,
            "Sensory Passport",
            "Choose your comfort levels for noise, crowds and lighting.",
            "passport",
          ],
          [
            HeartHandshake,
            "CalmAssist",
            "Show a communication card or ask the festival team for help.",
            "assist",
          ],
        ].map(([Icon, title, desc, path]) => (
          <button key={path} onClick={() => enter("/" + path)}>
            <span className="icon">
              <Icon />
            </span>
            <div>
              <h2>
                {title} <ArrowRight size={17} />
              </h2>
              <p>{desc}</p>
            </div>
          </button>
        ))}
      </section>
      <footer>
        Simulated festival conditions · For planning and accessibility support
        only
      </footer>
    </main>
  );
}

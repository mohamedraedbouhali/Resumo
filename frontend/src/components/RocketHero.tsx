import type { CSSProperties } from "react";
import { cn } from "../lib/format";

/*
 * Animated version of the logo for the dashboard hero.
 * The logo is split into two layers (public/rocket-body.png, public/rocket-smoke.png) so the
 * exhaust can billow while the rocket floats. Styles and keyframes are in index.css (.rk-*).
 * Sizes use cqw (percent of the hero's width), so the animation scales with the box.
 */

// Exhaust direction (nose → nozzle) and the direction across it, in screen coordinates.
const EXHAUST = { x: -0.656, y: 0.755 };
const ACROSS = { x: 0.755, y: 0.656 };

/** CSS variables for a particle that travels `dist` along the exhaust and drifts `spread` sideways (both in cqw). */
function path(dist: number, spread: number) {
  const dx = EXHAUST.x * dist + ACROSS.x * spread;
  const dy = EXHAUST.y * dist + ACROSS.y * spread;
  return { "--dx": `${dx.toFixed(1)}cqw`, "--dy": `${dy.toFixed(1)}cqw` };
}

// Smoke puffs, behind the drawn cloud: they billow out of its edges. [distance, sideways drift, end scale]
const PUFF_SECONDS = 2.2;
const PUFFS = [
  [40, -9, 1.8], [47, 5, 2.2], [43, -3, 1.6], [51, 10, 2.0], [38, -12, 1.7],
  [45, 1, 2.3], [49, -6, 1.9], [42, 8, 2.1], [46, -1, 1.7],
] as const;

const DOCS = [
  { dist: 40, spread: -9, spin: -220, delay: 0 },
  { dist: 46, spread: 3, spin: 170, delay: -1.3 },
  { dist: 43, spread: 11, spin: -280, delay: -2.6 },
];

// Speed lines streaking past the rocket: offset across the flight path, length (cqw), duration and delay (s).
const LINES = [
  [-38, 22, 1.5, 0], [-24, 16, 1.9, -0.7], [-12, 28, 1.3, -1.1],
  [14, 18, 1.7, -0.3], [26, 24, 2.1, -1.5], [38, 14, 1.6, -0.9],
] as const;

function Doc() {
  return (
    <svg viewBox="0 0 20 24" className="size-full">
      <path d="M3 1.5h9.5l5 5V21a1.5 1.5 0 0 1-1.5 1.5H3A1.5 1.5 0 0 1 1.5 21V3A1.5 1.5 0 0 1 3 1.5Z"
        fill="#4aa3dc" stroke="#16305c" strokeWidth="1.6" strokeLinejoin="round" />
      <path d="M12.5 1.5v5h5" fill="#9bd6f7" stroke="#16305c" strokeWidth="1.6" strokeLinejoin="round" />
      <path d="M5 11h9M5 14.5h9M5 18h6" stroke="#dff2fd" strokeWidth="1.6" strokeLinecap="round" />
    </svg>
  );
}

export default function RocketHero({ className }: { className?: string }) {
  return (
    <div aria-hidden="true" className={cn("rocket-hero pointer-events-none select-none", className)}>
      <div className="relative size-full">
        <div className="rk-layer">
          {LINES.map(([off, len, dur, delay], i) => (
            <span key={i} className="rk-line"
              style={{ "--off": `${off}cqw`, "--len": `${len}cqw`, "--dur": `${dur}s`, "--delay": `${delay}s` } as CSSProperties} />
          ))}
        </div>
        <div className="rk-layer rk-launch">
          <div className="rk-layer rk-float">
            <div className="rk-layer rk-boost">
              <span className="rk-glow" />
              {PUFFS.map(([dist, spread, grow], i) => (
                <span key={i} className="rk-puff"
                  style={{ ...path(dist, spread), "--grow": grow, "--dur": `${PUFF_SECONDS}s`, "--delay": `${(-i * PUFF_SECONDS) / PUFFS.length}s` } as CSSProperties} />
              ))}
              <img src="/rocket-smoke.png" alt="" draggable={false} className="rk-smoke" />
              {DOCS.map((d, i) => (
                <span key={i} className="rk-doc"
                  style={{ ...path(d.dist, d.spread), "--spin": `${d.spin}deg`, "--delay": `${d.delay}s` } as CSSProperties}>
                  <Doc />
                </span>
              ))}
              <img src="/rocket-body.png" alt="" draggable={false} className="rk-body" />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

import { cn } from "../lib/format";

/**
 * Small animated logo: the rocket floats with a pulsing exhaust, and every few seconds it takes off
 * (flies out up-right, then springs back into place). Uses the two layers of the logo
 * (rocket-body / rocket-smoke). Size it with className. Leave empty space above-right of it for the
 * take-off, or pass takeOff={false} to keep it floating in place. Styles: .rocket-mark in index.css.
 */
export default function RocketMark({ className, takeOff = true }: { className?: string; takeOff?: boolean }) {
  return (
    <span aria-hidden="true" className={cn("rocket-mark pointer-events-none block shrink-0 select-none", !takeOff && "rm-no-trip", className)}>
      <span className="rm-trip">
        <span className="rm-float">
          <span className="rm-glow" />
          <img src="/rocket-smoke.png" alt="" draggable={false} className="rm-smoke" />
          <img src="/rocket-body.png" alt="" draggable={false} />
        </span>
      </span>
    </span>
  );
}

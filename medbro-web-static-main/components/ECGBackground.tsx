'use client';

import { useEffect, useRef } from "react";

// ─── Beat pattern ──────────────────────────────────────────────────────────
// ViewBox shows 1000 × 500. Baseline at y=250.
const BEAT: [number, number][] = [
  [0,    250],
  [20,   250],
  // P-wave
  [36,   234],
  [44,   250],
  // PR flat
  [62,   250],
  // Q dip
  [72,   272],
  // R spike
  [82,    18],
  // S dip
  [92,   360],
  // return
  [106,  250],
  // ST flat
  [124,  250],
  // T-wave
  [136,  228],
  [156,  200],
  [176,  228],
  [188,  250],
  [200,  250],
];

const BEATS    = 5;
const BEAT_W   = 200;
const VB_WIDTH = BEATS * BEAT_W; // 1000
const VB_HEIGHT = 500;

// Path spanning exactly the ViewBox width
function buildPath(): string {
  const pts: [number, number][] = [];
  for (let rep = 0; rep < BEATS; rep++) {
    for (const [x, y] of BEAT) {
      pts.push([rep * BEAT_W + x, y]);
    }
  }
  return pts.map(([x, y], i) => `${i === 0 ? "M" : "L"}${x},${y}`).join(" ");
}

const PATH = buildPath();
const SCROLL_PERIOD_MS = 6500; // ms for the pen to draw across the whole screen and wrap back

export default function ECGBackground() {
  const gradRef = useRef<SVGLinearGradientElement>(null);
  const rafRef  = useRef<number>(0);

  useEffect(() => {
    const grad = gradRef.current;
    if (!grad) return;

    let start: number | null = null;

    const tick = (now: number) => {
      if (!start) start = now;
      const elapsed  = (now - start) % SCROLL_PERIOD_MS;
      const progress = elapsed / SCROLL_PERIOD_MS; // 0 → 1, continuously looping

      // Shift the gradient linearly to create the scan-line effect.
      // Because `spreadMethod="repeat"` is set on the gradient, it will
      // continuously wrap back around flawlessly.
      const offsetX = progress * VB_WIDTH;
      grad.setAttribute("gradientTransform", `translate(${offsetX}, 0)`);

      rafRef.current = requestAnimationFrame(tick);
    };

    rafRef.current = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(rafRef.current);
  }, []);

  return (
      <div
        aria-hidden="true"
        style={{
          position:      "absolute",
          left:          0,
          right:         0,
          top:           "50%",
          transform:     "translateY(-50%)",
          height:        "400px",  // Increased height so it's bigger
          overflow:      "hidden",
          pointerEvents: "none",
          zIndex:        0,
          opacity:       1,      // Opaque as requested
        }}
      >
      <svg
        viewBox={`0 0 ${VB_WIDTH} ${VB_HEIGHT}`}
        preserveAspectRatio="none"
        xmlns="http://www.w3.org/2000/svg"
        style={{ width: "100%", height: "100%", display: "block" }}
      >
        <defs>
          {/* This gradient moves to create the endless heartbeat drawing effect */}
          {/* Opaque peak (drawing head) followed by a transparent gap (erasing) */}
          <linearGradient id="scan-grad" ref={gradRef} x1="0" y1="0" x2={VB_WIDTH} y2="0" gradientUnits="userSpaceOnUse" spreadMethod="repeat">
            <stop offset="0%"    stopColor="white" stopOpacity="0"/>
            <stop offset="15%"   stopColor="white" stopOpacity="0.1"/>
            <stop offset="85%"   stopColor="white" stopOpacity="1"/>     {/* Lead peak */}
            <stop offset="86%"   stopColor="white" stopOpacity="0"/>     {/* Instant drop to clear gap */}
            <stop offset="100%"  stopColor="white" stopOpacity="0"/>
          </linearGradient>

          <mask id="scan-mask">
            <rect x="0" y="0" width={VB_WIDTH} height={VB_HEIGHT} fill="url(#scan-grad)" />
          </mask>
        </defs>

        {/* Ghost background trace */}
        <path d={PATH} fill="none" stroke="#09A9B9" strokeOpacity="0.1" strokeWidth="2" />

        {/* Active scanning line (solid opaque #09A9B9 without glow) */}
        <g mask="url(#scan-mask)">
          <path d={PATH} fill="none" stroke="#09A9B9" strokeOpacity="1" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" />
        </g>
      </svg>
    </div>
  );
}

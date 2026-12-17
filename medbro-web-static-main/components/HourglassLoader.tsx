"use client";

import { motion } from "framer-motion";

// ─── Constants ────────────────────────────────────────────────────────────────
const CX = 150;
const CY = 150;
const R = 130;
const CIRCUMFERENCE = 2 * Math.PI * R; // ≈ 817

const GLASS_DUR = 3; // seconds per full sand cycle

// ─── Paths ───────────────────────────────────────────────────────────────────
const HOURGLASS_PATH =
  "M150,150 C60,85 240,85 150,150 C60,215 240,215 150,150 Z";
const FRAME_INNER =
  "M100,97 L200,97 M100,203 L200,203 M110,97 L110,142 M110,158 L110,200 M190,97 L190,142 M190,158 L190,200";
const FRAME_CAPS = "M100,97 L200,97 M100,203 L200,203";

// ─── Flip: hold at 0° for 80% of cycle, then rotate to 180° ──────────────────
const flipVariants = {
  animate: {
    rotate: [0, 0, 180],
    transition: {
      duration: GLASS_DUR,
      times: [0, 0.8, 1],
      ease: ["linear", "easeInOut"] as any,
      repeat: Infinity,
    },
  },
};

// ─── Clock Ring ───────────────────────────────────────────────────────────────
function ClockRing() {
  return (
    <g>
      <circle
        cx={CX}
        cy={CY}
        r={R}
        fill="transparent"
        stroke="#1b2a38"
        strokeWidth={18}
      />
      
      {/* Making the inner fill transparent or a matching teal so it fits the medical theme better, 
          but User provided specific hexes, so keeping #2c3e50 unless it looks bad */}
      <circle cx={CX} cy={CY} r={115} fill="#2c3e50" />

      <defs>
        <linearGradient id="clockGrad" x1="0%" y1="0%" x2="100%" y2="0%">
          <stop offset="0%" stopColor="#1b2a38" />
          <stop offset="60%" stopColor="#4a90a4" />
          <stop offset="100%" stopColor="#add8e6" />
        </linearGradient>
      </defs>

      <motion.circle
        cx={CX}
        cy={CY}
        r={R}
        fill="transparent"
        stroke="url(#clockGrad)"
        strokeWidth={18}
        strokeLinecap="butt"
        strokeDasharray={CIRCUMFERENCE}
        style={{
          rotate: "-90deg",
          transformOrigin: `${CX}px ${CY}px`,
        }}
        animate={{
          strokeDashoffset: [CIRCUMFERENCE, 0],
        }}
        transition={{
          duration: GLASS_DUR,
          ease: "linear",
          repeat: Infinity,
        }}
      />

      <motion.circle
        cx={CX}
        cy={CY}
        r={R}
        fill="transparent"
        stroke="#add8e6"
        strokeWidth={18}
        strokeLinecap="round"
        strokeDasharray={`6 ${CIRCUMFERENCE}`}
        style={{
          rotate: "-90deg",
          transformOrigin: `${CX}px ${CY}px`,
        }}
        animate={{
          strokeDashoffset: [CIRCUMFERENCE, 0],
        }}
        transition={{
          duration: GLASS_DUR,
          ease: "linear",
          repeat: Infinity,
        }}
      />
    </g>
  );
}

// ─── Upper sand ─────────────────────────────────────────────────
function UpperSand() {
  return (
    <motion.polygon
      fill="#2c3e50"
      animate={{
        points: [
          "120,125 180,125 150,147",
          "150,150 150,150 150,150",
          "150,150 150,150 150,150",
        ],
      }}
      transition={{
        duration: GLASS_DUR,
        times: [0, 0.75, 1],
        ease: "linear",
        repeat: Infinity,
      }}
    />
  );
}

// ─── Falling sand dotted line ─────────────────────────────────────────────────
function FallingSand() {
  return (
    <motion.path
      strokeLinecap="round"
      strokeDasharray="1,4"
      strokeWidth={2}
      fill="none"
      animate={{
        d: [
          "M150,150 L150,198",
          "M150,150 L150,198",
          "M150,198 L150,198",
          "M150,195 L150,195",
        ],
        strokeDashoffset: [200, 1, 1, 1],
        stroke: ["#2c3e50", "#2c3e50", "rgba(44, 62, 80, 0)", "rgba(44, 62, 80, 0)"],
      }}
      transition={{
        duration: GLASS_DUR,
        times: [0, 0.65, 0.9, 1],
        ease: "linear",
        repeat: Infinity,
      }}
    />
  );
}

// ─── Lower sand pile ────────────────────
function LowerSand() {
  return (
    <motion.g
      style={{ transformOrigin: `${CX}px ${CY}px` }}
      variants={flipVariants}
      animate="animate"
    >
      <motion.path
        d="M150,180 L180,190 A28,10 0 1,1 120,190 L150,180 Z"
        fill="#2c3e50"
        stroke="rgba(0,0,0,0)"
        strokeWidth={5}
        animate={{ y: [15, 0, 0] }}
        transition={{
          duration: GLASS_DUR,
          times: [0, 0.65, 1],
          ease: "linear",
          repeat: Infinity,
        }}
      />
    </motion.g>
  );
}

// ─── Exported Component ─────────────────────────────────────────────────────────────────────
export default function HourglassLoader() {
  return (
    <div className="flex items-center justify-center">
      <svg
        width={300}
        height={300}
        viewBox="0 0 300 300"
        xmlns="http://www.w3.org/2000/svg"
        className="w-40 h-40 md:w-52 md:h-52 drop-shadow-lg"
      >
        <ClockRing />

        <motion.path
          d={HOURGLASS_PATH}
          stroke="white"
          strokeWidth={5}
          fill="white"
          style={{ transformOrigin: `${CX}px ${CY}px` }}
          variants={flipVariants}
          animate="animate"
        />

        <motion.path
          d={FRAME_INNER}
          stroke="lightblue"
          strokeWidth={6}
          strokeLinecap="round"
          fill="none"
          style={{ transformOrigin: `${CX}px ${CY}px` }}
          variants={flipVariants}
          animate="animate"
        />

        <UpperSand />
        <FallingSand />
        <LowerSand />

        <motion.path
          d={HOURGLASS_PATH}
          stroke="white"
          strokeWidth={5}
          fill="transparent"
          style={{ transformOrigin: `${CX}px ${CY}px` }}
          variants={flipVariants}
          animate="animate"
        />

        <motion.path
          d={FRAME_CAPS}
          stroke="lightblue"
          strokeWidth={6}
          strokeLinecap="round"
          fill="none"
          style={{ transformOrigin: `${CX}px ${CY}px` }}
          variants={flipVariants}
          animate="animate"
        />
      </svg>
    </div>
  );
}

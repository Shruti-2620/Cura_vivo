/* Original still-life illustrations for CURA, drawn in SVG. They take the place of photography. */

/** whole shows the full drawing in a wide frame; otherwise it fills the frame like a photo. */
const frame = (whole?: boolean) => ({ preserveAspectRatio: whole ? "xMidYMid meet" : "xMidYMid slice", className: "block h-full w-full overflow-visible", role: "img" });

function Capsule({ x, y, r, a, b, s = 1 }: { x: number; y: number; r: number; a: string; b: string; s?: number }) {
  return (
    <g transform={`translate(${x} ${y}) rotate(${r}) scale(${s})`}>
      <path d="M-62 0a30 30 0 0 1 30-30H0v60h-32a30 30 0 0 1-30-30Z" fill={a} />
      <path d="M0-30h32a30 30 0 0 1 0 60H0Z" fill={b} />
      <path d="M-40-17h70" stroke="#fff" strokeOpacity=".5" strokeWidth="7" strokeLinecap="round" />
    </g>
  );
}

function Leaf({ x, y, r, s = 1, c = "#4f9a63" }: { x: number; y: number; r: number; s?: number; c?: string }) {
  return (
    <g transform={`translate(${x} ${y}) rotate(${r}) scale(${s})`}>
      <path d="M0 0C10-50 60-80 120-70 110-20 60 12 0 0Z" fill={c} />
      <path d="M0 0C40-22 78-46 112-64" stroke="#fff" strokeOpacity=".45" strokeWidth="2.5" fill="none" />
    </g>
  );
}

/** Glass bottles and a sprig on pale marble. */
export function BottleArt({ whole }: { whole?: boolean }) {
  return (
    <svg viewBox="0 0 470 700" {...frame(whole)} aria-label="Two medicine bottles with green leaves">
      <defs>
        <linearGradient id="b-bg" x2="0" y2="1"><stop stopColor="#dfe3e4" /><stop offset=".62" stopColor="#f1f2f1" /><stop offset=".63" stopColor="#fbfbfa" /><stop offset="1" stopColor="#e9ebea" /></linearGradient>
        <linearGradient id="b-red"><stop stopColor="#8e1b2d" /><stop offset=".35" stopColor="#d2384a" /><stop offset="1" stopColor="#a41f33" /></linearGradient>
        <linearGradient id="b-glass"><stop stopColor="#fff" stopOpacity=".85" /><stop offset=".4" stopColor="#fff" stopOpacity=".25" /><stop offset="1" stopColor="#b9c4c5" stopOpacity=".6" /></linearGradient>
        <filter id="b-blur"><feGaussianBlur stdDeviation="14" /></filter>
      </defs>
      <rect x="-900" width="2270" height="700" fill="url(#b-bg)" />
      <ellipse cx="260" cy="622" rx="190" ry="20" fill="#59666a" opacity=".28" filter="url(#b-blur)" />
      <g>
        <path d="M112 300h150c26 12 38 34 38 64v220c0 22-14 36-36 36H110c-22 0-36-14-36-36V364c0-30 12-52 38-64Z" fill="url(#b-red)" />
        <path d="M112 300h150c26 12 38 34 38 64v30H74v-30c0-30 12-52 38-64Z" fill="url(#b-glass)" />
        <rect x="126" y="206" width="122" height="96" rx="8" fill="#fafafa" /><path d="M126 232h122M126 254h122M126 276h122" stroke="#d8dddd" strokeWidth="3" />
        <rect x="74" y="432" width="226" height="124" fill="#fdfcf9" />
        <path d="M187 462v64M155 494h64" stroke="#28724f" strokeWidth="15" strokeLinecap="round" />
        <path d="M98 350c-6 70-4 150 0 236" stroke="#fff" strokeOpacity=".55" strokeWidth="11" strokeLinecap="round" fill="none" />
      </g>
      <g>
        <path d="M318 430h88c14 8 20 22 20 40v120c0 18-10 30-28 30h-72c-18 0-28-12-28-30V470c0-18 6-32 20-40Z" fill="#f3b24b" />
        <path d="M318 430h88c14 8 20 22 20 40v34H298v-34c0-18 6-32 20-40Z" fill="url(#b-glass)" />
        <rect x="326" y="374" width="72" height="58" rx="6" fill="#434c4e" />
        <path d="M314 486c-3 40-2 72 0 104" stroke="#fff" strokeOpacity=".6" strokeWidth="8" strokeLinecap="round" fill="none" />
      </g>
      <Leaf x={196} y={210} r={-78} s={1.3} /><Leaf x={190} y={206} r={-28} s={1.15} c="#3b8455" /><Leaf x={184} y={208} r={-132} s={1.05} c="#6db37d" />
      <Capsule x={58} y={606} r={-14} a="#d2384a" b="#fff" s={0.8} /><Capsule x={424} y={616} r={18} a="#28724f" b="#f7f7f7" s={0.75} />
    </svg>
  );
}

/** A patient file tied like a gift, on deep red. */
export function RecordArt({ whole }: { whole?: boolean }) {
  return (
    <svg viewBox="0 0 470 700" {...frame(whole)} aria-label="A health record tied with a red ribbon">
      <defs>
        <linearGradient id="r-bg" x2="1" y2="1"><stop stopColor="#c02a38" /><stop offset="1" stopColor="#951a28" /></linearGradient>
        <filter id="r-sh" x="-30%" y="-30%" width="160%" height="160%"><feDropShadow dx="0" dy="22" stdDeviation="22" floodColor="#4a0a12" floodOpacity=".5" /></filter>
        <clipPath id="r-clip"><rect x="-150" y="-215" width="300" height="430" rx="6" /></clipPath>
      </defs>
      <rect x="-900" width="2270" height="700" fill="url(#r-bg)" />
      <circle cx="80" cy="90" r="190" fill="#fff" opacity=".05" />
      <g transform="translate(240 372) rotate(-11)" filter="url(#r-sh)">
        <rect x="-138" y="-203" width="300" height="430" rx="6" fill="#eadfce" />
        <g clipPath="url(#r-clip)">
          <rect x="-150" y="-215" width="300" height="430" fill="#fdfbf6" />
          <Capsule x={-95} y={-150} r={24} a="#e4573d" b="#f7c9a5" /><Leaf x={-30} y={-110} r={-18} s={0.9} />
          <Capsule x={95} y={-60} r={-38} a="#28724f" b="#a9d3b0" /><Leaf x={-135} y={-20} r={-10} s={0.95} c="#79b65e" />
          <Capsule x={-40} y={32} r={62} a="#f0a431" b="#fbe3b0" /><Leaf x={40} y={72} r={4} s={1} c="#3b8455" />
          <Capsule x={-100} y={140} r={-16} a="#b8325a" b="#f2c1cf" /><Capsule x={88} y={160} r={34} a="#e4573d" b="#fff0e6" /><Leaf x={-30} y={196} r={-30} s={0.8} c="#79b65e" />
          <circle cx="20" cy="-170" r="17" fill="#f0a431" /><circle cx="112" cy="36" r="13" fill="#b8325a" /><circle cx="-128" cy="66" r="12" fill="#28724f" />
        </g>
        <path d="M-12-215h30v430h-30z" fill="#c9182c" /><path d="M-150-30h300v30h-300z" fill="#b61326" />
        <path d="M3-15C-60-92-118-60-96-20-84 2-34 0 3-15Z" fill="#d7263b" /><path d="M3-15C62-96 124-66 104-24 92-2 42-2 3-15Z" fill="#e0364a" />
        <path d="M3-15c-20 40-52 70-84 84l34 14C-18 56-2 22 3-15Zm0 0c16 44 44 76 78 92l-36 12C20 60 6 24 3-15Z" fill="#c9182c" />
        <circle cx="3" cy="-15" r="15" fill="#a50f21" />
      </g>
    </svg>
  );
}

/** The timeline on a phone, on a light grey set. */
export function PhoneArt({ whole }: { whole?: boolean }) {
  const rows = [["12 May", "Heart check", "#28724f"], ["2 Feb", "BP review", "#b4532a"], ["9 Nov", "Vaccination", "#b8325a"], ["1 Aug", "First visit", "#28724f"]];
  return (
    <svg viewBox="0 0 470 700" {...frame(whole)} aria-label="A phone showing a medical history timeline">
      <defs>
        <linearGradient id="p-bg" x2="0" y2="1"><stop stopColor="#eceeee" /><stop offset=".74" stopColor="#f7f7f7" /><stop offset=".75" stopColor="#fff" /><stop offset="1" stopColor="#e6e8e8" /></linearGradient>
        <filter id="p-sh" x="-40%" y="-20%" width="190%" height="150%"><feDropShadow dx="26" dy="26" stdDeviation="24" floodColor="#434c4e" floodOpacity=".32" /></filter>
      </defs>
      <rect x="-900" width="2270" height="700" fill="url(#p-bg)" />
      <g filter="url(#p-sh)"><rect x="106" y="92" width="258" height="520" rx="40" fill="#434c4e" /></g>
      <rect x="117" y="103" width="236" height="498" rx="30" fill="#fff" /><rect x="199" y="114" width="72" height="15" rx="8" fill="#434c4e" />
      <text x="140" y="178" fontSize="30" fill="#434c4e" style={{ fontFamily: "var(--font-hepta)", fontWeight: 200 }}>My history</text>
      <rect x="140" y="200" width="56" height="25" rx="13" fill="#28724f" /><rect x="203" y="200" width="100" height="25" rx="13" fill="none" stroke="#434c4e" strokeWidth=".8" />
      <text x="168" y="217" fontSize="12" fill="#fff" textAnchor="middle">All</text><text x="253" y="217" fontSize="12" fill="#434c4e" textAnchor="middle">Prescriptions</text>
      <path d="M150 262v300" stroke="#434c4e" strokeOpacity=".3" />
      {rows.map(([d, t, c], i) => (
        <g key={t} transform={`translate(0 ${262 + i * 82})`}>
          <circle cx="150" cy="0" r="6" fill={c} /><text x="170" y="5" fontSize="12" fill="#656e70">{d}</text><text x="170" y="26" fontSize="18" fill="#434c4e" fontWeight="300">{t}</text>
          <path d="M170 42h150" stroke="#434c4e" strokeOpacity=".2" />
        </g>
      ))}
      <Leaf x={366} y={606} r={-44} s={0.95} c="#3b8455" /><Leaf x={372} y={612} r={-8} s={0.85} c="#79b65e" />
      <Capsule x={62} y={602} r={-22} a="#f0a431" b="#fff" s={0.85} />
    </svg>
  );
}

/** Line art for the three features. */
export function FeatureArt({ kind }: { kind: "record" | "curo" | "family" }) {
  return (
    <svg viewBox="0 0 320 250" className="mx-auto block h-[250px] w-full max-w-[320px]" aria-hidden>
      <defs><linearGradient id={`f-${kind}`} x2="0" y2="1"><stop stopColor="#fff" /><stop offset="1" stopColor="#e4e7e7" /></linearGradient></defs>
      <ellipse cx="170" cy="228" rx="112" ry="10" fill="#434c4e" opacity=".12" />
      {kind === "record" && (
        <g><rect x="104" y="34" width="132" height="184" rx="7" fill="#dfe5e1" transform="rotate(5 170 130)" /><rect x="92" y="28" width="132" height="188" rx="7" fill={`url(#f-${kind})`} stroke="#c9cfcf" />
          <path d="M112 62h58M112 88h92M112 106h92M112 124h66" stroke="#9aa3a4" strokeWidth="4" strokeLinecap="round" /><path d="M112 168h20l10-22 14 42 12-28 7 8h29" stroke="#28724f" strokeWidth="5" fill="none" strokeLinejoin="round" strokeLinecap="round" /></g>
      )}
      {kind === "curo" && (
        <g><path d="M70 44h140a24 24 0 0 1 24 24v66a24 24 0 0 1-24 24h-78l-36 32v-32H70a24 24 0 0 1-24-24V68a24 24 0 0 1 24-24Z" fill={`url(#f-${kind})`} stroke="#c9cfcf" />
          <path d="M78 84h120M78 106h84" stroke="#9aa3a4" strokeWidth="5" strokeLinecap="round" />
          <path d="M176 126h84a22 22 0 0 1 22 22v36a22 22 0 0 1-22 22h-6v22l-26-22h-52a22 22 0 0 1-22-22v-36a22 22 0 0 1 22-22Z" fill="#28724f" /><path d="M196 166l16 16 30-32" stroke="#fff" strokeWidth="8" fill="none" strokeLinecap="round" strokeLinejoin="round" /></g>
      )}
      {kind === "family" && (
        <g>{[[104, 103, 52, "#28724f"], [224, 99, 54, "#b4532a"], [140, 154, 31, "#f0a431"], [192, 158, 29, "#b8325a"]].map(([x, y, r, c], i) => (
          <g key={i}><path d={`M${+x - +r * 1.35} 222c0-${+r * 2.2} ${+r * 2.7}-${+r * 2.2} ${+r * 2.7} 0Z`} fill={c as string} /><circle cx={x} cy={y} r={+r * 0.78} fill={`url(#f-${kind})`} stroke="#c9cfcf" /></g>))}</g>
      )}
    </svg>
  );
}

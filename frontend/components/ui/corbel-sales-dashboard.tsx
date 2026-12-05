"use client";
/**
 * ROADGUARD AI — Next.js Dashboard adapted cleanly onto the Corbel visual aesthetic.
 * Backed by FastAPI (api.py) -> YOLOv8n (models/best.pt), Condition Scorer, SQLite & ReportLab.
 */

import {
  useCallback,
  useEffect,
  useId,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type DragEvent,
  type KeyboardEvent as ReactKeyboardEvent,
  type ReactNode,
} from "react";
import {
  AnimatePresence,
  MotionConfig,
  animate,
  motion,
  useMotionValue,
  useMotionValueEvent,
  useReducedMotion,
  useTransform,
} from "motion/react";
import {
  Activity,
  ArrowRight,
  Bell,
  Camera,
  Check,
  Clock,
  Cpu,
  Download,
  FileText,
  Film,
  Globe,
  History,
  Info,
  LayoutGrid,
  MapPin,
  Moon,
  Plus,
  Search,
  Settings,
  SlidersHorizontal,
  Sun,
  Trash2,
  TriangleAlert,
  Upload,
  X,
  type LucideIcon,
} from "lucide-react";
import DamageMapCanvas from "@/components/ui/damage-map-canvas";
import {
  deleteInspectionRecord,
  fetchDashboard,
  fetchInspectionDetail,
  fetchInspections,
  resolveApiUrl,
  runDetection,
  type ConditionLabel,
  type DashboardResponse,
  type DetectResponse,
  type InspectionRecord,
} from "@/lib/roadguard-api";

export type CorbelPalette = "mono" | "pastel" | "ocean" | "sage";
export type CorbelTheme = "light" | "dark";

export interface CorbelDashboardProps {
  storeName?: string;
  ownerName?: string;
  palette?: CorbelPalette;
  theme?: CorbelTheme;
  className?: string;
}

const EXPO: [number, number, number, number] = [0.16, 1, 0.3, 1];
const IN_OUT: [number, number, number, number] = [0.65, 0, 0.35, 1];
const BACK: [number, number, number, number] = [0.22, 1, 0.36, 1];
const CALM: [number, number, number, number] = [0.22, 1, 0.36, 1];

const fmtInt = (n: number) => Math.round(n).toLocaleString("en-US");
const fmtScore = (n: number) => `${n.toFixed(1)}`;
const fmtMap = (n: number) => n.toFixed(3);
const fmtPct = (n: number) => `${Math.round(n)}%`;

function tierDisplay(label: ConditionLabel | string): string {
  if (label === "Good") return "Good";
  if (label === "Moderate") return "Fair";
  if (label === "Poor") return "Critical";
  return label;
}

function tierColorVar(label: ConditionLabel | string): string {
  if (label === "Good") return "var(--cb-up)";
  if (label === "Moderate") return "var(--cb-warn)";
  return "var(--cb-down)";
}

function tierSoftVar(label: ConditionLabel | string): string {
  if (label === "Good") return "var(--cb-up-soft)";
  if (label === "Moderate") return "var(--cb-warn-soft)";
  return "var(--cb-down-soft)";
}

const CLASS_META: Record<string, { name: string; weight: number; hue: number }> = {
  D40: { name: "Pothole", weight: 4, hue: 8 },
  D20: { name: "Alligator Crack", weight: 3, hue: 28 },
  D00: { name: "Longitudinal Crack", weight: 1, hue: 208 },
  D10: { name: "Transverse Crack", weight: 2, hue: 42 },
};

/* =========================================================================
   Styles: Corbel tokens, 4 palettes, glass panes, solid bento tiles & dock
   ========================================================================= */
const STYLE = `
.cb{
  --cb-bg:#e6ecef;--cb-mesh-a:#bcd9f2;--cb-mesh-b:#bfe6d6;--cb-mesh-c:#f6cfc7;
  --cb-glass:rgba(255,255,255,.5);--cb-glass-2:rgba(255,255,255,.66);--cb-glass-3:rgba(255,255,255,.86);--cb-rim:rgba(255,255,255,.82);
  --cb-float:#fbfcfd;--cb-surface:#fbfcfd;--cb-surface-2:rgba(255,255,255,.55);
  --cb-well:rgba(20,32,42,.06);--cb-line:rgba(20,32,42,.09);--cb-line-2:rgba(20,32,42,.16);
  --cb-shadow:0 1px 0 rgba(255,255,255,.7) inset,0 24px 48px -30px rgba(28,60,82,.3);
  --cb-shadow-lift:0 1px 2px rgba(20,32,42,.05),0 14px 30px -16px rgba(28,60,82,.3);
  --cb-shadow-pop:0 24px 60px -18px rgba(20,40,56,.34),0 2px 6px rgba(20,40,56,.08);
  --cb-text:#14202a;--cb-muted:#4c5a65;--cb-faint:#5f6d78;
  --cb-primary:#2a6f9a;--cb-primary-2:#8ec3ea;--cb-primary-ink:#1d5578;--cb-primary-soft:#d6e8f5;
  --cb-pill:#14202a;--cb-on-pill:#f3f7f8;--cb-dock:#14202a;--cb-on-dock:#f3f7f8;
  --cb-sky:#a9d2f1;--cb-mint:#a7e1ca;--cb-coral:#f6b4a3;--cb-lemon:#f1e08f;
  --cb-ocean:#1f4d6a;--cb-oc-1:#a9d2f1;--cb-oc-2:#a7e1ca;--cb-oc-3:#f1e08f;--cb-sat:1;
  --cb-c1:#2a6f9a;--cb-c2:#8ec3ea;--cb-c3:#2f9a7e;--cb-c4:#df7659;--cb-c5:#cf9426;
  --cb-hatch:rgba(42,111,154,.22);--cb-hatch-bg:rgba(42,111,154,.05);
  --cb-heat-0:#e3ebef;--cb-heat-1:#cbe1f0;--cb-heat-2:#98c5e5;--cb-heat-3:#5a9bc8;--cb-heat-4:#2a6f9a;
  --cb-up:#22735c;--cb-up-soft:#d5eee4;--cb-down:#b1412a;--cb-down-soft:#f8e1da;
  --cb-warn:#85580a;--cb-warn-soft:#f5ead2;--cb-sea:#1b6e78;--cb-sea-soft:#d3ecee;
  --background:var(--cb-bg);--foreground:var(--cb-text);--muted-foreground:var(--cb-muted);--border:var(--cb-line);--card:var(--cb-float);
  color-scheme:light;color:var(--cb-text);background:var(--cb-bg);accent-color:var(--cb-primary);
  font-family:'Urbanist','Avenir Next','Avenir','Segoe UI Variable Display','Segoe UI','Helvetica Neue',ui-sans-serif,system-ui,-apple-system,sans-serif;
  font-size:14px;font-weight:500;line-height:1.45;font-variant-numeric:tabular-nums;-webkit-font-smoothing:antialiased;
}
.cb[data-theme="dark"]{
  --cb-bg:#0c1216;--cb-mesh-a:rgba(70,140,200,.32);--cb-mesh-b:rgba(46,160,128,.24);--cb-mesh-c:rgba(230,120,95,.15);
  --cb-glass:rgba(255,255,255,.05);--cb-glass-2:rgba(255,255,255,.085);--cb-glass-3:#1d272e;--cb-rim:rgba(255,255,255,.075);
  --cb-float:#1a242b;--cb-surface:#172129;--cb-surface-2:rgba(255,255,255,.06);
  --cb-well:rgba(255,255,255,.065);--cb-line:rgba(255,255,255,.085);--cb-line-2:rgba(255,255,255,.16);
  --cb-shadow:0 1px 0 rgba(255,255,255,.05) inset,0 24px 48px -30px rgba(0,0,0,.7);
  --cb-shadow-lift:0 1px 2px rgba(0,0,0,.3),0 14px 32px -16px rgba(0,0,0,.75);
  --cb-shadow-pop:0 24px 60px -18px rgba(0,0,0,.7),0 0 0 1px rgba(255,255,255,.08);
  --cb-text:#e8eef1;--cb-muted:#a7b3bb;--cb-faint:#8d9aa3;
  --cb-primary:#79b6e3;--cb-primary-2:#a9d2f1;--cb-primary-ink:#a9d2f1;--cb-primary-soft:rgba(121,182,227,.15);
  --cb-pill:#e8eef1;--cb-on-pill:#0f171c;--cb-dock:rgba(255,255,255,.08);--cb-on-dock:#e8eef1;--cb-ocean:#24597a;
  --cb-c1:#79b6e3;--cb-c2:#b8daf3;--cb-c3:#5fcaa8;--cb-c4:#f09a82;--cb-c5:#e7b552;
  --cb-hatch:rgba(140,195,235,.26);--cb-hatch-bg:rgba(140,195,235,.06);
  --cb-heat-0:#172128;--cb-heat-1:#1d3a50;--cb-heat-2:#27597b;--cb-heat-3:#3e83b4;--cb-heat-4:#8ec3ea;
  --cb-up:#6fd3b0;--cb-up-soft:rgba(111,211,176,.13);--cb-down:#f2937c;--cb-down-soft:rgba(242,147,124,.13);
  --cb-warn:#e8bd62;--cb-warn-soft:rgba(232,189,98,.13);--cb-sea:#6ccbd3;--cb-sea-soft:rgba(108,203,211,.13);
  color-scheme:dark;
}
.cb[data-palette="mono"]{
  --cb-bg:#efefed;--cb-mesh-a:#e1e1de;--cb-mesh-b:#f9f9f7;--cb-mesh-c:#e6e6e3;
  --cb-glass:rgba(255,255,255,.64);--cb-glass-2:rgba(255,255,255,.78);--cb-glass-3:rgba(255,255,255,.94);--cb-rim:rgba(255,255,255,.92);
  --cb-float:#fcfcfb;--cb-surface:#fcfcfb;
  --cb-well:rgba(17,17,17,.06);--cb-line:rgba(17,17,17,.09);--cb-line-2:rgba(17,17,17,.17);
  --cb-shadow:0 1px 0 rgba(255,255,255,.8) inset,0 22px 44px -30px rgba(0,0,0,.22);
  --cb-text:#121212;--cb-muted:#4f4f4c;--cb-faint:#636360;
  --cb-primary:#121212;--cb-primary-2:#a3a39e;--cb-primary-ink:#121212;--cb-primary-soft:#e4e4e1;
  --cb-pill:#121212;--cb-on-pill:#f6f6f4;--cb-dock:#121212;--cb-on-dock:#f6f6f4;
  --cb-sky:#121212;--cb-mint:#ffffff;--cb-lemon:#e2e2de;--cb-coral:#d2d2cd;
  --cb-ocean:#121212;--cb-oc-1:#ffffff;--cb-oc-2:#8e8e89;--cb-oc-3:#cfcfca;
  --cb-c1:#121212;--cb-c2:#b4b4af;--cb-c3:#6a6a66;--cb-c4:#8e8e89;--cb-c5:#c8c8c3;
  --cb-hatch:rgba(0,0,0,.16);--cb-hatch-bg:rgba(0,0,0,.035);
  --cb-heat-0:#e8e8e5;--cb-heat-1:#d0d0cc;--cb-heat-2:#a6a6a1;--cb-heat-3:#696965;--cb-heat-4:#121212;
  --cb-sea:#3f3f3c;--cb-sea-soft:#e4e4e1;--cb-sat:0;
}
.cb[data-palette="mono"][data-theme="dark"]{
  --cb-bg:#0b0b0b;--cb-mesh-a:rgba(255,255,255,.05);--cb-mesh-b:rgba(255,255,255,.025);--cb-mesh-c:rgba(255,255,255,.035);
  --cb-glass:rgba(255,255,255,.045);--cb-glass-2:rgba(255,255,255,.08);--cb-glass-3:#202020;--cb-rim:rgba(255,255,255,.075);
  --cb-float:#1a1a1a;--cb-surface:#161616;
  --cb-well:rgba(255,255,255,.065);--cb-line:rgba(255,255,255,.085);--cb-line-2:rgba(255,255,255,.16);
  --cb-shadow:0 1px 0 rgba(255,255,255,.05) inset,0 24px 48px -30px rgba(0,0,0,.8);
  --cb-text:#ededeb;--cb-muted:#a9a9a5;--cb-faint:#8e8e8a;
  --cb-primary:#ededeb;--cb-primary-2:#6c6c68;--cb-primary-ink:#ffffff;--cb-primary-soft:rgba(255,255,255,.1);
  --cb-pill:#ededeb;--cb-on-pill:#111111;--cb-dock:rgba(255,255,255,.08);--cb-on-dock:#ededeb;
  --cb-sky:#f0f0ee;--cb-mint:#d6d6d2;--cb-lemon:#c2c2bd;--cb-coral:#ababa6;--cb-ocean:#222222;
  --cb-c1:#ededeb;--cb-c2:#6c6c68;--cb-c3:#a9a9a5;--cb-c4:#8e8e8a;--cb-c5:#c4c4bf;
  --cb-hatch:rgba(255,255,255,.2);--cb-hatch-bg:rgba(255,255,255,.04);
  --cb-heat-0:#1a1a1a;--cb-heat-1:#2e2e2e;--cb-heat-2:#4c4c4a;--cb-heat-3:#8a8a86;--cb-heat-4:#ededeb;
  --cb-sea:#c4c4bf;--cb-sea-soft:rgba(255,255,255,.1);
}
.cb[data-palette="ocean"]{
  --cb-bg:#e4ebf0;--cb-mesh-a:#b4d3ef;--cb-mesh-b:#b6e2e6;--cb-mesh-c:#cfe0f3;
  --cb-sky:#9fcbef;--cb-mint:#9fdce0;--cb-lemon:#cfe3f5;--cb-coral:#8fc6d6;
  --cb-ocean:#173f5f;--cb-oc-1:#9fcbef;--cb-oc-2:#9fdce0;--cb-oc-3:#ffffff;
}
.cb[data-palette="ocean"][data-theme="dark"]{
  --cb-bg:#0a1118;--cb-mesh-a:rgba(60,130,200,.34);--cb-mesh-b:rgba(40,160,170,.24);--cb-mesh-c:rgba(90,140,210,.16);
  --cb-ocean:#1e4c70;
}
.cb[data-palette="sage"]{
  --cb-bg:#e9ebe4;--cb-mesh-a:#cfe3c8;--cb-mesh-b:#e6e2c6;--cb-mesh-c:#c9e2d6;
  --cb-primary:#2f6b4f;--cb-primary-2:#9ccdb2;--cb-primary-ink:#245640;--cb-primary-soft:#dcede3;
  --cb-sky:#bfe0c4;--cb-mint:#a9dcc6;--cb-lemon:#ece2a8;--cb-coral:#e9c9a7;
  --cb-ocean:#234a3a;--cb-oc-1:#bfe0c4;--cb-oc-2:#ece2a8;--cb-oc-3:#ffffff;
  --cb-c1:#2f6b4f;--cb-c2:#9ccdb2;--cb-c3:#5c9a3e;--cb-c4:#d0864f;--cb-c5:#c79a2a;
  --cb-hatch:rgba(47,107,79,.22);--cb-hatch-bg:rgba(47,107,79,.05);
  --cb-heat-0:#e5ebe3;--cb-heat-1:#cfe5d6;--cb-heat-2:#9fcbb0;--cb-heat-3:#5f9e7c;--cb-heat-4:#2f6b4f;
}
.cb[data-palette="sage"][data-theme="dark"]{
  --cb-bg:#0c120f;--cb-mesh-a:rgba(80,160,110,.28);--cb-mesh-b:rgba(200,180,90,.14);--cb-mesh-c:rgba(60,150,130,.2);
  --cb-primary:#8fd1ad;--cb-primary-2:#b9e3c8;--cb-primary-ink:#b9e3c8;--cb-primary-soft:rgba(143,209,173,.15);--cb-ocean:#2a5845;
  --cb-c1:#8fd1ad;--cb-c2:#c9e8d3;--cb-c3:#a6d36f;--cb-c4:#f0a576;--cb-c5:#e7c159;
  --cb-hatch:rgba(150,215,175,.26);--cb-hatch-bg:rgba(150,215,175,.06);
  --cb-heat-0:#151d18;--cb-heat-1:#1d3a2b;--cb-heat-2:#295c43;--cb-heat-3:#3f8d64;--cb-heat-4:#8fd1ad;
}
@layer components{
.cb *,.cb *::before,.cb *::after{box-sizing:border-box}
.cb button{cursor:pointer}
.cb :focus-visible{outline:2px solid var(--cb-text);outline-offset:2px}
.cb ::selection{background:var(--cb-sky);color:#14202a}
.cb-muted{color:var(--cb-muted)}.cb-faint{color:var(--cb-faint)}
.cb-pane{position:relative;min-width:0;border-radius:22px;background:var(--cb-glass);box-shadow:inset 0 0 0 1px var(--cb-rim),var(--cb-shadow)}
.cb-float{background:var(--cb-float);box-shadow:var(--cb-shadow-pop),inset 0 0 0 1px var(--cb-line)}
.cb-well{background:var(--cb-well)}
.cb-btn{display:inline-flex;align-items:center;justify-content:center;gap:7px;height:40px;padding:0 16px;border-radius:999px;background:var(--cb-glass-2);box-shadow:inset 0 0 0 1px var(--cb-line-2);font-weight:600;font-size:13.5px;white-space:nowrap;transition:background-color .2s,color .2s}
.cb-btn:hover{background:var(--cb-glass-3)}
.cb-btn:disabled{opacity:.5;cursor:not-allowed}
.cb-btn-ink{background:var(--cb-pill);color:var(--cb-on-pill);box-shadow:none}
.cb-btn-ink:hover:not(:disabled){background:color-mix(in srgb,var(--cb-pill) 84%,var(--cb-primary))}
.cb-btn-ghost{background:transparent;box-shadow:none;color:var(--cb-muted)}
.cb-btn-ghost:hover{background:var(--cb-well);color:var(--cb-text)}
.cb-btn-sm{height:34px;padding:0 13px;font-size:12.5px}
.cb-input{width:100%;height:40px;padding:0 14px;border:0;border-radius:14px;background:var(--cb-glass-2);box-shadow:inset 0 0 0 1px var(--cb-line-2);color:var(--cb-text);font:inherit;transition:box-shadow .2s}
.cb-input::placeholder{color:var(--cb-faint)}
.cb-input:focus{outline:none;box-shadow:inset 0 0 0 1.5px var(--cb-text)}
.cb-av{display:inline-grid;place-items:center;flex:none;border-radius:50%;font-weight:700;letter-spacing:.02em;
  background:hsl(var(--h) calc(62% * var(--cb-sat)) 88%);color:hsl(var(--h) calc(45% * var(--cb-sat)) 24%)}
.cb[data-theme="dark"] .cb-av{background:hsl(var(--h) calc(32% * var(--cb-sat)) 28%);color:hsl(var(--h) calc(80% * var(--cb-sat)) 88%)}
.cb-thumb{display:inline-grid;place-items:center;flex:none;font-weight:700;
  background:hsl(var(--h) calc(52% * var(--cb-sat)) 85%);color:hsl(var(--h) calc(42% * var(--cb-sat)) 24%)}
.cb[data-theme="dark"] .cb-thumb{background:hsl(var(--h) calc(30% * var(--cb-sat)) 28%);color:hsl(var(--h) calc(75% * var(--cb-sat)) 88%)}
.cb-delta{display:inline-flex;align-items:center;gap:2px;height:20px;padding:0 7px 0 5px;border-radius:999px;background:var(--cb-up-soft);color:var(--cb-up);font-size:11px;font-weight:700}
.cb-delta.is-down{background:var(--cb-down-soft);color:var(--cb-down)}
.cb-delta.is-down svg{transform:rotate(180deg)}
.cb-tile{
  --cb-text:#14202a;--cb-muted:rgba(20,32,42,.76);--cb-faint:rgba(20,32,42,.7);
  --cb-well:rgba(20,32,42,.08);--cb-line:rgba(20,32,42,.12);--cb-line-2:rgba(20,32,42,.2);
  --cb-surface:rgba(255,255,255,.7);--cb-up:#1b5e4a;--cb-up-soft:rgba(255,255,255,.55);--cb-down:#8f3220;--cb-down-soft:rgba(255,255,255,.55);
  --cb-primary:#14202a;--cb-primary-ink:#14202a;--cb-c1:#14202a;--cb-c2:rgba(20,32,42,.32);--cb-c3:#14202a;--cb-rim:rgba(255,255,255,.4);
  color:var(--cb-text);border-radius:22px;
}
.cb-sky{background:var(--cb-sky)}.cb-mint{background:var(--cb-mint)}.cb-lemon{background:var(--cb-lemon)}.cb-coral{background:var(--cb-coral)}
.cb-ocean,.cb[data-palette="mono"]:not([data-theme="dark"]) .cb-sky{
  --cb-text:#f3f7f8;--cb-muted:rgba(243,247,248,.78);--cb-faint:rgba(243,247,248,.7);
  --cb-well:rgba(255,255,255,.12);--cb-line:rgba(255,255,255,.14);--cb-line-2:rgba(255,255,255,.24);
  --cb-surface:var(--cb-ocean);--cb-up:#8fe3c4;--cb-up-soft:rgba(143,227,196,.16);--cb-down:#ffb3a1;--cb-down-soft:rgba(255,179,161,.16);
  --cb-primary:#f3f7f8;--cb-primary-ink:#f3f7f8;--cb-c1:var(--cb-oc-1);--cb-c2:var(--cb-oc-2);--cb-c4:var(--cb-oc-3);--cb-rim:rgba(255,255,255,.1);
  color:var(--cb-text);
}
.cb-ocean{background:var(--cb-ocean);border-radius:22px}
.cb-hatch{background:repeating-linear-gradient(-45deg,var(--cb-hatch) 0 2px,transparent 2px 7px),var(--cb-hatch-bg)}
.cb-lens{background:linear-gradient(180deg,var(--cb-primary-2),var(--cb-primary) 40%,var(--cb-primary-ink));box-shadow:inset 0 1px 0 rgba(255,255,255,.35)}
.cb-tip{background:var(--cb-pill);color:var(--cb-on-pill);box-shadow:var(--cb-shadow-pop)}
.cb-tip .is-up{color:#5ee6b4}.cb-tip .is-down{color:#ff9ea2}
.cb[data-theme="dark"] .cb-tip .is-up{color:#08775a}.cb[data-theme="dark"] .cb-tip .is-down{color:#c22d34}
.cb-mesh i{position:absolute;border-radius:50%;filter:blur(60px);opacity:.95}
.cb-mesh i:nth-child(1){width:62vmax;height:62vmax;left:-18vmax;top:-24vmax;background:radial-gradient(closest-side,var(--cb-mesh-a),transparent);animation:cb-drift-a 26s ease-in-out infinite alternate}
.cb-mesh i:nth-child(2){width:70vmax;height:70vmax;right:-24vmax;bottom:-30vmax;background:radial-gradient(closest-side,var(--cb-mesh-b),transparent);animation:cb-drift-b 32s ease-in-out infinite alternate}
.cb-mesh i:nth-child(3){width:46vmax;height:46vmax;right:8vmax;top:-16vmax;background:radial-gradient(closest-side,var(--cb-mesh-c),transparent);animation:cb-drift-c 22s ease-in-out infinite alternate}
@keyframes cb-drift-a{to{transform:translate3d(8vmax,6vmax,0) scale(1.08)}}
@keyframes cb-drift-b{to{transform:translate3d(-7vmax,-5vmax,0) scale(1.1)}}
@keyframes cb-drift-c{to{transform:translate3d(-6vmax,7vmax,0) scale(.92)}}
.cb-ping::after{content:'';position:absolute;inset:-4px;border-radius:50%;border:1.5px solid currentColor;opacity:0;animation:cb-ping 2.2s cubic-bezier(.2,.6,.3,1) infinite}
@keyframes cb-ping{0%{transform:scale(.4);opacity:.9}80%,100%{transform:scale(1.5);opacity:0}}
.cb-dock-btn{position:relative;display:grid;place-items:center;width:44px;height:44px;border-radius:50%;opacity:.74;transition:opacity .2s,background-color .2s}
.cb-dock-btn:hover,.cb-dock-btn:focus-visible,.cb-dock-btn[aria-current="page"],.cb-dock-btn[aria-expanded="true"]{opacity:1;background:rgba(255,255,255,.13)}
.cb-dock-btn:focus-visible{outline-color:var(--cb-on-dock)}
.cb-dock-btn[aria-current="page"]::after{content:'';position:absolute;right:3px;top:50%;width:5px;height:5px;margin-top:-2.5px;border-radius:50%;background:var(--cb-mint)}
.cb[data-palette="mono"]:not([data-theme="dark"]) .cb-dock-btn[aria-current="page"]::after{background:#fff}
.cb-tipr{position:absolute;left:calc(100% + 14px);top:50%;translate:0 -50%;padding:6px 10px;border-radius:10px;background:var(--cb-float);color:var(--cb-text);box-shadow:var(--cb-shadow-pop);font-size:12.5px;font-weight:600;white-space:nowrap;pointer-events:none;opacity:0;transition:opacity .18s}
.cb-dock-btn:hover .cb-tipr,.cb-dock-btn:focus-visible .cb-tipr{opacity:1}
@media (max-width:1023.98px){
  .cb-dock-btn[aria-current="page"]::after{right:auto;left:50%;top:auto;bottom:3px;margin:0 0 0 -2.5px}
  .cb-tipr{display:none}
}
.cb-scroll{scrollbar-width:thin;scrollbar-color:var(--cb-line-2) transparent}
.cb-noscroll{scrollbar-width:none}.cb-noscroll::-webkit-scrollbar{display:none}
.cb-row{transition:background-color .15s}
.cb-row:hover{background:var(--cb-surface-2)}
@media (prefers-reduced-motion:reduce){.cb-mesh i,.cb-ping::after{animation:none}}
}
::view-transition-old(root),::view-transition-new(root){animation:none;mix-blend-mode:normal}
`;

/* =========================================================================
   Reusable UI Primitives (Corbel Design System)
   ========================================================================= */
function RoadguardLogo({ className = "" }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={className} aria-hidden="true">
      <path d="M8.5 3.5L4 20.5h4.2l1.1-4.5h5.4l1.1 4.5H20L15.5 3.5h-7zm3.5 3.8l1.6 6.2h-3.2L12 7.3z" fill="currentColor" />
    </svg>
  );
}

function Count({ value, format, duration = 1.1, delay = 0, className }: { value: number; format: (n: number) => string; duration?: number; delay?: number; className?: string }) {
  const reduce = useReducedMotion();
  const mv = useMotionValue(0);
  const text = useTransform(mv, (v) => format(v));
  useEffect(() => {
    if (reduce) {
      mv.set(value);
      return;
    }
    const c = animate(mv, value, { duration, delay, ease: [0.33, 1, 0.68, 1] });
    return () => c.stop();
  }, [value, duration, delay, reduce, mv]);
  return <motion.span className={className}>{text}</motion.span>;
}

function InfoDot({ text }: { text: string }) {
  return (
    <span className="cb-faint inline-grid place-items-center rounded-full" tabIndex={0} role="note" aria-label={text} title={text}>
      <Info size={14} aria-hidden="true" />
    </span>
  );
}

function StatusPill({ label }: { label: ConditionLabel | string }) {
  return (
    <span
      className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-0.5 text-[11.5px] font-semibold"
      style={{ background: tierSoftVar(label), color: tierColorVar(label) }}
    >
      <span className="h-1.5 w-1.5 rounded-full" style={{ background: tierColorVar(label) }} aria-hidden="true" />
      {tierDisplay(label)}
    </span>
  );
}

function Segmented<T extends string>({ items, value, onChange, label, small = false, tabs = false, counts }: {
  items: { id: T; label: string }[]; value: T; onChange: (v: T) => void; label: string; small?: boolean; tabs?: boolean; counts?: Partial<Record<T, number>>;
}) {
  const i = Math.max(0, items.findIndex((x) => x.id === value));
  const onKey = (e: ReactKeyboardEvent<HTMLDivElement>) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    e.preventDefault();
    const n = (i + (e.key === "ArrowRight" ? 1 : items.length - 1)) % items.length;
    const next = items[n];
    if (!next) return;
    onChange(next.id);
    const btn = e.currentTarget.querySelectorAll("button")[n];
    btn?.focus();
  };
  return (
    <div
      role={tabs ? "tablist" : "group"}
      aria-label={label}
      onKeyDown={onKey}
      className="cb-well relative inline-grid auto-cols-fr grid-flow-col rounded-full p-[3px]"
    >
      <span className="pointer-events-none absolute inset-y-[3px] left-[3px]" style={{ width: `calc((100% - 6px) / ${items.length})` }} aria-hidden="true">
        <motion.span
          className="block h-full rounded-full bg-[var(--cb-glass-3)] shadow-[0_2px_8px_rgba(20,40,56,.1)] [.cb[data-theme=dark]_&]:bg-white/15"
          initial={false}
          animate={{ x: `${i * 100}%` }}
          transition={{ duration: 0.5, ease: EXPO }}
        />
      </span>
      {items.map((it) => {
        const on = it.id === value;
        const n = counts?.[it.id];
        return (
          <button
            key={it.id}
            type="button"
            role={tabs ? "tab" : undefined}
            aria-selected={tabs ? on : undefined}
            aria-pressed={tabs ? undefined : on}
            tabIndex={tabs && !on ? -1 : 0}
            onClick={() => onChange(it.id)}
            className={`relative z-[1] inline-flex items-center justify-center gap-1.5 whitespace-nowrap rounded-full font-semibold transition-colors ${small ? "h-7 px-[11px] text-xs" : "h-8 px-3.5 text-[12.5px]"} ${on ? "" : "cb-muted hover:text-[var(--cb-text)]"}`}
          >
            {it.label}
            {n !== undefined && (
              <span className={`min-w-5 rounded-full px-1.5 text-center text-[11px] font-semibold leading-[18px] transition-colors ${on ? "bg-[var(--cb-primary-soft)] text-[var(--cb-primary-ink)]" : "cb-well cb-faint"}`}>{n}</span>
            )}
          </button>
        );
      })}
    </div>
  );
}

interface PillItem<T extends string> {
  id: T;
  label: string;
  count?: number;
}

function PillTabs<T extends string>({ items, value, onSelect, label, variant }: {
  items: PillItem<T>[]; value: T | null; onSelect: (v: T) => void; label: string; variant: "ink" | "glass";
}) {
  const track = useRef<HTMLDivElement>(null);
  const l = useMotionValue(0);
  const r = useMotionValue(0);
  const t = useMotionValue(0);
  const b = useMotionValue(0);
  const op = useMotionValue(0);
  const clip = useTransform([l, r, t, b], ([a, c, d, e]) => `inset(${d}px ${c}px ${e}px ${a}px round 999px)`);
  const prev = useRef<[number, number] | null>(null);
  const reduce = useReducedMotion();
  const place = useCallback((animated: boolean) => {
    const box = track.current;
    if (!box) return;
    const el = value ? box.querySelector<HTMLElement>(`[data-tab="${value}"]`) : null;
    if (!el || !el.offsetWidth) {
      animate(op, 0, { duration: 0.2 });
      prev.current = null;
      return;
    }
    const W = box.scrollWidth;
    const H = box.offsetHeight;
    const L0 = el.offsetLeft;
    const R0 = W - (el.offsetLeft + el.offsetWidth);
    t.set(el.offsetTop);
    b.set(H - (el.offsetTop + el.offsetHeight));
    const p = prev.current;
    prev.current = [L0, R0];
    if (!animated || reduce || !p) {
      l.set(L0);
      r.set(R0);
      animate(op, 1, { duration: p || !animated ? 0 : 0.25 });
      return;
    }
    animate(op, 1, { duration: 0.2 });
    const right = L0 > p[0];
    animate(l, L0, { duration: right ? 0.55 : 0.36, ease: right ? IN_OUT : [0.22, 1, 0.36, 1] });
    animate(r, R0, { duration: right ? 0.36 : 0.55, ease: right ? [0.22, 1, 0.36, 1] : IN_OUT });
  }, [value, reduce, l, r, t, b, op]);

  useLayoutEffect(() => {
    place(true);
  }, [place]);

  useEffect(() => {
    const box = track.current;
    if (!box) return;
    const ro = new ResizeObserver(() => place(false));
    ro.observe(box);
    return () => ro.disconnect();
  }, [place]);

  const ink = variant === "ink";
  const labelRow = (copy: boolean) =>
    items.map((it) => {
      const on = it.id === value;
      const inner = (
        <>
          {it.label}
          {it.count !== undefined && it.count > 0 ? (
            <span className={`min-w-5 rounded-full px-1.5 text-center text-[11px] font-bold leading-4 ${copy ? (ink ? "bg-white/20 [.cb[data-theme=dark]_&]:bg-black/15" : "cb-well") : "cb-well"}`}>{it.count}</span>
          ) : null}
        </>
      );
      const cls = `inline-flex items-center gap-1.5 whitespace-nowrap rounded-full font-semibold ${ink ? "px-4 py-2.5 text-[13.5px]" : "px-[15px] py-2 text-[13.5px]"}`;
      return copy ? (
        <span key={it.id} className={cls}>{inner}</span>
      ) : (
        <button
          key={it.id}
          type="button"
          data-tab={it.id}
          aria-current={on ? "page" : undefined}
          onClick={() => onSelect(it.id)}
          className={`${cls} relative z-[1] transition-colors ${ink ? (on ? "" : "hover:bg-[var(--cb-well)]") : on ? "" : "cb-muted hover:text-[var(--cb-text)]"}`}
        >
          {inner}
        </button>
      );
    });

  return (
    <nav aria-label={label} className={`cb-noscroll min-w-0 max-w-full overflow-x-auto rounded-full ${ink ? "bg-[var(--cb-glass)] shadow-[inset_0_0_0_1px_var(--cb-rim)]" : "bg-[var(--cb-glass)] shadow-[inset_0_0_0_1px_var(--cb-rim),var(--cb-shadow)] backdrop-blur-md"}`}>
      <div ref={track} className="relative flex w-max gap-0.5 p-1">
        {labelRow(false)}
        <motion.span
          aria-hidden="true"
          className={`pointer-events-none absolute inset-0 z-[2] flex gap-0.5 p-1 ${ink ? "bg-[var(--cb-pill)] text-[var(--cb-on-pill)]" : "bg-[var(--cb-glass-3)] [.cb[data-theme=dark]_&]:bg-white/15"}`}
          style={{ clipPath: clip, opacity: op }}
        >
          {labelRow(true)}
        </motion.span>
      </div>
    </nav>
  );
}

function RiseTitle({ text }: { text: string }) {
  const words = text.split(" ");
  let charCounter = 0;
  return (
    <h1 aria-label={text} className="whitespace-nowrap text-[28px] font-semibold leading-[1.04] tracking-[-0.025em] lg:text-[clamp(28px,2.4vw,38px)]">
      {words.map((w, wi) => (
        <span key={`${text}-${wi}`} aria-hidden="true">
          <span className="inline-block overflow-hidden pb-[.08em] align-top -mb-[.08em]">
            {[...w].map((c, ci) => {
              const d = charCounter++ * 0.02;
              return (
                <motion.span key={ci} className="inline-block" initial={{ y: "110%" }} animate={{ y: 0 }} transition={{ duration: 0.8, ease: EXPO, delay: d }}>
                  {c}
                </motion.span>
              );
            })}
          </span>
          {wi < words.length - 1 ? " " : null}
        </span>
      ))}
    </h1>
  );
}

function Odometer({ value }: { value: number }) {
  const s = fmtInt(value);
  return (
    <span className="inline-flex h-[1.3em] overflow-hidden leading-[1.3]" aria-hidden="true">
      {[...s].map((ch, i) =>
        /\d/.test(ch) ? (
          <span key={s.length - i} className="inline-block h-[1.3em] w-[.6em] overflow-hidden text-center">
            <motion.span className="flex flex-col" initial={false} animate={{ y: `${-Number(ch) * 1.3}em` }} transition={{ duration: 0.9, ease: EXPO }}>
              {"0123456789".split("").map((d) => <span key={d} className="h-[1.3em]">{d}</span>)}
            </motion.span>
          </span>
        ) : (
          <span key={`s${s.length - i}`}>{ch}</span>
        ),
      )}
    </span>
  );
}

function Land({ i = 0, className = "", children, label }: { i?: number; className?: string; children: ReactNode; label?: string }) {
  return (
    <motion.section
      aria-label={label}
      className={className}
      initial={{ opacity: 0, y: 26, scale: 0.985 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ duration: 0.9, ease: EXPO, delay: 0.05 + i * 0.07 }}
    >
      {children}
    </motion.section>
  );
}

function useSize<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  const [size, setSize] = useState({ w: 0, h: 0 });
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => {
      if (e) setSize({ w: e.contentRect.width, h: e.contentRect.height });
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, size] as const;
}

/* =========================================================================
   Dashboard Bento Visuals
   ========================================================================= */
function KpiTile({ i, tone, label, tip, value, format, subtext, badgeText, badgeOk = true, more, onMore, children }: {
  i: number;
  tone: "sky" | "mint" | "lemon" | "coral";
  label: string;
  tip: string;
  value: number;
  format: (n: number) => string;
  subtext: string;
  badgeText?: string;
  badgeOk?: boolean;
  more: string;
  onMore: () => void;
  children: ReactNode;
}) {
  return (
    <motion.article
      className={`cb-tile cb-${tone} grid min-w-0 gap-3 px-5 pb-4 pt-[18px] max-sm:gap-2 max-sm:p-3.5`}
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.6, ease: CALM, delay: 0.22 + i * 0.07 }}
      whileHover={{ y: -3, transition: { duration: 0.45, ease: CALM } }}
    >
      <h2 className="cb-muted flex items-center gap-1.5 text-[12.5px] font-semibold">{label} <InfoDot text={tip} /></h2>
      <div className="flex items-end justify-between gap-3">
        <div className="grid min-w-0 gap-2">
          <p className="whitespace-nowrap text-[26px] font-semibold leading-[1.1] tracking-[-0.025em] max-sm:text-[22px]">
            <Count value={value} format={format} duration={1.1} delay={0.35} />
          </p>
          <p className="cb-faint flex flex-wrap items-center gap-1.5 text-[12.5px]">
            {badgeText && (
              <span className={`cb-delta ${badgeOk ? "" : "is-down"}`}>{badgeText}</span>
            )}
            <span className="truncate">{subtext}</span>
          </p>
        </div>
        <div className="flex h-11 w-[84px] flex-none items-end justify-end max-sm:hidden" aria-hidden="true">{children}</div>
      </div>
      <button type="button" onClick={onMore} className="cb-muted inline-flex w-full items-center gap-1.5 border-t border-dashed border-[var(--cb-line-2)] pt-2.5 text-left text-[12.5px] font-semibold underline decoration-[var(--cb-line-2)] underline-offset-[3px] hover:decoration-current max-sm:text-xs">
        {more}
      </button>
    </motion.article>
  );
}

function MiniBars({ values }: { values: number[] }) {
  const safe = values.length ? values : [40, 70, 90];
  const max = Math.max(100, ...safe);
  return (
    <span className="flex h-[42px] items-stretch gap-[5px]">
      {safe.slice(-4).map((v, i, arr) => (
        <span key={i} className="cb-well relative w-[11px] overflow-hidden rounded-[5px]">
          <motion.span
            className="absolute inset-0 rounded-[5px]"
            style={{ background: i === arr.length - 1 ? "var(--cb-primary)" : "var(--cb-c2)" }}
            initial={{ y: "100%" }}
            animate={{ y: `${(1 - Math.min(1, v / max)) * 100}%` }}
            transition={{ duration: 0.9, ease: EXPO, delay: 0.35 + i * 0.08 }}
          />
        </span>
      ))}
    </span>
  );
}

function Spark({ values }: { values: number[] }) {
  const id = useId().replace(/:/g, "");
  const pts = values.length >= 2 ? values.slice(-8) : [0, 1, 1, 2, 1, 3];
  const lo = Math.min(...pts);
  const hi = Math.max(lo + 1, ...pts);
  const xy = pts.map((v, i) => [4 + i * (76 / Math.max(1, pts.length - 1)), 34 - ((v - lo) / (hi - lo)) * 28] as const);
  const line = xy.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`).join(" ");
  const end = xy[xy.length - 1] ?? [80, 20];
  return (
    <svg viewBox="0 0 84 40" className="h-10 w-[84px] overflow-visible">
      <defs>
        <linearGradient id={`${id}g`} x1="0" x2="0" y1="0" y2="1">
          <stop offset="0" style={{ stopColor: "var(--cb-c1)", stopOpacity: 0.28 }} />
          <stop offset="1" style={{ stopColor: "var(--cb-c1)", stopOpacity: 0 }} />
        </linearGradient>
      </defs>
      <motion.path d={`${line} L80 40 L4 40 Z`} fill={`url(#${id}g)`} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.8, delay: 0.5 }} />
      <motion.path d={line} fill="none" stroke="var(--cb-c1)" strokeWidth={2.2} strokeLinecap="round" strokeLinejoin="round" initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 1.1, ease: IN_OUT, delay: 0.3 }} />
      <motion.circle cx={end[0]} cy={end[1]} r={3.2} fill="var(--cb-surface)" stroke="var(--cb-c1)" strokeWidth={2.2} initial={{ scale: 0 }} animate={{ scale: 1 }} transition={{ duration: 0.5, ease: BACK, delay: 1.0 }} />
    </svg>
  );
}

function MiniRing({ share }: { share: number }) {
  const clamped = Math.max(0, Math.min(1, share));
  return (
    <span className="relative h-[46px] w-[46px]">
      <svg viewBox="0 0 44 44" className="h-full w-full -rotate-90">
        <circle cx="22" cy="22" r="17" fill="none" strokeWidth={5} stroke="var(--cb-well)" />
        <motion.circle cx="22" cy="22" r="17" fill="none" strokeWidth={5} stroke="var(--cb-c3)" strokeLinecap="round" initial={{ pathLength: 0 }} animate={{ pathLength: clamped }} transition={{ duration: 1.2, ease: IN_OUT, delay: 0.35 }} />
      </svg>
      <b className="absolute inset-0 grid place-items-center text-[11px] font-semibold"><Count value={clamped * 100} format={fmtPct} duration={1.1} delay={0.35} /></b>
    </span>
  );
}

function Equaliser({ values }: { values: number[] }) {
  const bars = values.length ? values : [0.28, 0.03, 0.61, 0.53];
  return (
    <span className="flex h-[42px] items-stretch gap-[4px]">
      {bars.map((v, i) => (
        <span key={i} className="cb-well relative w-[8px] overflow-hidden rounded-[4px]">
          <motion.span
            className="absolute inset-0 rounded-[4px]"
            style={{ background: i === bars.length - 1 ? "var(--cb-primary)" : "var(--cb-c2)" }}
            initial={{ y: "100%" }}
            animate={{ y: `${(1 - Math.max(0.08, Math.min(1, v))) * 100}%` }}
            transition={{ duration: 0.9, ease: EXPO, delay: 0.35 + i * 0.06 }}
          />
        </span>
      ))}
    </span>
  );
}

const TICKS = 31;
const GAUGE_ARC = "M30 125 A90 90 0 0 1 210 125";
const TICK_LINES = Array.from({ length: TICKS }, (_, i) => {
  const a = Math.PI - (i / (TICKS - 1)) * Math.PI;
  const r1 = 104, r2 = i % 5 === 0 ? 113 : 109;
  return { x1: 120 + r1 * Math.cos(a), y1: 125 - r1 * Math.sin(a), x2: 120 + r2 * Math.cos(a), y2: 125 - r2 * Math.sin(a) };
});

function HealthGauge({ score, statusLabel }: { score: number; statusLabel: string }) {
  const id = useId().replace(/:/g, "");
  const reduce = useReducedMotion();
  const v = useMotionValue(0);
  useEffect(() => {
    if (reduce) {
      v.set(score);
      return;
    }
    const c = animate(v, score, { duration: 1.4, delay: 0.3, ease: IN_OUT });
    return () => c.stop();
  }, [score, reduce, v]);

  const len = useTransform(v, (x) => x / 100);
  const kx = useTransform(v, (x) => 120 + 90 * Math.cos(Math.PI - (x / 100) * Math.PI));
  const ky = useTransform(v, (x) => 125 - 90 * Math.sin(Math.PI - (x / 100) * Math.PI));
  const txt = useTransform(v, (x) => String(Math.round(x)));
  const [lit, setLit] = useState(-1);
  useMotionValueEvent(v, "change", (x) => {
    const n = x > 0.5 ? Math.round((x / 100) * (TICKS - 1)) : -1;
    setLit((p) => (p === n ? p : n));
  });

  return (
    <div className="relative mx-auto mt-0.5 w-full max-w-[290px]">
      <svg viewBox="0 0 240 136" className="block h-auto w-full overflow-visible" role="img" aria-label={`Road network health score ${score.toFixed(1)} of 100`}>
        <defs>
          <linearGradient id={`${id}g`} x1="0" x2="1" y1="0" y2="0">
            <stop offset="0" style={{ stopColor: "var(--cb-c4)" }} />
            <stop offset=".5" style={{ stopColor: "var(--cb-c2)" }} />
            <stop offset="1" style={{ stopColor: "var(--cb-c1)" }} />
          </linearGradient>
        </defs>
        <g>
          {TICK_LINES.map((t, i) => (
            <line key={i} x1={t.x1} y1={t.y1} x2={t.x2} y2={t.y2} stroke="var(--cb-primary)" strokeWidth={2} strokeLinecap="round" style={{ opacity: i <= lit ? 0.85 : 0.14, transition: "opacity .25s" }} />
          ))}
        </g>
        <path d={GAUGE_ARC} fill="none" stroke="var(--cb-well)" strokeWidth={16} strokeLinecap="round" />
        <motion.path d={GAUGE_ARC} fill="none" stroke={`url(#${id}g)`} strokeWidth={16} strokeLinecap="round" style={{ pathLength: len }} />
        <motion.circle r={10} cx={kx} cy={ky} fill="var(--cb-surface)" stroke="var(--cb-primary)" strokeWidth={3} />
        <motion.circle r={4} cx={kx} cy={ky} fill="var(--cb-primary)" />
      </svg>
      <div className="absolute inset-x-0 bottom-0 grid justify-items-center gap-0.5">
        <p className="flex items-center gap-1.5">
          <motion.b className="text-[34px] font-semibold leading-none tracking-[-0.035em]">{txt}</motion.b>
          <span className="rounded-full bg-[var(--cb-well)] px-2.5 py-0.5 text-[11px] font-bold">{statusLabel}</span>
        </p>
        <small className="cb-faint text-xs">of 100 screening score</small>
      </div>
    </div>
  );
}

type TrendFilter = "ALL" | "D40" | "D20" | "D00" | "D10";
const TREND_FILTERS: { id: TrendFilter; label: string }[] = [
  { id: "ALL", label: "All" },
  { id: "D40", label: "Potholes D40" },
  { id: "D20", label: "Alligator D20" },
  { id: "D00", label: "Longitudinal D00" },
  { id: "D10", label: "Transverse D10" },
];

function InspectionsTrendChart({ trend, onInspect }: { trend: DashboardResponse["trend"]; onInspect: (id: number) => void }) {
  const [filter, setFilter] = useState<TrendFilter>("ALL");
  const [pinned, setPinned] = useState<number | null>(null);
  const [shown, setShown] = useState<number | null>(null);
  const [capKey, setCapKey] = useState(0);
  const [plotRef, plot] = useSize<HTMLDivElement>();
  const colsRef = useRef<HTMLDivElement>(null);

  const items = useMemo(() => trend.slice(-12), [trend]);

  const values = useMemo(() => {
    return items.map((item) => {
      if (filter === "ALL") return item.total_detections;
      return item.class_counts?.[filter] ?? 0;
    });
  }, [items, filter]);

  const maxVal = Math.max(4, ...values);
  const axisTop = Math.ceil(maxVal / 4) * 4;
  const totalShown = values.reduce((a, b) => a + b, 0);
  const avgVal = items.length ? totalShown / items.length : 0;

  const defaultIdx = Math.max(0, items.length - 1);
  const resolvedPinned = pinned !== null && pinned < items.length ? pinned : defaultIdx;
  const activeIdx = shown !== null && shown < items.length ? shown : resolvedPinned;
  const activeItem = items[activeIdx];
  const activeVal = values[activeIdx] ?? 0;

  const H = plot.h || 238;
  const fillPct = (val: number) => (1 - Math.min(1, val / axisTop)) * 100;
  const barTop = (H * fillPct(activeVal)) / 100;
  const tipY = Math.max(-10, barTop - 102 - 12);

  const nearest = (x: number) => {
    const box = colsRef.current?.getBoundingClientRect();
    if (!box || !box.width || !items.length) return activeIdx;
    return Math.max(0, Math.min(items.length - 1, Math.floor(((x - box.left) / box.width) * items.length)));
  };

  const colCount = Math.max(1, items.length);
  const filterLabel = TREND_FILTERS.find((f) => f.id === filter)?.label ?? "All";

  return (
    <>
      <header className="mb-3.5 flex min-h-8 flex-wrap items-center gap-x-2.5 gap-y-2">
        <h2 className="flex items-center gap-1.5 text-[15px] font-semibold">
          Inspections &amp; Defect Trends
          <InfoDot text="Detected defects across recent SQLite inspections, filterable by RDD2022 class. Click any bar to inspect details." />
        </h2>
        <span className="cb-faint text-[12.5px]">
          {totalShown} {filter === "ALL" ? "total defects" : `${filter} detections`} across {items.length} inspections
        </span>
        <div className="cb-noscroll ml-auto max-w-full overflow-x-auto">
          <Segmented small label="Damage class filter" items={TREND_FILTERS} value={filter} onChange={setFilter} />
        </div>
      </header>

      {items.length === 0 ? (
        <div className="cb-muted grid h-[250px] place-items-center text-center text-[13.5px]">
          No inspections logged yet. Run Live Detection to populate trends.
        </div>
      ) : (
        <div className="relative pb-7">
          <div ref={plotRef} className="relative h-[238px] max-sm:h-[210px]">
            <div className="absolute inset-0 flex flex-col justify-between" aria-hidden="true">
              {Array.from({ length: 5 }, (_, i) => (
                <div key={i} className="relative h-0 pl-10">
                  <motion.i className="block origin-left border-t border-dashed border-[var(--cb-line-2)]" initial={{ scaleX: 0 }} animate={{ scaleX: 1 }} transition={{ duration: 0.9, ease: EXPO, delay: 0.25 + i * 0.05 }} />
                  <span className="cb-faint absolute left-0 -top-2 w-8 text-right text-[11px]">
                    {Math.round(axisTop * (1 - i / 4))}
                  </span>
                </div>
              ))}
            </div>

            <motion.div
              className="pointer-events-none absolute left-10 right-0 top-0 z-[2] h-0 border-t-[1.5px] border-dashed border-[var(--cb-c4)]"
              initial={{ opacity: 0, y: H }}
              animate={{ opacity: 1, y: H * (1 - avgVal / axisTop) }}
              transition={{ duration: 0.9, ease: EXPO }}
              aria-hidden="true"
            >
              <span className="absolute -top-[21px] right-0 rounded-md bg-[var(--cb-sea-soft)] px-[7px] py-px text-[11px] font-semibold text-[var(--cb-sea)]">
                avg {avgVal.toFixed(1)} / run
              </span>
            </motion.div>

            <div
              ref={colsRef}
              role="group"
              aria-label={`Inspection defects trend (${filterLabel})`}
              className="absolute inset-y-0 left-10 right-0 grid"
              style={{ gridTemplateColumns: `repeat(${colCount}, minmax(0, 1fr))` }}
              onPointerMove={(e) => {
                if (e.pointerType === "mouse") {
                  const idx = nearest(e.clientX);
                  if (idx !== shown) setShown(idx);
                }
              }}
              onPointerLeave={(e) => {
                if (e.pointerType === "mouse") setShown(resolvedPinned);
              }}
              onClick={(e) => {
                const idx = nearest(e.clientX);
                setPinned(idx);
                setShown(idx);
                setCapKey((k) => k + 1);
                const clicked = items[idx];
                if (clicked) onInspect(clicked.id);
              }}
            >
              <motion.div
                className="pointer-events-none absolute inset-y-0 left-0 z-[1] flex justify-center"
                style={{ width: `calc(100% / ${colCount})` }}
                animate={{ x: `${activeIdx * 100}%`, opacity: 1 }}
                transition={{ duration: 0.5, ease: EXPO }}
                aria-hidden="true"
              >
                <span className="relative h-full w-[min(30px,66%)] overflow-hidden rounded-full">
                  <motion.span
                    className="cb-lens absolute inset-0 rounded-full"
                    initial={{ y: "100%" }}
                    animate={{ y: `${fillPct(activeVal)}%` }}
                    transition={{ duration: 0.55, ease: EXPO }}
                  >
                    <motion.span key={capKey} className="absolute left-1/2 top-[7px] -ml-[5px] h-2.5 w-2.5 rounded-full bg-white shadow-[0_0_0_4px_rgba(255,255,255,.3)]" initial={{ scale: capKey ? 1.6 : 1 }} animate={{ scale: 1 }} transition={{ duration: 0.5, ease: BACK }} />
                  </motion.span>
                </span>
              </motion.div>

              {items.map((item, i) => {
                const val = values[i] ?? 0;
                const shortCode = item.inspection_code.replace(/^RG-SAMPLE-0*/i, "#").replace(/^RG-\d+-/, "#").slice(0, 7);
                return (
                  <button
                    key={item.id}
                    type="button"
                    aria-label={`${item.inspection_code}: ${val} defects, score ${item.condition_score}`}
                    onFocus={() => setShown(i)}
                    onBlur={() => setShown(pinned)}
                    className="group relative flex h-full justify-center rounded-[10px] focus-visible:outline-offset-[-2px]"
                  >
                    <span className="relative h-full w-[min(30px,66%)] overflow-hidden rounded-full">
                      <motion.span
                        className="cb-hatch absolute inset-0 rounded-full"
                        initial={{ y: "100%" }}
                        animate={{ y: `${fillPct(val)}%` }}
                        transition={{ duration: 0.8, ease: EXPO, delay: 0.1 + i * 0.03 }}
                      />
                    </span>
                    <span className={`absolute -bottom-[25px] truncate text-[10.5px] transition-colors ${i === activeIdx ? "font-semibold" : "cb-faint"}`}>
                      {shortCode}
                    </span>
                  </button>
                );
              })}

              {activeItem && (
                <motion.div
                  className="pointer-events-none absolute left-0 top-0 z-[3]"
                  style={{ width: `calc(100% / ${colCount})` }}
                  animate={{ x: `${activeIdx * 100}%`, y: tipY, opacity: 1, scale: 1 }}
                  transition={{ duration: 0.45, ease: EXPO }}
                  aria-hidden="true"
                >
                  <motion.div
                    className="cb-tip absolute left-1/2 top-0 min-w-[186px] rounded-xl px-3 py-2.5 text-xs"
                    animate={{ x: `-${10 + (activeIdx / Math.max(1, colCount - 1)) * 80}%` }}
                    transition={{ duration: 0.45, ease: EXPO }}
                  >
                    <p className="mb-[6px] flex items-center justify-between gap-2 font-semibold">
                      <span className="truncate">{activeItem.inspection_code}</span>
                      <span className="rounded-[5px] bg-white/15 px-1.5 py-px text-[10.5px]">{tierDisplay(activeItem.condition_label)}</span>
                    </p>
                    <dl className="m-0 grid gap-1">
                      <div className="flex justify-between gap-4"><dt className="opacity-70">{filter === "ALL" ? "Defects" : `${filter} count`}</dt><dd className="m-0 font-semibold">{activeVal}</dd></div>
                      <div className="flex justify-between gap-4"><dt className="opacity-70">Condition</dt><dd className="m-0 font-semibold">{activeItem.condition_score.toFixed(1)} / 100</dd></div>
                      <div className="flex justify-between gap-4"><dt className="opacity-70">Source</dt><dd className="m-0 max-w-[100px] truncate font-semibold">{activeItem.source_filename}</dd></div>
                    </dl>
                  </motion.div>
                </motion.div>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
}

const HEAT_TIERS: ConditionLabel[] = ["Good", "Moderate", "Poor"];
const HEAT_CLASSES = ["D00", "D10", "D20", "D40"] as const;

function DamageHeatmap({ inspections }: { inspections: InspectionRecord[] }) {
  const [hot, setHot] = useState<{ r: number; c: number; x: number; y: number } | null>(null);
  const cardRef = useRef<HTMLDivElement>(null);

  const matrix = useMemo(() => {
    return HEAT_TIERS.map((tier) => {
      const subset = inspections.filter((r) => r.condition_label === tier);
      return HEAT_CLASSES.map((cls) => subset.reduce((s, r) => s + (r.class_counts?.[cls] ?? 0), 0));
    });
  }, [inspections]);

  const max = Math.max(1, ...matrix.flat());
  const level = (v: number) => (v <= 0 ? 0 : Math.max(1, Math.ceil((v / max) * 4)));

  const show = (r: number, c: number, el: HTMLElement) => {
    const card = cardRef.current?.getBoundingClientRect();
    const rc = el.getBoundingClientRect();
    if (!card) return;
    setHot({ r, c, x: rc.left - card.left + rc.width / 2, y: rc.top - card.top });
  };

  return (
    <div ref={cardRef} className="relative">
      <header className="mb-3.5 flex min-h-8 items-center gap-2.5">
        <h2 className="flex items-center gap-1.5 text-[15px] font-semibold">
          Damage Matrix by Severity
          <InfoDot text="Distribution of detected defect classes across Good, Fair (Moderate), and Critical (Poor) road inspections." />
        </h2>
        <div className="cb-faint ml-auto flex items-center gap-1 text-[11px]" aria-hidden="true">
          <span className="mx-[3px]">0</span>
          {[0, 1, 2, 3, 4].map((l) => <i key={l} className="h-3.5 w-3.5 rounded" style={{ background: `var(--cb-heat-${l})` }} />)}
          <span className="mx-[3px]">{max}+</span>
        </div>
      </header>

      <div className="grid grid-cols-[88px_repeat(4,minmax(0,1fr))] items-center gap-[8px]" role="img" aria-label="Defect count heatmap by condition tier and class" onPointerLeave={() => setHot(null)}>
        <span />
        {HEAT_CLASSES.map((cls) => (
          <span key={cls} className="cb-faint text-center text-[11px] font-semibold">{cls}</span>
        ))}
        {matrix.map((row, r) => (
          <div key={HEAT_TIERS[r]} className="contents">
            <span className="cb-faint whitespace-nowrap text-[11.5px] font-semibold">{tierDisplay(HEAT_TIERS[r])}</span>
            {row.map((val, c) => (
              <span key={`${r}-${c}`} className="h-10" onPointerEnter={(e) => show(r, c, e.currentTarget)}>
                <motion.i
                  className="grid h-full place-items-center rounded-[11px] text-[12px] font-semibold not-italic"
                  style={{
                    background: `var(--cb-heat-${level(val)})`,
                    color: level(val) >= 3 ? "var(--cb-on-pill)" : "var(--cb-text)",
                    boxShadow: hot && hot.r === r && hot.c === c ? "0 0 0 2px var(--cb-surface), 0 0 0 3.5px var(--cb-primary)" : undefined,
                  }}
                  initial={{ scale: 0.7, opacity: 0 }}
                  animate={{ scale: 1, opacity: 1 }}
                  transition={{ duration: 0.55, ease: BACK, delay: 0.25 + (r * 4 + c) * 0.03 }}
                >
                  {val}
                </motion.i>
              </span>
            ))}
          </div>
        ))}
      </div>

      <AnimatePresence>
        {hot && (
          <motion.div
            className="cb-tip pointer-events-none absolute left-0 top-0 z-[3] grid gap-px whitespace-nowrap rounded-[10px] px-[11px] py-[7px] text-xs"
            initial={{ opacity: 0, scale: 0.94, x: hot.x, y: hot.y - 52 }}
            animate={{ opacity: 1, scale: 1, x: hot.x, y: hot.y - 52 }}
            exit={{ opacity: 0, scale: 0.94 }}
            transition={{ duration: 0.22, ease: BACK }}
            style={{ translateX: "-50%" }}
            aria-hidden="true"
          >
            <b className="font-semibold">{matrix[hot.r]?.[hot.c] ?? 0} defects</b>
            <span className="opacity-70">{tierDisplay(HEAT_TIERS[hot.r])} · {HEAT_CLASSES[hot.c]} ({CLASS_META[HEAT_CLASSES[hot.c]]?.name})</span>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

const GAP = 1.4;
function ClassDonut({ dist, totalDefects }: { dist: DashboardResponse["class_distribution"]; totalDefects: number }) {
  const [focus, setFocus] = useState(-1);

  const ordered = useMemo(() => {
    const base = dist.filter((d) => d.count > 0);
    return base.length ? base : dist;
  }, [dist]);

  const sum = Math.max(1, ordered.reduce((s, d) => s + d.count, 0));
  const segs = useMemo(() => {
    return ordered.reduce<{ start: number; len: number }[]>((arr, item) => {
      const prevEnd = arr.length ? arr[arr.length - 1].start + arr[arr.length - 1].len : 0;
      const len = totalDefects > 0 ? (item.count / sum) * 100 : 25;
      arr.push({ start: prevEnd, len });
      return arr;
    }, []);
  }, [ordered, sum, totalDefects]);

  const biggestIdx = ordered.reduce((b, item, j) => (item.count > (ordered[b]?.count ?? -1) ? j : b), 0);
  const activeIdx = focus < 0 ? biggestIdx : focus;
  const activeItem = ordered[activeIdx];
  const activePct = totalDefects > 0 && activeItem ? (activeItem.count / sum) * 100 : 0;

  return (
    <>
      <header className="mb-3.5 flex min-h-8 items-center">
        <h2 className="flex items-center gap-1.5 text-[15px] font-semibold">
          Defect Class Distribution
          <InfoDot text="Live detection counts by RDD2022 damage category stored in SQLite." />
        </h2>
      </header>
      <div className="grid grid-cols-[minmax(0,1fr)_164px] items-center gap-[18px] max-sm:grid-cols-1">
        <div className="min-w-0">
          <p className="text-[26px] font-semibold leading-[1.1] tracking-[-0.025em]"><Count value={totalDefects} format={fmtInt} /></p>
          <p className="cb-faint mt-1 text-[12.5px]">logged across all inspections</p>
          <ul className="m-0 mt-3 grid list-none gap-0.5 p-0">
            {ordered.map((part, i) => (
              <li key={part.class_code}>
                <button
                  type="button"
                  aria-pressed={focus === i}
                  onPointerEnter={() => setFocus(i)}
                  onPointerLeave={() => setFocus(-1)}
                  onFocus={() => setFocus(i)}
                  onBlur={() => setFocus(-1)}
                  onClick={() => setFocus((f) => (f === i ? -1 : i))}
                  className={`-ml-2 flex w-full items-center gap-[9px] rounded-[9px] px-2 py-1.5 transition-[background-color,opacity] duration-200 hover:bg-[var(--cb-well)] ${focus >= 0 && focus !== i ? "opacity-40" : ""}`}
                >
                  <i className="h-2.5 w-2.5 flex-none rounded-[3px]" style={{ background: `var(--cb-c${(i % 4) + 1})` }} />
                  <span className="cb-muted flex-1 truncate text-left text-[12.5px]">{part.class_code} · {part.class_name}</span>
                  <b className="text-[12.5px] font-semibold">{part.count}</b>
                </button>
              </li>
            ))}
          </ul>
        </div>
        <div className="relative aspect-square w-[164px] max-sm:row-start-1 max-sm:w-40 max-sm:justify-self-center">
          <svg viewBox="0 0 160 160" className="block h-full w-full overflow-visible" role="img" aria-label="Defect class distribution">
            <circle cx="80" cy="80" r="62" fill="none" stroke="var(--cb-well)" strokeWidth={20} />
            {segs.map((s, i) => (
              <motion.circle
                key={ordered[i]?.class_code ?? i}
                cx="80"
                cy="80"
                r="62"
                fill="none"
                strokeWidth={20}
                stroke={`var(--cb-c${(i % 4) + 1})`}
                className="cursor-pointer"
                onPointerEnter={() => setFocus(i)}
                onPointerLeave={() => setFocus(-1)}
                initial={{ pathLength: 0, rotate: -90 }}
                animate={{
                  pathLength: Math.max(0, s.len - GAP) / 100,
                  rotate: -90 + (s.start + GAP / 2) * 3.6,
                  opacity: focus < 0 || focus === i ? 1 : 0.32,
                  scale: focus === i ? 1.06 : 1,
                }}
                transition={{ duration: 0.7, ease: IN_OUT }}
                style={{ originX: "50%", originY: "50%" }}
              />
            ))}
          </svg>
          <div className="pointer-events-none absolute inset-0 grid place-content-center text-center">
            <b className="text-[24px] font-semibold leading-[1.1] tracking-[-0.03em]"><Count value={activePct} format={fmtPct} duration={0.5} /></b>
            <small className="cb-faint text-xs">{activeItem?.class_code ?? "—"}</small>
          </div>
        </div>
      </div>
    </>
  );
}

/* =========================================================================
   Views: Dashboard, Live Detection, Damage Map, Reports & History, Settings
   ========================================================================= */
function DashboardView({ data, onGo, onInspect, onExportCsv, toast }: {
  data: DashboardResponse | null;
  onGo: (v: View) => void;
  onInspect: (id: number) => void;
  onExportCsv: () => void;
  toast: (t: string) => void;
}) {
  if (!data) {
    return (
      <div className="cb-pane grid place-items-center p-10 text-center">
        <p className="text-[15px] font-semibold">Connecting to ROADGUARD FastAPI backend...</p>
        <p className="cb-faint mt-1 text-[13px]">Ensure <code>uvicorn api:app --port 8000</code> is running.</p>
      </div>
    );
  }

  const { kpis, model, scoring, class_distribution, trend, recent_inspections } = data;
  const avgScore = kpis.avg_condition_score;
  const networkStatus = avgScore >= scoring.thresholds.good_min ? "Good" : avgScore >= scoring.thresholds.moderate_min ? "Fair" : "Critical";
  const poorCount = kpis.condition_counts.Poor ?? 0;
  const recentScores = trend.map((t) => t.condition_score);
  const recentDets = trend.map((t) => t.total_detections);
  const perClassBars = model.per_class.length
    ? model.per_class.map((c) => Math.max(0.08, c.map50))
    : [0.29, 0.05, 0.61, 0.53];

  return (
    <div className="flex flex-col gap-4">
      <motion.div className="flex flex-wrap items-center justify-between gap-2.5" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}>
        <div className="flex flex-wrap items-center gap-2">
          <span className="cb-well inline-flex items-center gap-2 rounded-full px-3.5 py-1.5 text-[12.5px] font-semibold">
            <Cpu size={14} aria-hidden="true" />
            {kpis.engine_status} · K = {scoring.calibration_k.toFixed(1)}
          </span>
          <span className="cb-faint hidden items-center gap-1.5 text-[12.5px] md:inline-flex">
            <Clock size={14} aria-hidden="true" />
            SQLite live ledger · {kpis.geotagged_count} geo-tagged
          </span>
        </div>
        <div className="flex gap-2 max-sm:w-full">
          <button type="button" className="cb-btn max-sm:flex-1" onClick={() => { onExportCsv(); toast("Exported roadguard-inspections.csv"); }}>
            <Download size={16} aria-hidden="true" />
            Export Report
          </button>
          <button type="button" className="cb-btn cb-btn-ink max-sm:flex-1" onClick={() => onGo("detection")}>
            <Plus size={16} aria-hidden="true" />
            New Detection
          </button>
        </div>
      </motion.div>

      <div className="@container">
        <div className="grid grid-cols-12 gap-4 max-sm:gap-3">
          <section aria-label="Road monitoring KPIs" className="col-span-12 grid grid-cols-2 gap-4 max-sm:gap-2.5 @[760px]:grid-cols-4">
            <KpiTile
              i={0}
              tone="sky"
              label="Total Inspections"
              tip="Total image and video inspections persisted in SQLite."
              value={kpis.total_inspections}
              format={fmtInt}
              badgeText={`${kpis.geotagged_count} GPS`}
              badgeOk
              subtext="saved runs"
              more="See history"
              onMore={() => onGo("history")}
            >
              <MiniBars values={recentScores} />
            </KpiTile>

            <KpiTile
              i={1}
              tone="mint"
              label="Total Defects Logged"
              tip="Sum of D00, D10, D20, and D40 bounding boxes detected across inspections."
              value={kpis.total_detections}
              format={fmtInt}
              badgeText={`${poorCount} critical`}
              badgeOk={poorCount === 0}
              subtext="roads flagged"
              more="Run detection"
              onMore={() => onGo("detection")}
            >
              <Spark values={recentDets} />
            </KpiTile>

            <KpiTile
              i={2}
              tone="lemon"
              label="Avg Condition Score"
              tip="Calibrated 0–100 visual road surface screening score across all stored inspections."
              value={avgScore}
              format={fmtScore}
              badgeText={networkStatus}
              badgeOk={avgScore >= scoring.thresholds.good_min}
              subtext="/ 100 pts"
              more="Open damage map"
              onMore={() => onGo("map")}
            >
              <MiniRing share={avgScore / 100} />
            </KpiTile>

            <KpiTile
              i={3}
              tone="coral"
              label="Model mAP@50"
              tip="Measured validation mAP@50 of fine-tuned YOLOv8n (models/best.pt)."
              value={kpis.map50}
              format={fmtMap}
              badgeText={kpis.engine_ready ? "best.pt active" : "offline"}
              badgeOk={kpis.engine_ready}
              subtext={`P ${kpis.precision.toFixed(2)} · R ${kpis.recall.toFixed(2)}`}
              more="Scoring & specs"
              onMore={() => onGo("settings")}
            >
              <Equaliser values={perClassBars} />
            </KpiTile>
          </section>

          <Land i={1} className="cb-ocean col-span-12 flex flex-col p-5 max-sm:p-4 @[700px]:grid @[700px]:grid-cols-2 @[700px]:items-center @[700px]:gap-x-6 @[1100px]:col-span-4 @[1100px]:flex" label="Road network health">
            <header className="mb-3.5 flex min-h-8 items-center @[700px]:col-span-2">
              <h2 className="flex items-center gap-1.5 text-[15px] font-semibold">
                Road Network Health
                <InfoDot text="Average Condition Score across logged inspections: Good (>=75), Fair (45–74.9), Critical (<45). Visual screening indicator only." />
              </h2>
            </header>
            <HealthGauge score={avgScore} statusLabel={networkStatus} />
            <div className="flex flex-col @[1100px]:contents">
              <div className="mt-4 grid gap-1">
                <h3 className="text-sm font-semibold">
                  {networkStatus === "Good"
                    ? "Monitored network within Good range"
                    : networkStatus === "Fair"
                      ? "Scheduled maintenance advised"
                      : "Priority surface inspection recommended"}
                </h3>
                <p className="cb-muted text-[12.5px]">
                  {kpis.condition_counts.Good} Good · {kpis.condition_counts.Moderate} Fair · {kpis.condition_counts.Poor} Critical inspections logged (K = {scoring.calibration_k.toFixed(1)}).
                </p>
              </div>
              <button type="button" onClick={() => onGo("detection")} className="mt-auto inline-flex items-center gap-1.5 self-start pt-3.5 text-[12.5px] font-semibold underline decoration-[var(--cb-line-2)] underline-offset-[3px] hover:decoration-current">
                Run new road scan <ArrowRight size={14} aria-hidden="true" />
              </button>
            </div>
          </Land>

          <Land i={2} className="cb-pane col-span-12 p-5 max-sm:p-4 @[1100px]:col-span-8" label="Inspections and defect trends">
            <InspectionsTrendChart trend={trend} onInspect={onInspect} />
          </Land>

          <Land i={3} className="cb-pane col-span-12 p-5 max-sm:p-4 @[1100px]:col-span-7" label="Damage matrix">
            <DamageHeatmap inspections={recent_inspections} />
          </Land>

          <Land i={4} className="cb-pane col-span-12 p-5 max-sm:p-4 @[1100px]:col-span-5" label="Defect class distribution">
            <ClassDonut dist={class_distribution} totalDefects={kpis.total_detections} />
          </Land>
        </div>
      </div>
    </div>
  );
}

function LiveDetectionView({ data, onCompleted, toast }: {
  data: DashboardResponse | null;
  onCompleted: () => void;
  toast: (msg: string) => void;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);

  const [conf, setConf] = useState(data?.model.default_conf ?? 0.25);
  const [iou, setIou] = useState(data?.model.default_iou ?? 0.45);
  const [frameInterval, setFrameInterval] = useState(15);
  const [maxFrames, setMaxFrames] = useState(60);

  const presetEntries = useMemo(() => Object.entries(data?.gps?.presets ?? {}), [data]);
  const [gpsMode, setGpsMode] = useState<"auto" | "preset" | "manual" | "none">("auto");
  const [selectedPreset, setSelectedPreset] = useState<string>(presetEntries[0]?.[0] ?? "MAIT Rohini Sector-22, Delhi");
  const [latInput, setLatInput] = useState("28.7196");
  const [lonInput, setLonInput] = useState("77.0661");
  const [locLabel, setLocLabel] = useState("Field Inspection Site");
  const [notes, setNotes] = useState("");
  const [saveToDb, setSaveToDb] = useState(true);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<DetectResponse | null>(null);

  const activePreset = presetEntries.some(([k]) => k === selectedPreset)
    ? selectedPreset
    : (presetEntries[0]?.[0] ?? selectedPreset);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const handleSelectFile = (chosen: File | null) => {
    if (!chosen) return;
    setFile(chosen);
    setError(null);
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    if (chosen.type.startsWith("image/")) {
      setPreviewUrl(URL.createObjectURL(chosen));
    } else {
      setPreviewUrl(null);
    }
  };

  const isVideo = file ? /\.(mp4|avi|mov|mkv)$/i.test(file.name) || file.type.startsWith("video/") : false;

  const onDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragging(false);
    const dropped = e.dataTransfer.files?.[0];
    if (dropped) handleSelectFile(dropped);
  };

  const submitDetection = async () => {
    if (!file) {
      setError("Upload a road image or video first.");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("conf", String(conf));
      fd.append("iou", String(iou));
      fd.append("frame_interval", String(frameInterval));
      fd.append("max_frames", String(maxFrames));
      fd.append("gps_mode", gpsMode);
      fd.append("save_to_db", saveToDb ? "true" : "false");
      if (notes.trim()) fd.append("notes", notes.trim());

      if (gpsMode === "preset") {
        const coords = data?.gps?.presets?.[activePreset];
        if (coords) {
          fd.append("latitude", String(coords[0]));
          fd.append("longitude", String(coords[1]));
          fd.append("location_label", activePreset);
        }
      } else if (gpsMode === "manual") {
        fd.append("latitude", latInput);
        fd.append("longitude", lonInput);
        fd.append("location_label", locLabel);
      } else if (gpsMode === "auto") {
        const coords = data?.gps?.presets?.[activePreset];
        if (coords) {
          fd.append("latitude", String(coords[0]));
          fd.append("longitude", String(coords[1]));
          fd.append("location_label", activePreset);
        }
      }

      const res = await runDetection(fd);
      setResult(res);
      toast(`Detection complete (${res.assessment.total_detections} defects · ${res.assessment.condition_score.toFixed(1)}/100)`);
      onCompleted();
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to run road damage detection.";
      setError(msg);
      toast(msg);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="grid gap-4">
      <div className="grid gap-4 lg:grid-cols-[minmax(0,1.25fr)_minmax(0,0.95fr)]">
        <Land i={0} className="cb-pane grid content-start gap-4 p-5" label="Upload road media">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h2 className="text-[16px] font-semibold">Road Image or Video Input</h2>
              <p className="cb-faint text-[12.5px]">Runs YOLOv8n (`best.pt`) across D00, D10, D20, and D40 classes.</p>
            </div>
            <span className="cb-well rounded-full px-3 py-1 text-[11.5px] font-semibold">JPG · PNG · WEBP · MP4</span>
          </div>

          <div
            role="button"
            tabIndex={0}
            onClick={() => inputRef.current?.click()}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                inputRef.current?.click();
              }
            }}
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={onDrop}
            className={`grid cursor-pointer place-items-center gap-2 rounded-[18px] border-2 border-dashed p-7 text-center transition-colors ${dragging ? "border-[var(--cb-primary)] bg-[var(--cb-primary-soft)]" : "border-[var(--cb-line-2)] bg-[var(--cb-glass-2)] hover:bg-[var(--cb-glass-3)]"}`}
          >
            <input
              ref={inputRef}
              type="file"
              accept=".jpg,.jpeg,.png,.webp,.mp4,.avi,.mov,.mkv"
              className="sr-only"
              onChange={(e) => handleSelectFile(e.target.files?.[0] ?? null)}
            />
            <span className="cb-well grid h-12 w-12 place-items-center rounded-full">
              {isVideo ? <Film size={22} aria-hidden="true" /> : <Upload size={22} aria-hidden="true" />}
            </span>
            <div>
              <p className="text-[14px] font-semibold">
                {file ? file.name : "Drop a road image or survey video here, or click to browse"}
              </p>
              <p className="cb-faint mt-0.5 text-[12px]">
                {file ? `${(file.size / (1024 * 1024)).toFixed(2)} MB · ${isVideo ? "Video frame sampling" : "EXIF GPS auto-checked"}` : "Max 25 MB image or 150 MB video"}
              </p>
            </div>
          </div>

          {error && (
            <div role="alert" className="rounded-[14px] px-4 py-3 text-[13px] font-semibold" style={{ background: "var(--cb-down-soft)", color: "var(--cb-down)" }}>
              {error}
            </div>
          )}

          <div className="grid gap-3 border-t border-[var(--cb-line)] pt-4">
            <h3 className="flex items-center gap-1.5 text-[13.5px] font-semibold">
              <MapPin size={15} aria-hidden="true" /> Location / GPS Tagging
            </h3>
            <Segmented
              small
              label="GPS source"
              value={gpsMode}
              onChange={(v) => setGpsMode(v)}
              items={[
                { id: "auto", label: "Auto (EXIF/Preset)" },
                { id: "preset", label: "Preset" },
                { id: "manual", label: "Manual" },
                { id: "none", label: "No GPS" },
              ]}
            />
            {(gpsMode === "preset" || gpsMode === "auto") && presetEntries.length > 0 && (
              <label className="grid gap-1">
                <span className="cb-muted text-[12px] font-semibold">
                  {gpsMode === "auto" ? "Fallback corridor (if image has no EXIF GPS)" : "Preset corridor"}
                </span>
                <select className="cb-input" value={activePreset} onChange={(e) => setSelectedPreset(e.target.value)}>
                  {presetEntries.map(([name]) => <option key={name} value={name}>{name}</option>)}
                </select>
              </label>
            )}
            {gpsMode === "manual" && (
              <div className="grid gap-2.5 sm:grid-cols-3">
                <label className="grid gap-1">
                  <span className="cb-muted text-[12px] font-semibold">Latitude</span>
                  <input className="cb-input" value={latInput} onChange={(e) => setLatInput(e.target.value)} />
                </label>
                <label className="grid gap-1">
                  <span className="cb-muted text-[12px] font-semibold">Longitude</span>
                  <input className="cb-input" value={lonInput} onChange={(e) => setLonInput(e.target.value)} />
                </label>
                <label className="grid gap-1">
                  <span className="cb-muted text-[12px] font-semibold">Site label</span>
                  <input className="cb-input" value={locLabel} onChange={(e) => setLocLabel(e.target.value)} />
                </label>
              </div>
            )}
            <label className="grid gap-1">
              <span className="cb-muted text-[12px] font-semibold">Inspection notes (optional)</span>
              <input className="cb-input" placeholder="e.g. Post-monsoon arterial survey" value={notes} onChange={(e) => setNotes(e.target.value)} />
            </label>
          </div>
        </Land>

        <Land i={1} className="cb-pane grid content-start gap-4 p-5" label="Inference controls">
          <div className="flex items-center gap-2">
            <SlidersHorizontal size={17} aria-hidden="true" />
            <h2 className="text-[16px] font-semibold">Inference &amp; Scoring Parameters</h2>
          </div>

          <div className="grid gap-3.5 rounded-[16px] bg-[var(--cb-glass-2)] p-4 shadow-[inset_0_0_0_1px_var(--cb-line)]">
            <label className="grid gap-1.5">
              <span className="flex justify-between text-[13px] font-semibold">
                <span>Confidence Threshold</span>
                <span>{conf.toFixed(2)}</span>
              </span>
              <input type="range" min={0.1} max={0.9} step={0.05} value={conf} onChange={(e) => setConf(Number(e.target.value))} className="w-full" />
            </label>

            <label className="grid gap-1.5">
              <span className="flex justify-between text-[13px] font-semibold">
                <span>NMS IoU Threshold</span>
                <span>{iou.toFixed(2)}</span>
              </span>
              <input type="range" min={0.2} max={0.8} step={0.05} value={iou} onChange={(e) => setIou(Number(e.target.value))} className="w-full" />
            </label>

            {isVideo && (
              <>
                <label className="grid gap-1.5">
                  <span className="flex justify-between text-[13px] font-semibold">
                    <span>Process every Nth frame</span>
                    <span>{frameInterval}</span>
                  </span>
                  <input type="range" min={5} max={60} step={5} value={frameInterval} onChange={(e) => setFrameInterval(Number(e.target.value))} className="w-full" />
                </label>
                <label className="grid gap-1.5">
                  <span className="flex justify-between text-[13px] font-semibold">
                    <span>Max sampled frames</span>
                    <span>{maxFrames}</span>
                  </span>
                  <input type="range" min={10} max={120} step={10} value={maxFrames} onChange={(e) => setMaxFrames(Number(e.target.value))} className="w-full" />
                </label>
              </>
            )}

            <label className="flex cursor-pointer items-center gap-2.5 pt-1 text-[13px] font-semibold">
              <input type="checkbox" checked={saveToDb} onChange={(e) => setSaveToDb(e.target.checked)} className="h-4 w-4" />
              <span>Save inspection to SQLite history &amp; generate PDF report</span>
            </label>
          </div>

          <button type="button" disabled={loading || !file} onClick={submitDetection} className="cb-btn cb-btn-ink h-11 w-full text-[14px]">
            <Camera size={17} aria-hidden="true" />
            {loading ? "Running YOLOv8n Detection..." : "Run Road Damage Detection"}
          </button>

          <div className="cb-well rounded-[14px] p-3.5 text-[12.5px]">
            <b className="block font-semibold">Formula Reference</b>
            <p className="cb-muted mt-1">
              Condition Score = 100 - min(100, {data?.scoring.calibration_k.toFixed(1) ?? "101.0"} × B), where B weights D00(1), D10(2), D20(3), and D40(4) box areas over frame area.
            </p>
          </div>
        </Land>
      </div>

      {result && (
        <Land i={2} className="cb-pane grid gap-4 p-5" label="Detection output">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--cb-line)] pb-4">
            <div className="flex flex-wrap items-center gap-2.5">
              <h2 className="text-[18px] font-semibold">{result.inspection_code}</h2>
              <StatusPill label={result.assessment.condition_label} />
              <span className="cb-well rounded-full px-3 py-1 text-[12px] font-semibold">{result.assessment.priority_level}</span>
            </div>
            <div className="flex flex-wrap gap-2">
              {result.annotated_image_data_url && (
                <a href={result.annotated_image_data_url} download={`${result.inspection_code}_annotated.png`} className="cb-btn cb-btn-sm">
                  <Download size={14} aria-hidden="true" />
                  Annotated PNG
                </a>
              )}
              {result.annotated_video_url && (
                <a href={resolveApiUrl(result.annotated_video_url)} download={`${result.inspection_code}_annotated.mp4`} className="cb-btn cb-btn-sm">
                  <Download size={14} aria-hidden="true" />
                  Annotated MP4
                </a>
              )}
              {result.report_pdf_url && (
                <a href={resolveApiUrl(result.report_pdf_url)} target="_blank" rel="noreferrer" className="cb-btn cb-btn-ink cb-btn-sm">
                  <FileText size={14} aria-hidden="true" />
                  Download PDF Report
                </a>
              )}
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <div className="cb-tile cb-sky p-3.5">
              <small className="cb-muted text-xs font-semibold">Condition Score</small>
              <p className="mt-1 text-[24px] font-semibold">{result.assessment.condition_score.toFixed(1)} / 100</p>
            </div>
            <div className="cb-tile cb-mint p-3.5">
              <small className="cb-muted text-xs font-semibold">Detected Defects</small>
              <p className="mt-1 text-[24px] font-semibold">{result.assessment.total_detections}</p>
            </div>
            <div className="cb-tile cb-lemon p-3.5">
              <small className="cb-muted text-xs font-semibold">Damage Burden (B)</small>
              <p className="mt-1 text-[24px] font-semibold">{result.assessment.damage_burden.toFixed(5)}</p>
            </div>
            <div className="cb-tile cb-coral p-3.5">
              <small className="cb-muted text-xs font-semibold">Inference Latency</small>
              <p className="mt-1 text-[24px] font-semibold">{result.inference_ms.toFixed(1)} ms</p>
            </div>
          </div>

          <div className="cb-well flex flex-wrap items-center justify-between gap-2 rounded-[14px] px-4 py-2.5 text-[12.5px]">
            <span><strong>Formula:</strong> {result.assessment.formula_explanation}</span>
            <span>
              <strong>GPS:</strong>{" "}
              {result.gps.found
                ? `${result.gps.latitude?.toFixed(5)}, ${result.gps.longitude?.toFixed(5)} (${result.gps.gps_source.toUpperCase()} — ${result.gps.location_label})`
                : result.gps.exif_message}
            </span>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            {previewUrl && (
              <figure className="grid gap-1.5">
                <img src={previewUrl} alt="Original uploaded road surface" className="max-h-[380px] w-full rounded-[16px] object-contain bg-black/5" />
                <figcaption className="cb-faint text-center text-xs">Original: {result.source_filename}</figcaption>
              </figure>
            )}
            {result.annotated_image_data_url && (
              <figure className={`grid gap-1.5 ${!previewUrl ? "md:col-span-2" : ""}`}>
                <img src={result.annotated_image_data_url} alt="YOLOv8n annotated output" className="max-h-[380px] w-full rounded-[16px] object-contain bg-black/5" />
                <figcaption className="cb-faint text-center text-xs">
                  {result.source_type === "video" ? `Representative keyframe (${result.frames_processed} frames sampled)` : "Annotated YOLOv8n detections"}
                </figcaption>
              </figure>
            )}
          </div>

          {result.keyframes.length > 0 && (
            <div className="grid gap-2">
              <h3 className="text-[14px] font-semibold">Sampled Video Keyframes</h3>
              <div className="grid gap-3 sm:grid-cols-3">
                {result.keyframes.map((kf) => (
                  <figure key={kf.frame_index} className="cb-well overflow-hidden rounded-[14px] p-2">
                    <img src={kf.image_data_url} alt={`Frame ${kf.frame_index}`} className="h-40 w-full rounded-[10px] object-cover" />
                    <figcaption className="cb-muted mt-1.5 text-center text-xs font-semibold">
                      Frame #{kf.frame_index} · {kf.detections} detections
                    </figcaption>
                  </figure>
                ))}
              </div>
            </div>
          )}

          {result.detections.length > 0 ? (
            <div className="cb-scroll overflow-x-auto rounded-[16px] shadow-[inset_0_0_0_1px_var(--cb-line)]" tabIndex={0} role="region" aria-label="Detected bounding boxes">
              <table className="w-full border-collapse text-[13px]">
                <thead>
                  <tr className="cb-muted bg-[var(--cb-surface-2)] text-left text-xs">
                    <th scope="col" className="border-b border-[var(--cb-line)] px-4 py-2.5 font-semibold">Class</th>
                    <th scope="col" className="border-b border-[var(--cb-line)] px-3 py-2.5 font-semibold">Frame</th>
                    <th scope="col" className="border-b border-[var(--cb-line)] px-3 py-2.5 text-right font-semibold">Confidence</th>
                    <th scope="col" className="border-b border-[var(--cb-line)] px-3 py-2.5 text-right font-semibold">Box Area (px²)</th>
                    <th scope="col" className="border-b border-[var(--cb-line)] px-4 py-2.5 text-right font-semibold">Weight</th>
                  </tr>
                </thead>
                <tbody>
                  {result.detections.map((d, idx) => (
                    <tr key={`${d.class_code}-${idx}`} className="cb-row border-b border-[var(--cb-line)] last:border-b-0">
                      <td className="px-4 py-2 font-semibold">{d.class_code} · {d.class_name}</td>
                      <td className="cb-muted px-3 py-2">{d.frame_index}</td>
                      <td className="px-3 py-2 text-right font-semibold">{(d.confidence * 100).toFixed(1)}%</td>
                      <td className="px-3 py-2 text-right">{Math.round(d.box_area).toLocaleString()}</td>
                      <td className="px-4 py-2 text-right font-semibold">{d.weight}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="cb-well rounded-[14px] px-4 py-3 text-[13px] font-medium">
              No road damage bounding boxes exceeded the confidence threshold ({conf.toFixed(2)}).
            </div>
          )}
        </Land>
      )}
    </div>
  );
}

function DamageMapView({ inspections, theme, onInspect }: {
  inspections: InspectionRecord[];
  theme: CorbelTheme;
  onInspect: (id: number) => void;
}) {
  const [filter, setFilter] = useState<"All" | ConditionLabel>("All");
  const geo = useMemo(() => {
    const withGps = inspections.filter((r) => r.latitude !== null && r.longitude !== null);
    if (filter === "All") return withGps;
    return withGps.filter((r) => r.condition_label === filter);
  }, [inspections, filter]);

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2.5">
        <Segmented
          small
          label="Map condition filter"
          value={filter}
          onChange={setFilter}
          items={[
            { id: "All", label: "All Sites" },
            { id: "Good", label: "Good" },
            { id: "Moderate", label: "Fair" },
            { id: "Poor", label: "Critical" },
          ]}
        />
        <span className="cb-faint text-[12.5px]">
          Showing {geo.length} geo-tagged inspections (EXIF GPS + corridor coordinates)
        </span>
      </div>

      <Land i={0} className="cb-pane grid gap-3 p-4" label="Geospatial damage map">
        <DamageMapCanvas records={geo} dark={theme === "dark"} onSelect={onInspect} />
        <p className="cb-faint text-[12px]">
          Marker colors: Green = Good (&gt;=75), Amber = Fair (45–74.9), Red = Critical (&lt;45). Note: EXIF GPS represents camera capture location, not individual detection bounding-box coordinates.
        </p>
      </Land>

      {geo.length > 0 && (
        <Land i={1} className="cb-pane overflow-hidden" label="Geo-tagged inspections list">
          <div className="cb-scroll overflow-x-auto" tabIndex={0} role="region" aria-label="Geo-tagged inspections table">
            <table className="w-full border-collapse text-[13.5px]">
              <thead>
                <tr className="cb-muted bg-[var(--cb-surface-2)] text-left text-xs">
                  <th scope="col" className="border-b border-[var(--cb-line)] py-2.5 pl-5 pr-3 font-semibold">Inspection</th>
                  <th scope="col" className="border-b border-[var(--cb-line)] px-3 py-2.5 font-semibold">Location</th>
                  <th scope="col" className="border-b border-[var(--cb-line)] px-3 py-2.5 font-semibold">Coordinates</th>
                  <th scope="col" className="border-b border-[var(--cb-line)] px-3 py-2.5 font-semibold">GPS Source</th>
                  <th scope="col" className="border-b border-[var(--cb-line)] px-3 py-2.5 text-right font-semibold">Score</th>
                  <th scope="col" className="border-b border-[var(--cb-line)] py-2.5 pl-3 pr-5 font-semibold">Status</th>
                </tr>
              </thead>
              <tbody>
                {geo.map((r) => (
                  <tr
                    key={r.id}
                    tabIndex={0}
                    onClick={() => onInspect(r.id)}
                    onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onInspect(r.id); } }}
                    className="cb-row cursor-pointer border-b border-[var(--cb-line)] last:border-b-0"
                  >
                    <td className="py-2.5 pl-5 pr-3 font-semibold">{r.inspection_code}</td>
                    <td className="px-3 py-2.5">{r.location_label || "Field Inspection"}</td>
                    <td className="cb-muted px-3 py-2.5 font-mono text-xs">{r.latitude?.toFixed(5)}, {r.longitude?.toFixed(5)}</td>
                    <td className="cb-muted px-3 py-2.5 uppercase text-xs font-semibold">{r.gps_source}</td>
                    <td className="px-3 py-2.5 text-right font-semibold">{r.condition_score.toFixed(1)}</td>
                    <td className="py-2.5 pl-3 pr-5"><StatusPill label={r.condition_label} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Land>
      )}
    </div>
  );
}

type CondFilter = "All" | ConditionLabel;
function ReportsHistoryView({ inspections, onInspect, onExportCsv }: {
  inspections: InspectionRecord[];
  onInspect: (id: number) => void;
  onExportCsv: () => void;
}) {
  const [cond, setCond] = useState<CondFilter>("All");
  const [srcType, setSrcType] = useState<"All" | "image" | "video">("All");
  const [query, setQuery] = useState("");

  const counts = useMemo(() => ({
    All: inspections.length,
    Good: inspections.filter((r) => r.condition_label === "Good").length,
    Moderate: inspections.filter((r) => r.condition_label === "Moderate").length,
    Poor: inspections.filter((r) => r.condition_label === "Poor").length,
  }), [inspections]);

  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    return inspections.filter((r) => {
      if (cond !== "All" && r.condition_label !== cond) return false;
      if (srcType !== "All" && r.source_type !== srcType) return false;
      if (!q) return true;
      return `${r.inspection_code} ${r.source_filename} ${r.location_label ?? ""}`.toLowerCase().includes(q);
    });
  }, [inspections, cond, srcType, query]);

  const avgScore = inspections.length ? inspections.reduce((s, r) => s + r.condition_score, 0) / inspections.length : 0;
  const stats = [
    { label: "Total Inspections", value: inspections.length, fmt: fmtInt, meta: `${inspections.filter((r) => r.source_type === "image").length} images · ${inspections.filter((r) => r.source_type === "video").length} videos` },
    { label: "Critical (Poor)", value: counts.Poor, fmt: fmtInt, meta: "priority repair review" },
    { label: "Geo-Tagged Sites", value: inspections.filter((r) => r.latitude !== null).length, fmt: fmtInt, meta: "plotted on Damage Map" },
    { label: "Avg Condition", value: avgScore, fmt: (n: number) => `${n.toFixed(1)} / 100`, meta: "SQLite mean score" },
  ];

  return (
    <div className="flex flex-col gap-4">
      <section aria-label="Inspection summary" className="grid grid-cols-2 gap-4 max-sm:gap-2.5 xl:grid-cols-4">
        {stats.map((s, i) => (
          <motion.div
            key={s.label}
            className={`${i === 0 ? "cb-tile cb-sky" : "cb-pane"} grid min-w-0 content-start gap-1.5 rounded-[22px] px-5 py-[18px] max-sm:p-4`}
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, ease: EXPO, delay: 0.08 + i * 0.06 }}
          >
            <p className="cb-muted text-[12.5px] font-semibold">{s.label}</p>
            <p className="text-[26px] font-semibold leading-[1.1] tracking-[-0.025em] max-sm:text-[22px]"><Count value={s.value} format={s.fmt} duration={0.9} /></p>
            <p className="cb-faint truncate text-[12.5px]">{s.meta}</p>
          </motion.div>
        ))}
      </section>

      <div className="grid gap-3">
        <div className="cb-noscroll -m-[3px] overflow-x-auto p-[3px]">
          <Segmented
            tabs
            label="Filter inspections by condition"
            value={cond}
            onChange={setCond}
            counts={counts}
            items={[
              { id: "All", label: "All" },
              { id: "Good", label: "Good" },
              { id: "Moderate", label: "Fair" },
              { id: "Poor", label: "Critical" },
            ]}
          />
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="flex gap-1.5" role="group" aria-label="Source media type">
            {(["All", "image", "video"] as const).map((t) => (
              <button
                key={t}
                type="button"
                aria-pressed={srcType === t}
                onClick={() => setSrcType(t)}
                className={`h-8 rounded-full px-[13px] text-[12.5px] font-semibold transition-colors ${srcType === t ? "bg-[var(--cb-pill)] text-[var(--cb-on-pill)]" : "cb-muted bg-[var(--cb-glass-2)] shadow-[inset_0_0_0_1px_var(--cb-line)] hover:text-[var(--cb-text)]"}`}
              >
                {t === "All" ? "All media" : t === "image" ? "Images" : "Videos"}
              </button>
            ))}
          </div>
          <label className="relative ml-auto min-w-0 flex-[1_1_220px] sm:max-w-[300px]">
            <span className="sr-only">Search inspections</span>
            <Search size={16} className="cb-faint pointer-events-none absolute left-[13px] top-1/2 -translate-y-1/2" aria-hidden="true" />
            <input className="cb-input rounded-full pl-9" placeholder="ID, filename or location" value={query} onChange={(e) => setQuery(e.target.value)} />
          </label>
          <button type="button" className="cb-btn cb-btn-sm" onClick={onExportCsv}>
            <Download size={14} aria-hidden="true" />
            Export CSV
          </button>
        </div>
      </div>

      <Land i={2} className="cb-pane overflow-hidden" label="Inspections history table">
        <div className="cb-scroll overflow-x-auto" tabIndex={0} role="region" aria-label="Saved road inspections">
          <table className="w-full border-collapse text-[13.5px]">
            <thead>
              <tr className="cb-muted bg-[var(--cb-surface-2)] text-left text-xs">
                <th scope="col" className="whitespace-nowrap border-b border-[var(--cb-line)] py-2.5 pl-5 pr-3 font-semibold">Inspection ID</th>
                <th scope="col" className="whitespace-nowrap border-b border-[var(--cb-line)] px-3 py-2.5 font-semibold">Source &amp; Site</th>
                <th scope="col" className="whitespace-nowrap border-b border-[var(--cb-line)] px-3 py-2.5 font-semibold max-md:hidden">Timestamp</th>
                <th scope="col" className="whitespace-nowrap border-b border-[var(--cb-line)] px-3 py-2.5 text-right font-semibold">Defects</th>
                <th scope="col" className="whitespace-nowrap border-b border-[var(--cb-line)] px-3 py-2.5 text-right font-semibold">Score</th>
                <th scope="col" className="whitespace-nowrap border-b border-[var(--cb-line)] px-3 py-2.5 font-semibold">Status</th>
                <th scope="col" className="whitespace-nowrap border-b border-[var(--cb-line)] py-2.5 pl-3 pr-5 text-right font-semibold">PDF</th>
              </tr>
            </thead>
            <tbody>
              {shown.map((rec) => (
                <tr
                  key={rec.id}
                  tabIndex={0}
                  onClick={() => onInspect(rec.id)}
                  onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onInspect(rec.id); } }}
                  className="cb-row cursor-pointer border-b border-[var(--cb-line)] last:border-b-0"
                >
                  <td className="whitespace-nowrap py-2.5 pl-5 pr-3 font-semibold">{rec.inspection_code}</td>
                  <td className="px-3 py-2.5">
                    <b className="block font-semibold">{rec.source_filename}</b>
                    <small className="cb-faint block text-xs">{rec.location_label || "No GPS label"} · {rec.source_type}</small>
                  </td>
                  <td className="cb-muted whitespace-nowrap px-3 py-2.5 text-xs max-md:hidden">{rec.created_at}</td>
                  <td className="px-3 py-2.5 text-right font-semibold">{rec.total_detections}</td>
                  <td className="px-3 py-2.5 text-right font-semibold">{rec.condition_score.toFixed(1)}</td>
                  <td className="px-3 py-2.5"><StatusPill label={rec.condition_label} /></td>
                  <td className="py-2.5 pl-3 pr-5 text-right" onClick={(e) => e.stopPropagation()}>
                    <a
                      href={resolveApiUrl(rec.report_pdf_url)}
                      target="_blank"
                      rel="noreferrer"
                      className="cb-btn cb-btn-sm"
                      aria-label={`Download PDF report for ${rec.inspection_code}`}
                    >
                      <FileText size={13} aria-hidden="true" />
                      PDF
                    </a>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {shown.length === 0 && (
            <div className="cb-muted grid place-items-center gap-1 py-12 text-center">
              <b className="text-[var(--cb-text)]">No matching inspections</b>
              <span>Adjust filters or run a new road scan in Live Detection.</span>
            </div>
          )}
        </div>
      </Land>
    </div>
  );
}

/* =========================================================================
   Inspection Detail Drawer (Sheet)
   ========================================================================= */
function Sheet({ open, onClose, title, children, footer }: { open: boolean; onClose: () => void; title: ReactNode; children: ReactNode; footer?: ReactNode }) {
  const closeRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open) return;
    const t = window.setTimeout(() => closeRef.current?.focus(), 60);
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => {
      window.clearTimeout(t);
      window.removeEventListener("keydown", onKey);
    };
  }, [open, onClose]);

  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-[70]">
          <motion.div className="absolute inset-0 bg-[rgba(14,24,32,.28)] backdrop-blur-[6px] [.cb[data-theme=dark]_&]:bg-black/60" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.22 }} onClick={onClose} />
          <motion.div
            role="dialog"
            aria-modal="true"
            aria-label={typeof title === "string" ? title : "Inspection Details"}
            className="cb-float absolute bottom-3 right-3 top-3 flex w-[min(490px,calc(100vw-24px))] flex-col overflow-hidden rounded-[28px] max-sm:inset-0 max-sm:w-full max-sm:rounded-none"
            initial={{ x: "105%" }}
            animate={{ x: 0 }}
            exit={{ x: "105%" }}
            transition={{ duration: 0.5, ease: EXPO }}
          >
            <div className="flex items-center gap-2.5 border-b border-[var(--cb-line)] px-[22px] py-5">
              <h2 className="text-[20px] font-bold tracking-[-0.02em]">{title}</h2>
              <button ref={closeRef} type="button" onClick={onClose} aria-label="Close" className="cb-muted ml-auto grid h-9 w-9 place-items-center rounded-full hover:bg-[var(--cb-well)] hover:text-[var(--cb-text)]">
                <X size={18} aria-hidden="true" />
              </button>
            </div>
            <div className="cb-scroll grid flex-1 content-start gap-4 overflow-y-auto p-[22px]">{children}</div>
            {footer && <div className="flex items-center justify-end gap-2 border-t border-[var(--cb-line)] px-[22px] py-3.5">{footer}</div>}
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}

function InspectionSheet({ record, onClose, onDelete }: {
  record: InspectionRecord | null;
  onClose: () => void;
  onDelete: (id: number) => void;
}) {
  return (
    <Sheet
      open={!!record}
      onClose={onClose}
      title={record ? record.inspection_code : "Inspection"}
      footer={record && (
        <>
          <button type="button" className="cb-btn cb-btn-ghost cb-btn-sm" onClick={() => onDelete(record.id)}>
            <Trash2 size={14} aria-hidden="true" />
            Delete
          </button>
          <a href={resolveApiUrl(record.report_pdf_url)} target="_blank" rel="noreferrer" className="cb-btn cb-btn-ink cb-btn-sm">
            <FileText size={14} aria-hidden="true" />
            Download PDF Report
          </a>
        </>
      )}
    >
      {record && (
        <>
          <div className="cb-faint flex flex-wrap items-center gap-x-3 gap-y-1 text-[12.5px]">
            <StatusPill label={record.condition_label} />
            <span>{record.created_at}</span>
            <span>{record.source_type.toUpperCase()}</span>
          </div>

          {record.annotated_image_url && (
            <img
              src={resolveApiUrl(record.annotated_image_url)}
              alt={`Annotated output for ${record.inspection_code}`}
              className="max-h-[240px] w-full rounded-[16px] object-contain bg-black/5"
            />
          )}

          <div className="grid grid-cols-2 gap-3">
            <div className="cb-well rounded-[14px] p-3">
              <small className="cb-faint block text-xs font-semibold">Condition Score</small>
              <b className="text-[18px] font-semibold">{record.condition_score.toFixed(1)} / 100</b>
            </div>
            <div className="cb-well rounded-[14px] p-3">
              <small className="cb-faint block text-xs font-semibold">Damage Burden (B)</small>
              <b className="text-[18px] font-semibold">{record.damage_burden.toFixed(5)}</b>
            </div>
          </div>

          <div className="cb-well grid gap-1 rounded-[14px] p-3.5 text-[13px]">
            <div><strong>Source:</strong> {record.source_filename} ({record.image_width} × {record.image_height}, {record.frames_processed} frame(s))</div>
            <div><strong>Priority:</strong> {record.priority_level}</div>
            <div>
              <strong>GPS:</strong>{" "}
              {record.latitude !== null && record.longitude !== null
                ? `${record.latitude.toFixed(5)}, ${record.longitude.toFixed(5)} (${record.gps_source.toUpperCase()} — ${record.location_label || "Site"})`
                : "Not tagged"}
            </div>
            {record.assessment?.formula_explanation && (
              <div className="cb-muted mt-1 text-xs">{record.assessment.formula_explanation}</div>
            )}
          </div>

          {record.detections && record.detections.length > 0 && (
            <div className="grid gap-2 border-t border-[var(--cb-line)] pt-3">
              <h3 className="text-[14px] font-semibold">Detections ({record.detections.length})</h3>
              <ul className="m-0 grid list-none gap-2 p-0">
                {record.detections.slice(0, 12).map((d, idx) => (
                  <li key={idx} className="cb-well flex items-center justify-between rounded-[12px] px-3 py-2 text-[12.5px]">
                    <span><strong>{d.class_code}</strong> · {d.class_name} (f#{d.frame_index})</span>
                    <span className="font-semibold">{(d.confidence * 100).toFixed(1)}% · {Math.round(d.box_area)} px²</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </>
      )}
    </Sheet>
  );
}

/* =========================================================================
   Settings, Model Evaluation & Condition Methodology View
   ========================================================================= */
const PALETTE_OPTS: { id: CorbelPalette; label: string; sw: string[] }[] = [
  { id: "mono", label: "Mono", sw: ["#121212", "#ffffff", "#e2e2de", "#a6a6a1"] },
  { id: "pastel", label: "Pastel", sw: ["#a9d2f1", "#a7e1ca", "#f1e08f", "#f6b4a3"] },
  { id: "ocean", label: "Ocean", sw: ["#173f5f", "#9fcbef", "#9fdce0", "#8fc6d6"] },
  { id: "sage", label: "Sage", sw: ["#234a3a", "#bfe0c4", "#ece2a8", "#e9c9a7"] },
];

function SettingsMethodologyView({ data, theme, palette, onTheme, onPalette }: {
  data: DashboardResponse | null;
  theme: CorbelTheme;
  palette: CorbelPalette;
  onTheme: (t: CorbelTheme, el?: HTMLElement | null) => void;
  onPalette: (p: CorbelPalette) => void;
}) {
  return (
    <div className="grid gap-4">
      <Land i={0} className="cb-pane grid gap-4 p-5" label="Appearance preferences">
        <header>
          <h2 className="text-[17px] font-semibold">Appearance</h2>
          <p className="cb-faint text-[13px]">Applies immediately across all ROADGUARD AI views.</p>
        </header>
        <div className="flex flex-wrap items-center justify-between gap-4 border-t border-[var(--cb-line)] pt-4">
          <div>
            <b className="block font-semibold">Theme</b>
            <small className="cb-faint text-xs">Light or dark glass interface.</small>
          </div>
          <Segmented
            items={[{ id: "light", label: "Light" }, { id: "dark", label: "Dark" }]}
            value={theme}
            label="Theme"
            onChange={(t) => onTheme(t, document.activeElement instanceof HTMLElement ? document.activeElement : null)}
          />
        </div>
        <div className="flex flex-wrap items-center justify-between gap-4 border-t border-[var(--cb-line)] pt-4">
          <div>
            <b className="block font-semibold">Colour Palette</b>
            <small className="cb-faint text-xs">Four matching bento palettes.</small>
          </div>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            {PALETTE_OPTS.map((p) => {
              const on = p.id === palette;
              return (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => onPalette(p.id)}
                  className={`flex items-center gap-2 rounded-[14px] p-2 pr-3 text-[13px] font-semibold transition-all ${on ? "bg-[var(--cb-glass-3)] shadow-[inset_0_0_0_1.5px_var(--cb-text)]" : "bg-[var(--cb-glass-2)] shadow-[inset_0_0_0_1px_var(--cb-line-2)]"}`}
                >
                  <span className="grid h-7 w-7 grid-cols-2 overflow-hidden rounded-[8px]">
                    {p.sw.map((c) => <i key={c} style={{ background: c }} />)}
                  </span>
                  {p.label}
                </button>
              );
            })}
          </div>
        </div>
      </Land>

      {data && (
        <Land i={1} className="cb-pane grid gap-4 p-5" label="Model validation and scoring methodology">
          <header>
            <h2 className="text-[17px] font-semibold">Model Performance &amp; Condition Formula</h2>
            <p className="cb-faint text-[13px]">
              {data.model.architecture} ({data.model.weights_file}) · Dataset: {data.model.dataset.name} · Evaluated: {data.model.evaluated_at}
            </p>
          </header>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="cb-well rounded-[14px] p-3"><small className="cb-faint text-xs">mAP@50</small><b className="block text-[20px] font-semibold">{data.kpis.map50.toFixed(4)}</b></div>
            <div className="cb-well rounded-[14px] p-3"><small className="cb-faint text-xs">mAP@50-95</small><b className="block text-[20px] font-semibold">{data.kpis.map50_95.toFixed(4)}</b></div>
            <div className="cb-well rounded-[14px] p-3"><small className="cb-faint text-xs">Precision / Recall</small><b className="block text-[20px] font-semibold">{data.kpis.precision.toFixed(2)} / {data.kpis.recall.toFixed(2)}</b></div>
            <div className="cb-well rounded-[14px] p-3"><small className="cb-faint text-xs">Calibrated K</small><b className="block text-[20px] font-semibold">{data.scoring.calibration_k.toFixed(1)}</b></div>
          </div>

          {data.model.per_class.length > 0 && (
            <div className="cb-scroll overflow-x-auto rounded-[16px] shadow-[inset_0_0_0_1px_var(--cb-line)]">
              <table className="w-full border-collapse text-[13px]">
                <thead>
                  <tr className="cb-muted bg-[var(--cb-surface-2)] text-left text-xs">
                    <th scope="col" className="border-b border-[var(--cb-line)] px-4 py-2.5 font-semibold">Class</th>
                    <th scope="col" className="border-b border-[var(--cb-line)] px-3 py-2.5 text-right font-semibold">Precision</th>
                    <th scope="col" className="border-b border-[var(--cb-line)] px-3 py-2.5 text-right font-semibold">Recall</th>
                    <th scope="col" className="border-b border-[var(--cb-line)] px-3 py-2.5 text-right font-semibold">F1</th>
                    <th scope="col" className="border-b border-[var(--cb-line)] px-4 py-2.5 text-right font-semibold">mAP@50</th>
                  </tr>
                </thead>
                <tbody>
                  {data.model.per_class.map((c) => (
                    <tr key={c.class_code} className="border-b border-[var(--cb-line)] last:border-b-0">
                      <td className="px-4 py-2 font-semibold">{c.class_code} · {CLASS_META[c.class_code]?.name ?? ""}</td>
                      <td className="px-3 py-2 text-right">{c.precision.toFixed(4)}</td>
                      <td className="px-3 py-2 text-right">{c.recall.toFixed(4)}</td>
                      <td className="px-3 py-2 text-right">{c.f1.toFixed(4)}</td>
                      <td className="px-4 py-2 text-right font-semibold">{c.map50.toFixed(4)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="rounded-[14px] px-4 py-3 text-[12.5px]" style={{ background: "var(--cb-warn-soft)", color: "var(--cb-warn)" }}>
            <strong>Scope Disclaimer:</strong> {data.app.disclaimer}
          </div>
        </Land>
      )}
    </div>
  );
}

/* =========================================================================
   Main ROADGUARD AI Shell
   ========================================================================= */
type View = "dashboard" | "detection" | "map" | "history" | "settings";
const TITLES: Record<View, string> = {
  dashboard: "Road Monitoring",
  detection: "Live Detection",
  map: "Damage Map",
  history: "Reports & History",
  settings: "Model & Appearance",
};
const DOCK_VIEWS: { id: View; label: string; icon: LucideIcon }[] = [
  { id: "dashboard", label: "Dashboard", icon: LayoutGrid },
  { id: "detection", label: "Live Detection", icon: Camera },
  { id: "map", label: "Damage Map", icon: Globe },
  { id: "history", label: "Reports & History", icon: History },
  { id: "settings", label: "Model & Settings", icon: Settings },
];

export default function CorbelDashboard({
  storeName = "ROADGUARD AI",
  ownerName = "MAIT Delhi",
  palette: paletteProp = "mono",
  theme: themeProp = "light",
  className = "",
}: CorbelDashboardProps) {
  const reduce = useReducedMotion();
  const rootRef = useRef<HTMLDivElement>(null);
  const mainRef = useRef<HTMLElement>(null);

  const [theme, setTheme] = useState<CorbelTheme>(themeProp);
  const [palette, setPalette] = useState<CorbelPalette>(paletteProp);
  const [view, setView] = useState<View>("dashboard");
  const [dashboard, setDashboard] = useState<DashboardResponse | null>(null);
  const [inspections, setInspections] = useState<InspectionRecord[]>([]);
  const [selectedInspection, setSelectedInspection] = useState<InspectionRecord | null>(null);
  const [bell, setBell] = useState(false);
  const [toasts, setToasts] = useState<{ id: number; text: string }[]>([]);

  const toast = useCallback((text: string) => {
    const id = Date.now() + Math.random();
    setToasts((t) => [...t.slice(-2), { id, text }]);
    window.setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 3000);
  }, []);

  const refreshData = useCallback(async () => {
    try {
      const [dash, list] = await Promise.all([fetchDashboard(), fetchInspections()]);
      setDashboard(dash);
      setInspections(list.inspections);
    } catch {
      /* handled softly in empty states if API is starting */
    }
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([fetchDashboard(), fetchInspections()])
      .then(([dash, list]) => {
        if (!active) return;
        setDashboard(dash);
        setInspections(list.inspections);
      })
      .catch(() => {
        /* handled softly in empty states if API is starting */
      });
    return () => {
      active = false;
    };
  }, []);

  const go = useCallback((v: View) => {
    setView(v);
    setBell(false);
    mainRef.current?.scrollTo({ top: 0 });
  }, []);

  const openInspection = useCallback(async (id: number) => {
    try {
      const detail = await fetchInspectionDetail(id);
      setSelectedInspection(detail);
    } catch {
      toast("Could not load inspection details.");
    }
  }, [toast]);

  const handleDeleteInspection = useCallback(async (id: number) => {
    try {
      await deleteInspectionRecord(id);
      setSelectedInspection(null);
      toast("Inspection deleted from SQLite.");
      refreshData();
    } catch {
      toast("Delete failed.");
    }
  }, [refreshData, toast]);

  const handleExportCsv = useCallback(() => {
    window.open(resolveApiUrl("/api/reports/export/csv"), "_blank", "noopener,noreferrer");
  }, []);

  const setThemeTo = (next: CorbelTheme, btn?: HTMLElement | null) => {
    if (next === theme) return;
    const flip = () => {
      if (rootRef.current) rootRef.current.dataset.theme = next;
      setTheme(next);
    };
    const doc = document as Document & { startViewTransition?: (cb: () => void) => { ready: Promise<void> } };
    if (!doc.startViewTransition || reduce || !btn) {
      flip();
      return;
    }
    const r = btn.getBoundingClientRect();
    const x = r.left + r.width / 2;
    const y = r.top + r.height / 2;
    const end = Math.hypot(Math.max(x, window.innerWidth - x), Math.max(y, window.innerHeight - y));
    doc.startViewTransition(flip).ready.then(() => {
      document.documentElement.animate(
        { clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${end}px at ${x}px ${y}px)`] },
        { duration: 600, easing: "cubic-bezier(.65,0,.35,1)", pseudoElement: "::view-transition-new(root)" },
      );
    }).catch(() => {});
  };

  useEffect(() => {
    if (!bell) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setBell(false); };
    const onDown = (e: PointerEvent) => { if (!(e.target as HTMLElement).closest("[data-cb-bell]")) setBell(false); };
    window.addEventListener("keydown", onKey);
    window.addEventListener("pointerdown", onDown);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("pointerdown", onDown);
    };
  }, [bell]);

  const poorAlerts = useMemo(() => inspections.filter((r) => r.condition_label === "Poor").slice(0, 4), [inspections]);

  const navTabs: PillItem<View>[] = [
    { id: "dashboard", label: "Dashboard" },
    { id: "detection", label: "Live Detection" },
    { id: "map", label: "Damage Map", count: inspections.filter((r) => r.latitude !== null).length },
    { id: "history", label: "Reports & History", count: inspections.length },
  ];

  return (
    <MotionConfig reducedMotion="user">
      <div
        ref={rootRef}
        data-theme={theme}
        data-palette={palette}
        className={`cb relative isolate w-full min-w-0 overflow-x-clip lg:h-[100dvh] lg:overflow-hidden ${className}`}
      >
        <style>{STYLE}</style>
        <div className="cb-mesh pointer-events-none fixed inset-0 -z-10 overflow-hidden lg:absolute" aria-hidden="true"><i /><i /><i /></div>

        <div className="relative mx-auto flex w-full max-w-[100rem] flex-col lg:h-full">
          {/* Floating Left Dock (Desktop) / Bottom Dock (Mobile) */}
          <div className="fixed inset-x-0 bottom-[max(12px,env(safe-area-inset-bottom))] z-40 flex justify-center lg:absolute lg:inset-x-auto lg:bottom-0 lg:left-5 lg:top-0 lg:items-center">
            <motion.nav
              aria-label="ROADGUARD navigation dock"
              data-cb-bell=""
              className="relative flex gap-1 rounded-full bg-[var(--cb-dock)] p-1.5 text-[var(--cb-on-dock)] shadow-[0_20px_40px_-18px_rgba(10,20,30,.5)] lg:flex-col lg:p-2 [.cb[data-theme=dark]_&]:shadow-[inset_0_0_0_1px_var(--cb-line),0_20px_40px_-18px_rgba(0,0,0,.6)] [.cb[data-theme=dark]_&]:backdrop-blur-[18px]"
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ duration: 0.6, ease: EXPO }}
            >
              {DOCK_VIEWS.map((b) => (
                <button
                  key={b.id}
                  type="button"
                  onClick={() => go(b.id)}
                  aria-label={b.label}
                  aria-current={view === b.id ? "page" : undefined}
                  className="cb-dock-btn"
                >
                  <b.icon size={18} aria-hidden="true" />
                  <span className="cb-tipr">{b.label}</span>
                </button>
              ))}
              <span className="mx-1 my-2.5 w-px bg-white/15 lg:mx-2.5 lg:my-1 lg:h-px lg:w-auto" aria-hidden="true" />
              <button
                type="button"
                onClick={() => setBell((b) => !b)}
                aria-label="Critical Alerts"
                aria-expanded={bell}
                className="cb-dock-btn"
              >
                <Bell size={18} aria-hidden="true" />
                {poorAlerts.length > 0 && (
                  <span className="absolute right-[10px] top-[9px] h-2 w-2 rounded-full bg-[var(--cb-down)] shadow-[0_0_0_2px_var(--cb-dock)]" aria-hidden="true" />
                )}
                <span className="cb-tipr">Critical Alerts</span>
              </button>
              <button
                type="button"
                onClick={(e) => setThemeTo(theme === "dark" ? "light" : "dark", e.currentTarget)}
                aria-label={theme === "dark" ? "Light theme" : "Dark theme"}
                className="cb-dock-btn"
              >
                {theme === "dark" ? <Sun size={18} aria-hidden="true" /> : <Moon size={18} aria-hidden="true" />}
                <span className="cb-tipr">{theme === "dark" ? "Light theme" : "Dark theme"}</span>
              </button>

              <AnimatePresence>
                {bell && (
                  <div className="absolute bottom-[calc(100%+10px)] left-1/2 w-[min(360px,calc(100vw-24px))] -translate-x-1/2 lg:bottom-auto lg:left-[calc(100%+14px)] lg:top-1/2 lg:translate-x-0 lg:-translate-y-1/2">
                    <motion.div
                      role="dialog"
                      aria-label="Critical road alerts"
                      className="cb-float overflow-hidden rounded-[22px] text-[var(--cb-text)]"
                      initial={{ opacity: 0, scale: 0.95, y: 8 }}
                      animate={{ opacity: 1, scale: 1, y: 0 }}
                      exit={{ opacity: 0, scale: 0.97, y: 4, transition: { duration: 0.15 } }}
                      transition={{ duration: 0.3, ease: BACK }}
                    >
                      <div className="flex items-center justify-between border-b border-[var(--cb-line)] px-4 py-3.5">
                        <b className="text-sm font-bold">Critical Road Alerts</b>
                        <span className="cb-faint text-xs">{poorAlerts.length} flagged</span>
                      </div>
                      <ul className="m-0 list-none p-0">
                        {poorAlerts.length === 0 ? (
                          <li className="cb-muted px-4 py-4 text-[13px]">No Critical (Poor) inspections logged.</li>
                        ) : (
                          poorAlerts.map((alert) => (
                            <li key={alert.id} className="border-b border-[var(--cb-line)] last:border-b-0">
                              <button
                                type="button"
                                onClick={() => { setBell(false); openInspection(alert.id); }}
                                className="flex w-full items-start gap-3 px-4 py-3 text-left hover:bg-[var(--cb-well)]"
                              >
                                <span className="cb-well grid h-8 w-8 flex-none place-items-center rounded-full" style={{ color: "var(--cb-down)" }}>
                                  <TriangleAlert size={15} aria-hidden="true" />
                                </span>
                                <span className="min-w-0">
                                  <b className="block truncate text-[13px] font-semibold">{alert.inspection_code} · {alert.condition_score.toFixed(1)}/100</b>
                                  <small className="cb-faint block truncate text-xs">{alert.location_label || alert.source_filename}</small>
                                </span>
                              </button>
                            </li>
                          ))
                        )}
                      </ul>
                    </motion.div>
                  </div>
                )}
              </AnimatePresence>
            </motion.nav>
          </div>

          {/* Top Bar */}
          <motion.header
            className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-3.5 px-4 pb-3 pt-4 sm:px-6 lg:grid-cols-[auto_1fr_auto] lg:gap-5 lg:pb-5 lg:pl-[104px] lg:pr-7 lg:pt-[22px]"
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, ease: EXPO }}
          >
            <button type="button" onClick={() => go("dashboard")} className="inline-flex min-w-0 items-center gap-2.5 rounded-[14px] text-left">
              <span className="grid h-10 w-10 flex-none place-items-center rounded-[13px] bg-[var(--cb-pill)] text-[var(--cb-on-pill)]">
                <RoadguardLogo className="h-5 w-5" />
              </span>
              <span className="grid min-w-0 leading-[1.2]">
                <b className="truncate text-[17px] font-bold tracking-[-0.02em] max-md:text-[15px]">{storeName}</b>
                <small className="cb-muted whitespace-nowrap text-xs max-xl:hidden">Automated Road Surface Screening &amp; Infrastructure Monitoring</small>
              </span>
            </button>

            <div className="relative hidden min-w-0 justify-self-center lg:block">
              <PillTabs<View>
                variant="ink"
                label="Primary navigation"
                value={view === "settings" ? null : view}
                onSelect={go}
                items={navTabs}
              />
            </div>

            <div className="flex items-center gap-2.5 justify-self-end">
              <span className="cb-well hidden items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold sm:inline-flex">
                <Activity size={13} aria-hidden="true" />
                {dashboard?.kpis.engine_ready ? "YOLOv8n Ready" : "Checking API..."}
              </span>
              <button
                type="button"
                onClick={() => go("settings")}
                title={`${ownerName} · Model & Appearance`}
                className="cb-av h-10 w-10 text-xs font-bold shadow-[inset_0_0_0_1px_var(--cb-rim)]"
                style={{ ["--h" as string]: "208" } as CSSProperties}
              >
                RG
              </button>
            </div>
          </motion.header>

          {/* Main View Body */}
          <main ref={mainRef} className="cb-scroll min-w-0 flex-1 px-4 pb-[110px] sm:px-6 lg:overflow-y-auto lg:pb-10 lg:pl-[104px] lg:pr-7">
            <div className="mb-5 flex min-h-12 flex-wrap items-center gap-4 max-md:mb-4">
              <RiseTitle key={view} text={TITLES[view]} />
              <div className="ml-auto inline-flex h-[34px] items-center gap-[7px] rounded-full bg-[var(--cb-mint)] pl-3 pr-[13px] text-[13px] font-semibold text-[#14202a] [.cb[data-palette=mono][data-theme=dark]_&]:bg-[var(--cb-glass-2)] [.cb[data-palette=mono][data-theme=dark]_&]:text-[var(--cb-text)] [.cb[data-palette=mono]:not([data-theme=dark])_&]:shadow-[inset_0_0_0_1px_var(--cb-line)]">
                <span className="cb-ping relative h-[7px] w-[7px] rounded-full bg-current" aria-hidden="true" />
                <Odometer value={dashboard?.kpis.total_detections ?? 0} />
                <span className="font-medium max-md:hidden">defects tracked</span>
              </div>
            </div>

            <AnimatePresence mode="wait" initial={false}>
              <motion.div key={view} exit={{ opacity: 0, y: -8, transition: { duration: 0.18 } }}>
                {view === "dashboard" && (
                  <DashboardView
                    data={dashboard}
                    onGo={go}
                    onInspect={openInspection}
                    onExportCsv={handleExportCsv}
                    toast={toast}
                  />
                )}
                {view === "detection" && (
                  <LiveDetectionView data={dashboard} onCompleted={refreshData} toast={toast} />
                )}
                {view === "map" && (
                  <DamageMapView inspections={inspections} theme={theme} onInspect={openInspection} />
                )}
                {view === "history" && (
                  <ReportsHistoryView inspections={inspections} onInspect={openInspection} onExportCsv={handleExportCsv} />
                )}
                {view === "settings" && (
                  <SettingsMethodologyView
                    data={dashboard}
                    theme={theme}
                    palette={palette}
                    onTheme={setThemeTo}
                    onPalette={setPalette}
                  />
                )}
              </motion.div>
            </AnimatePresence>
          </main>
        </div>

        <InspectionSheet
          record={selectedInspection}
          onClose={() => setSelectedInspection(null)}
          onDelete={handleDeleteInspection}
        />

        <div className="pointer-events-none fixed inset-x-3 bottom-[92px] z-[90] grid justify-items-center gap-2 lg:bottom-[18px]" role="status" aria-live="polite">
          <AnimatePresence>
            {toasts.map((t) => (
              <motion.div
                key={t.id}
                layout
                className="pointer-events-auto flex max-w-[min(420px,calc(100vw-36px))] items-center gap-2.5 rounded-full bg-[var(--cb-pill)] py-2.5 pl-2.5 pr-4 text-[13.5px] font-semibold text-[var(--cb-on-pill)] shadow-[var(--cb-shadow-pop)]"
                initial={{ opacity: 0, y: 16, scale: 0.96 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: 8, scale: 0.98, transition: { duration: 0.2 } }}
                transition={{ duration: 0.4, ease: BACK }}
              >
                <span className="grid h-[26px] w-[26px] flex-none place-items-center rounded-full bg-[var(--cb-mint)] text-[#14202a]"><Check size={14} strokeWidth={2.4} aria-hidden="true" /></span>
                {t.text}
              </motion.div>
            ))}
          </AnimatePresence>
        </div>
      </div>
    </MotionConfig>
  );
}

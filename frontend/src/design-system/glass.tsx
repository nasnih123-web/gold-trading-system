/**
 * Liquid Glass integration layer.
 *
 * Uses the real API of @glass-hq/liquid-glass@0.0.2 (verified against its type definitions):
 * GlassScene, GlassContent, GlassSurface, GlassButton, GlassToolbar*, GlassTabs*, GlassMenu*.
 * The engine renders material maps with WebGPU (not WebGL2). When WebGPU is unavailable, disabled by the
 * user, or the engine reports an error, we render the CSS fallback material (`.glass-fallback`), which is
 * explicitly NOT labelled as Liquid Glass anywhere in the UI.
 */
import { Component, createContext, useContext, useEffect, useState, type CSSProperties, type ReactNode } from "react";
import { GlassContent, GlassScene, GlassSurface, type GlassRadius } from "@glass-hq/liquid-glass";
import "@glass-hq/liquid-glass/styles.css";
import { usePrefs } from "@/app/prefs";

export type GlassEngineState = "checking" | "active" | "fallback-disabled" | "fallback-no-webgpu" | "fallback-error";

export interface GlassDiag { surfaces: number; maps: number; mapTime: number; error?: string; at: number }

interface GlassCtx { engine: GlassEngineState; diag: GlassDiag | null; reportError: (e: unknown) => void }
const Ctx = createContext<GlassCtx>({ engine: "checking", diag: null, reportError: () => {} });
export const useGlass = () => useContext(Ctx);

interface GpuNavigator { gpu?: { requestAdapter: () => Promise<unknown | null> } }

export async function detectWebGPU(): Promise<boolean> {
  const gpu = (navigator as unknown as GpuNavigator).gpu;
  if (!gpu) return false;
  try {
    return (await gpu.requestAdapter()) != null;
  } catch {
    return false;
  }
}

class GlassBoundary extends Component<{ onError: (e: unknown) => void; fallback: ReactNode; children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  componentDidCatch(e: unknown) { this.props.onError(e); }
  render() { return this.state.failed ? this.props.fallback : this.props.children; }
}

/** Root of the app: a full-viewport GlassScene whose GlassContent is the ambient backdrop. */
export function GlassRoot({ children, backdrop }: { children: ReactNode; backdrop: ReactNode }) {
  const { prefs } = usePrefs();
  const [engine, setEngine] = useState<GlassEngineState>("checking");
  const [diag, setDiag] = useState<GlassDiag | null>(null);

  useEffect(() => {
    let alive = true;
    if (prefs.glass === "off") { setEngine("fallback-disabled"); return; }
    detectWebGPU().then((ok) => alive && setEngine(ok ? "active" : "fallback-no-webgpu"));
    return () => { alive = false; };
  }, [prefs.glass]);

  const reportError = (e: unknown) => {
    setDiag((d) => ({ ...(d ?? { surfaces: 0, maps: 0, mapTime: 0 }), error: String(e), at: Date.now() }));
    setEngine("fallback-error");
  };

  const plain = (
    <div className="relative h-full w-full overflow-hidden">
      <div className="absolute inset-0" aria-hidden>{backdrop}</div>
      <div className="relative h-full w-full">{children}</div>
    </div>
  );

  const ctx: GlassCtx = { engine, diag, reportError };
  if (engine !== "active") return <Ctx.Provider value={ctx}>{plain}</Ctx.Provider>;

  return (
    <Ctx.Provider value={ctx}>
      <GlassBoundary onError={reportError} fallback={plain}>
        <GlassScene
          material="regular"
          appearance={prefs.theme}
          motion={prefs.motion === "reduced" ? "reduced" : "full"}
          maxSurfaces={32}
          style={{ position: "relative", height: "100%", width: "100%", overflow: "hidden" }}
          onDiagnostic={(d) => {
            setDiag({ surfaces: d.surfaces, maps: d.maps, mapTime: d.mapTime, error: d.error?.message, at: Date.now() });
            if (d.error) setEngine("fallback-error");
          }}
        >
          <GlassContent aria-hidden style={{ position: "absolute", inset: 0, background: "var(--bg)" }}>{backdrop}</GlassContent>
          {children}
        </GlassScene>
      </GlassBoundary>
    </Ctx.Provider>
  );
}

/** A floating glass panel. Real GlassSurface when the engine is active, CSS fallback otherwise. */
export function Glass({ children, className = "", style, radius = 18, tint, as = "div", ...rest }:
  { children?: ReactNode; className?: string; style?: CSSProperties; radius?: GlassRadius; tint?: string; as?: "div" | "nav" | "header" | "footer" | "aside" } & Partial<Record<`aria-${string}` | "role" | "id", string>>) {
  const { engine } = useGlass();
  const { prefs } = usePrefs();
  if (engine === "active") {
    return (
      <GlassSurface radius={radius} tint={tint} appearance={prefs.theme} className={className} style={style} {...rest}>
        {children}
      </GlassSurface>
    );
  }
  const Tag = as;
  const r = typeof radius === "number" ? radius : 999;
  return <Tag className={`glass-fallback ${className}`} style={{ borderRadius: r, ...style }} {...rest}>{children}</Tag>;
}

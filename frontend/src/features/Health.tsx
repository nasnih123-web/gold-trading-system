import { useEffect, useState } from "react";
import { useI18n } from "@/i18n";
import { Badge, Card, DataTable, PageHeader, StateView } from "@/design-system/ui";
import { useGlass } from "@/design-system/glass";
import { useBackend } from "@/hooks/useBackend";
import { useApi } from "@/hooks/useApi";
import { apiGet } from "@/services/api";

interface AuditRow { at: string; category: string; action: string; entity_type: string | null; entity_id: string | null }

interface Perf { memory?: { usedJSHeapSize: number; jsHeapSizeLimit: number } }

export default function Health() {
  const { L, t, fmtDate } = useI18n();
  const be = useBackend();
  const { engine, diag } = useGlass();
  const [fps, setFps] = useState<number | null>(null);
  const [lat, setLat] = useState<number | null>(null);
  const mem = (performance as unknown as Perf).memory;
  useEffect(() => {
    let frames = 0, raf = 0; const start = performance.now();
    const loop = () => { frames++; if (performance.now() - start < 1000) raf = requestAnimationFrame(loop); else setFps(frames); };
    raf = requestAnimationFrame(loop); return () => cancelAnimationFrame(raf);
  }, []);
  useEffect(() => { if (be.checkedAt) { const s = performance.now(); apiGet("/health/live").then(() => setLat(performance.now() - s)).catch(() => setLat(null)); } }, [be.checkedAt]);
  const audit = useApi<AuditRow[]>(be.status === "up" ? "/audit?limit=200" : null, 30000);
  const comps = [
    { name: "Backend", status: be.status, detail: be.error ?? be.health?.version },
    ...(be.health?.components.filter((c) => c.name !== "backend").map((c) => ({ name: c.name, status: c.status, detail: c.detail ?? "" })) ?? []),
    { name: "Liquid Glass / WebGPU", status: engine, detail: diag ? `surfaces ${diag.surfaces}, maps ${diag.maps}, mapTime ${diag.mapTime.toFixed(1)}ms${diag.error ? ", error: " + diag.error : ""}` : "no diagnostic yet" },
  ];
  const tone = (s: string) => (s === "up" || s === "active" ? "pos" : s === "down" || s.includes("error") ? "neg" : "warn") as "pos" | "neg" | "warn";
  return (
    <div>
      <PageHeader title={t("health")} demo={false} subtitle={L("Live values from this machine and the local backend.", "مقادیر زنده از همین سیستم و Backend محلی.")} />
      <div className="grid gap-3 md:grid-cols-4">
        {[["API latency", lat != null ? `${lat.toFixed(0)} ms` : "—"], ["UI frame rate", fps != null ? `${fps} fps` : "…"], ["JS heap", mem ? `${(mem.usedJSHeapSize / 1048576).toFixed(1)} MB` : L("n/a in this engine", "در این موتور موجود نیست")], ["CPU cores", String(navigator.hardwareConcurrency ?? "—")]].map(([k, v]) => (
          <div key={k} className="panel p-4"><div className="text-[12px] text-fg-3">{k}</div><div className="num mt-1 text-[20px] font-semibold" style={{ textAlign: "start" }}>{v}</div></div>
        ))}
      </div>
      <div className="mt-3 grid gap-3 xl:grid-cols-2">
        <Card title={L("Components", "اجزا")} bodyClass="p-0">
          {be.status === "checking" ? <StateView kind="loading" /> : (
            <DataTable caption="Components" rowKey={(r) => r.name} rows={comps} columns={[
              { key: "n", header: L("Component", "جزء"), render: (r) => <b>{r.name}</b> }, { key: "s", header: L("Status", "وضعیت"), render: (r) => <Badge tone={tone(String(r.status))}>{String(r.status)}</Badge> },
              { key: "d", header: L("Detail", "جزئیات"), render: (r) => <span className="text-fg-3 whitespace-normal">{r.detail}</span> }]} />
          )}
          {be.status === "down" && <StateView kind="disconnected" title={L("Backend unreachable", "Backend در دسترس نیست")} body={L("Start it with scripts/dev.ps1 (web) or the desktop app supervises it automatically.", "با scripts/dev.ps1 اجرا کنید؛ در نسخه دسکتاپ به‌صورت خودکار مدیریت می‌شود.")} />}
        </Card>
        <Card title={L("Trading lock", "قفل معاملات")}>
          <ul className="space-y-2">{(be.health?.trading.reasons ?? ["Backend unreachable → fail closed"]).map((r) => <li key={r} className="rounded-lg bg-[var(--warn-soft)] px-3 py-2 text-[12.5px] text-warn" dir="ltr">{r}</li>)}</ul>
        </Card>
      </div>
      <Card className="mt-3" title={L("Audit log", "گزارش ممیزی")} bodyClass="p-0">
        {audit.error && <div className="p-3 text-[12.5px] text-neg">{audit.error}</div>}
        <DataTable caption="Audit" rowKey={(r) => r.at + r.action + (r.entity_id ?? "")} rows={audit.data ?? []} empty={be.status === "up" ? L("No audit records yet.", "هنوز رکورد ممیزی ثبت نشده است.") : L("Backend offline — audit log unavailable.", "Backend خاموش است — گزارش ممیزی در دسترس نیست.")} columns={[
          { key: "t", header: L("Time", "زمان"), render: (r) => <span className="num">{fmtDate(r.at)}</span> }, { key: "c", header: L("Category", "دسته"), render: (r) => <Badge>{r.category}</Badge> },
          { key: "a", header: L("Action", "عملیات"), render: (r) => <span className="num">{r.action}</span> }, { key: "ac", header: L("Entity", "موجودیت"), render: (r) => <span className="text-fg-3">{r.entity_type ?? "—"}</span> }]} />
      </Card>
    </div>
  );
}

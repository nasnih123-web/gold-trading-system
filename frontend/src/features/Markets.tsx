import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { BellPlus, GitCompare, Star } from "lucide-react";
import { useI18n } from "@/i18n";
import { Badge, Button, Card, DataTable, Delta, Field, Modal, PageHeader, Tabs, inputCls } from "@/design-system/ui";
import { toast } from "@/design-system/toast";
import { instruments, quote } from "@/mocks/data";
import { useTick } from "@/hooks/useBackend";

export default function Markets() {
  const { L, t, fmtNum, lang } = useI18n();
  const nav = useNavigate();
  const tick = useTick(3000);
  const [tab, setTab] = useState("global");
  const [q, setQ] = useState("");
  const [watch, setWatch] = useState<string[]>(() => JSON.parse(localStorage.getItem("gts.watch") ?? '["XAUUSD","IR-EMAMI"]'));
  const [cmp, setCmp] = useState<string[]>([]);
  const [alertFor, setAlertFor] = useState<string | null>(null);
  const [provider, setProvider] = useState("demo-synthetic");
  const toggleWatch = (s: string) => { const n = watch.includes(s) ? watch.filter((x) => x !== s) : [...watch, s]; setWatch(n); localStorage.setItem("gts.watch", JSON.stringify(n)); };
  const rows = useMemo(() => instruments
    .filter((i) => (tab === "watch" ? watch.includes(i.symbol) : i.group === tab))
    .filter((i) => `${i.symbol} ${i.en} ${i.fa}`.toLowerCase().includes(q.toLowerCase()))
    .map((i) => ({ i, q: quote(i, tick) })), [tab, q, watch, tick]);
  return (
    <div>
      <PageHeader title={t("markets")} subtitle={L("Quotes are synthetic DEMO values. Iranian market sources are evaluated in docs/integrations.", "قیمت‌ها نمایشی و ساختگی هستند. منابع بازار ایران در مستندات ارزیابی شده‌اند.")}
        actions={<>
          <select aria-label={L("Data source", "منبع داده")} value={provider} onChange={(e) => { setProvider(e.target.value); if (e.target.value !== "demo-synthetic") toast({ kind: "info", title: t("phaseNext"), body: L("Only the DEMO source exists in Phase 0.", "در فاز صفر فقط منبع نمایشی وجود دارد.") }); }} className={`${inputCls} w-[190px]`}>
            <option value="demo-synthetic">demo-synthetic</option><option value="mt5">MetaTrader 5 (Phase 1)</option><option value="ir">Iranian provider (Phase 1)</option>
          </select>
          <Button icon={<GitCompare size={15} />} disabled={cmp.length < 2} disabledReason={cmp.length < 2 ? L("Select at least two instruments", "حداقل دو دارایی انتخاب کنید") : undefined} onClick={() => nav(`/chart?symbol=${cmp[0]}&compare=${cmp.slice(1).join(",")}`)}>{L("Compare", "مقایسه")} ({cmp.length})</Button>
        </>} />
      <Card bodyClass="p-0">
        <div className="flex flex-wrap items-center justify-between gap-3 px-4 pt-2">
          <Tabs label={L("Market groups", "گروه بازار")} value={tab} onChange={setTab} tabs={[
            { value: "global", label: L("Global Gold", "طلای جهانی") }, { value: "iran", label: L("Iranian Gold", "طلای ایران") },
            { value: "coins", label: L("Coins", "سکه") }, { value: "watch", label: L("Watchlist", "دیده‌بان"), badge: <Badge>{watch.length}</Badge> }]} />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={L("Filter…", "فیلتر…")} aria-label={L("Filter instruments", "فیلتر دارایی‌ها")} className={`${inputCls} mb-2 w-[220px]`} />
        </div>
        <DataTable caption="Instruments" rowKey={(r) => r.i.symbol} rows={rows} pageSize={10} columns={[
          { key: "cmp", header: "", width: "36px", render: (r) => <input type="checkbox" aria-label={`Compare ${r.i.symbol}`} checked={cmp.includes(r.i.symbol)} onChange={() => setCmp((c) => c.includes(r.i.symbol) ? c.filter((x) => x !== r.i.symbol) : [...c, r.i.symbol])} className="accent-[var(--gold)]" /> },
          { key: "n", header: L("Instrument", "دارایی"), sort: (r) => r.i.en, render: (r) => <button className="text-start" onClick={() => nav(`/chart?symbol=${r.i.symbol}`)}><div className="font-semibold">{lang === "fa" ? r.i.fa : r.i.en}</div></button> },
          { key: "s", header: L("Symbol", "نماد"), sort: (r) => r.i.symbol, render: (r) => <span className="num text-fg-2">{r.i.symbol}</span> },
          { key: "l", header: L("Last", "آخرین"), num: true, sort: (r) => r.q.last, render: (r) => fmtNum(r.q.last, r.i.digits) },
          { key: "b", header: "Bid", num: true, render: (r) => fmtNum(r.q.bid, r.i.digits) },
          { key: "a", header: "Ask", num: true, render: (r) => fmtNum(r.q.ask, r.i.digits) },
          { key: "sp", header: L("Spread", "اسپرد"), num: true, render: (r) => fmtNum(r.q.spread, r.i.digits) },
          { key: "c", header: L("Change", "تغییر"), num: true, sort: (r) => r.q.chg, render: (r) => <Delta v={+r.q.chg.toFixed(r.i.digits)} /> },
          { key: "cp", header: L("Change %", "تغییر ٪"), num: true, sort: (r) => r.q.chgPct, render: (r) => <Delta v={r.q.chgPct} pct /> },
          { key: "p", header: L("Provider", "منبع"), render: (r) => <span className="text-fg-3">{r.i.provider}</span> },
          { key: "ts", header: L("Timestamp (UTC)", "زمان (UTC)"), render: (r) => <span className="num text-fg-3">{r.q.ts.toISOString().slice(11, 19)}</span> },
          { key: "dq", header: L("Quality", "کیفیت"), render: () => <Badge tone="warn">DEMO</Badge> },
          { key: "act", header: "", render: (r) => <div className="flex gap-1">
            <Button size="sm" variant="ghost" aria-label={`Watchlist ${r.i.symbol}`} onClick={() => toggleWatch(r.i.symbol)}><Star size={15} className={watch.includes(r.i.symbol) ? "fill-[var(--gold)] text-gold" : ""} /></Button>
            <Button size="sm" variant="ghost" aria-label={`Price alert ${r.i.symbol}`} onClick={() => setAlertFor(r.i.symbol)}><BellPlus size={15} /></Button></div> },
        ]} />
      </Card>
      <Modal open={!!alertFor} onClose={() => setAlertFor(null)} title={`${L("Price alert", "هشدار قیمت")} — ${alertFor}`}
        footer={<><Button variant="ghost" onClick={() => setAlertFor(null)}>{t("cancel")}</Button><Button variant="primary" onClick={() => { toast({ kind: "success", title: L("Alert saved locally (demo)", "هشدار به‌صورت محلی ذخیره شد (نمایشی)"), body: L("Delivery via notifications/Telegram arrives in a later phase.", "ارسال از طریق اعلان/تلگرام در فاز بعد.") }); setAlertFor(null); }}>{t("confirm")}</Button></>}>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={L("Condition", "شرط")}>{(id) => <select id={id} className={inputCls}><option>{L("Price crosses above", "عبور قیمت به بالا")}</option><option>{L("Price crosses below", "عبور قیمت به پایین")}</option></select>}</Field>
          <Field label={L("Price", "قیمت")}>{(id) => <input id={id} className={`${inputCls} num`} inputMode="decimal" placeholder="0.00" />}</Field>
        </div>
      </Modal>
    </div>
  );
}

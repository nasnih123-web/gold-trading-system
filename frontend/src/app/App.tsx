import { lazy, Suspense } from "react";
import { HashRouter, Route, Routes } from "react-router-dom";
import { PrefsProvider, usePrefs, type Prefs } from "./prefs";
import { I18nProvider } from "@/i18n";
import { GlassRoot } from "@/design-system/glass";
import { Toaster } from "@/design-system/toast";
import { StateView } from "@/design-system/ui";
import { Shell } from "@/layouts/Shell";
import { SignInGate } from "@/features/SignIn";
import { BackendProvider } from "@/hooks/useBackend";
import Onboarding from "@/features/Onboarding";

const P = {
  Dashboard: lazy(() => import("@/features/Dashboard")), Markets: lazy(() => import("@/features/Markets")), Chart: lazy(() => import("@/features/ChartPage")),
  Desk: lazy(() => import("@/features/TradingDesk")), Trades: lazy(() => import("@/features/Trades")), Strategies: lazy(() => import("@/features/Strategies")),
  Builder: lazy(() => import("@/features/Builder")), Backtest: lazy(() => import("@/features/Backtest")), Data: lazy(() => import("@/features/Datasets")), Forward: lazy(() => import("@/features/ForwardTest")), AI: lazy(() => import("@/features/AICenter")),
  Accounts: lazy(() => import("@/features/Accounts")), Funds: lazy(() => import("@/features/Funds")), News: lazy(() => import("@/features/News")),
  Analytics: lazy(() => import("@/features/Analytics")), Risk: lazy(() => import("@/features/Risk")), Notifications: lazy(() => import("@/features/Notifications")),
  Health: lazy(() => import("@/features/Health")), Settings: lazy(() => import("@/features/Settings")),
};

/** Ambient backdrop refracted by the glass surfaces. Static gradients: no continuous animation (battery/GPU). */
function Backdrop() {
  return (
    <div className="absolute inset-0 overflow-hidden">
      <div className="absolute -top-[20%] start-[10%] h-[60vh] w-[60vh] rounded-full opacity-[.22] blur-[90px]" style={{ background: "var(--gold)" }} />
      <div className="absolute bottom-[-25%] end-[5%] h-[65vh] w-[65vh] rounded-full opacity-[.16] blur-[100px]" style={{ background: "var(--teal)" }} />
      <div className="absolute inset-0 opacity-[.35]" style={{ backgroundImage: "linear-gradient(var(--border) 1px, transparent 1px), linear-gradient(90deg, var(--border) 1px, transparent 1px)", backgroundSize: "64px 64px", maskImage: "radial-gradient(ellipse at center, black, transparent 75%)" }} />
    </div>
  );
}

function Inner() {
  const { prefs } = usePrefs();
  return (
    <GlassRoot backdrop={<Backdrop />}>
      <HashRouter>
        <SignInGate>
        <Shell>
          <Suspense fallback={<StateView kind="loading" />}>
            <Routes>
              <Route path="/" element={<P.Dashboard />} /><Route path="/markets" element={<P.Markets />} /><Route path="/chart" element={<P.Chart />} />
              <Route path="/desk" element={<P.Desk />} /><Route path="/trades" element={<P.Trades />} /><Route path="/strategies" element={<P.Strategies />} />
              <Route path="/builder" element={<P.Builder />} /><Route path="/backtest" element={<P.Backtest />} /><Route path="/data" element={<P.Data />} /><Route path="/forward" element={<P.Forward />} /><Route path="/ai" element={<P.AI />} />
              <Route path="/accounts" element={<P.Accounts />} /><Route path="/funds" element={<P.Funds />} /><Route path="/news" element={<P.News />} />
              <Route path="/analytics" element={<P.Analytics />} /><Route path="/risk" element={<P.Risk />} /><Route path="/notifications" element={<P.Notifications />} />
              <Route path="/health" element={<P.Health />} /><Route path="/settings" element={<P.Settings />} />
              <Route path="*" element={<StateView kind="empty" title="404" />} />
            </Routes>
          </Suspense>
        </Shell>
        </SignInGate>
      </HashRouter>
      {!prefs.onboarded && <Onboarding />}
      <Toaster />
    </GlassRoot>
  );
}

export function App({ initial }: { initial?: Partial<Prefs> }) {
  return (
    <PrefsProvider initial={initial}>
      <I18nProvider>
        <BackendProvider><Inner /></BackendProvider>
      </I18nProvider>
    </PrefsProvider>
  );
}

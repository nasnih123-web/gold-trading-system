import { Activity, BarChart3, Bell, Bot, BriefcaseBusiness, CandlestickChart, Database, FlaskConical, Gauge, Landmark, LayoutDashboard, LineChart, Newspaper, Settings, ShieldAlert, Shapes, Workflow, Wallet, ListChecks, Radar } from "lucide-react";
import type { ReactNode } from "react";
import type { DictKey } from "@/i18n";

export interface NavItem { key: DictKey; path: string; icon: ReactNode; group: DictKey }
const s = 18;
export const NAV: NavItem[] = [
  { key: "dashboard", path: "/", icon: <LayoutDashboard size={s} />, group: "groupOverview" },
  { key: "markets", path: "/markets", icon: <LineChart size={s} />, group: "groupOverview" },
  { key: "chart", path: "/chart", icon: <CandlestickChart size={s} />, group: "groupTrading" },
  { key: "tradingDesk", path: "/desk", icon: <Gauge size={s} />, group: "groupTrading" },
  { key: "trades", path: "/trades", icon: <ListChecks size={s} />, group: "groupTrading" },
  { key: "risk", path: "/risk", icon: <ShieldAlert size={s} />, group: "groupTrading" },
  { key: "strategies", path: "/strategies", icon: <Shapes size={s} />, group: "groupResearch" },
  { key: "builder", path: "/builder", icon: <Workflow size={s} />, group: "groupResearch" },
  { key: "backtest", path: "/backtest", icon: <FlaskConical size={s} />, group: "groupResearch" },
  { key: "forward", path: "/forward", icon: <Radar size={s} />, group: "groupResearch" },
  { key: "data", path: "/data", icon: <Database size={s} />, group: "groupResearch" },
  { key: "ai", path: "/ai", icon: <Bot size={s} />, group: "groupResearch" },
  { key: "news", path: "/news", icon: <Newspaper size={s} />, group: "groupResearch" },
  { key: "accounts", path: "/accounts", icon: <BriefcaseBusiness size={s} />, group: "groupFinance" },
  { key: "funds", path: "/funds", icon: <Wallet size={s} />, group: "groupFinance" },
  { key: "analytics", path: "/analytics", icon: <BarChart3 size={s} />, group: "groupFinance" },
  { key: "notifications", path: "/notifications", icon: <Bell size={s} />, group: "groupSystem" },
  { key: "health", path: "/health", icon: <Activity size={s} />, group: "groupSystem" },
  { key: "settings", path: "/settings", icon: <Settings size={s} />, group: "groupSystem" },
];
export const GROUPS: DictKey[] = ["groupOverview", "groupTrading", "groupResearch", "groupFinance", "groupSystem"];
export const BrandIcon = Landmark;

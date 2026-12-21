# Liquid Glass Integration — evaluation

## Package facts (verified from npm registry and the installed package, 2026-12-21)
| Item | Finding |
|---|---|
| Package | `@glass-hq/liquid-glass` |
| Repository | `github.com/Glass-HQ/liquid-glass` (`packages/liquid-glass`) — matches the npm `repository` field |
| Homepage in package.json | `https://liquid-glass.glassapp.dev` (the reference site given by the owner was moerat.dev/liquid-glass; the package itself does not reference that domain — relationship not verified) |
| Versions | `latest` = **0.0.2** (pinned exactly), `next` = 0.0.3-beta.27 |
| Stability | **Pre-1.0 / experimental.** API may change. |
| License | **MIT** |
| Peer deps | react ≥ 19, react-dom ≥ 19 (we use 19.3) |
| Deps | vgpu ^0.5, @lisse/core ^0.7, @base-ui/react ^1.8 |
| Renderer | **WebGPU (WGSL) material maps + SVG filters.** It does **not** use WebGL2. The README requires "HTTPS or localhost and an available WebGPU adapter". |
| Components used | GlassScene, GlassContent, GlassSurface, GlassToolbar, GlassToolbarButton/Group/Spacer, GlassMenu/Trigger/Content/Item/Separator (all from the installed `.d.ts`) |
| Not in API | **GlassDialog / GlassSegmented do not exist** in 0.0.2. Dialogs are a Modal whose panel is a GlassSurface; segmented controls are our own component. |
| Limits | `maxSurfaces` default 16 (max 64; we set 32). Native video, iframes, transformed ancestors and arbitrary page backdrop sampling are out of scope per README. |

## How it is wired
`design-system/glass.tsx`: `GlassRoot` probes `navigator.gpu.requestAdapter()`. If an adapter exists and the user has not disabled glass → `GlassScene` (material regular, appearance = theme, motion follows prefs) with one `GlassContent` (the ambient backdrop). Floating chrome uses `<Glass>` → `GlassSurface`. An error boundary + `onDiagnostic` error → automatic switch to fallback. Diagnostics (surfaces, maps, mapTime, error) are shown on System Health.

Fallback (`.glass-fallback`): CSS `backdrop-filter: blur(22px) saturate(150%)` + translucent surface. The UI labels this state "fallback-…" and never calls it Liquid Glass.

## Chart canvas as live source
Not used. The library refracts its `GlassContent` DOM through SVG filters; a continuously redrawn ECharts canvas under glass would force re-filtering every frame and hurt legibility. Decision: the chart stays on an opaque panel; only the drawing toolbar floating over it is glass.

## Test results
| Test | Environment | Result |
|---|---|---|
| Install + typecheck + production build | Linux sandbox | PASS |
| Runtime in headless Chromium 161 | no GPU | `navigator.gpu` present, **adapter = null** → fallback engaged, no console errors (screenshots show fallback) |
| Real WebGPU rendering, GPU memory, long session | Windows + WebView2 + GPU | **NOT TESTED** — no Windows/GPU available here |

### Owner test procedure on Windows
1. `./scripts/dev.ps1 -Desktop` → Settings › Appearance shows engine state; System Health shows surfaces/maps/mapTime.
2. If state is `fallback-no-webgpu`, check `edge://gpu`-equivalent: WebView2 uses Edge's WebGPU support (Chromium ≥ 113 on Windows with a D3D12 GPU).
3. Leave the app open 2 h on Dashboard and Chart; record Task Manager memory of `msedgewebview2.exe` at 0/30/120 min and the System Health FPS.

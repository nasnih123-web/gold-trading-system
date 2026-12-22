mod backend;

use backend::{Backend, BackendConfig};
use std::sync::Arc;
use std::time::Duration;
use tauri::menu::{Menu, MenuItem};
use tauri::tray::TrayIconBuilder;
use tauri::{Manager, RunEvent, State};

/// The only IPC surface exposed to the WebView. There is deliberately no command that touches orders.
#[tauri::command]
fn backend_config(state: State<'_, Arc<Backend>>) -> BackendConfig {
    state.config.clone()
}

#[tauri::command]
fn app_info() -> serde_json::Value {
    serde_json::json!({ "version": env!("CARGO_PKG_VERSION"), "trading": "live trading off by default; paper only" })
}

/// Builds the main window from tauri.conf.json. When GTS_WEBVIEW_DEBUG_PORT is set (CI smoke test, local debugging)
/// the WebView2 DevTools protocol is opened on 127.0.0.1:<port> so an automated test can drive the real app.
/// It is off unless that environment variable is set by whoever starts the process.
fn create_main_window(app: &tauri::App) -> tauri::Result<()> {
    let cfg = app.config().app.windows.first().cloned().expect("main window config");
    #[allow(unused_mut)]
    let mut builder = tauri::WebviewWindowBuilder::from_config(app, &cfg)?;
    #[cfg(windows)]
    {
        if let Some(port) = std::env::var("GTS_WEBVIEW_DEBUG_PORT").ok().filter(|p| p.chars().all(|c| c.is_ascii_digit()) && !p.is_empty()) {
            builder = builder.additional_browser_args(&format!(
                "--disable-features=msWebOOUI,msPdfOOUI,msSmartScreenProtection --remote-debugging-port={port}"
            ));
        }
    }
    builder.build()?;
    Ok(())
}

pub fn run() {
    let backend = Arc::new(Backend::new());
    let backend_for_setup = backend.clone();

    let app = tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| {
            if let Some(w) = app.get_webview_window("main") {
                let _ = w.unminimize();
                let _ = w.set_focus();
            }
        }))
        .plugin(tauri_plugin_notification::init())
        .manage(backend.clone())
        .invoke_handler(tauri::generate_handler![backend_config, app_info])
        .setup(move |app| {
            create_main_window(app)?;
            // Tray: show / quit. Quit performs a clean shutdown (backend child is killed).
            let show = MenuItem::with_id(app, "show", "Show", true, None::<&str>)?;
            let quit = MenuItem::with_id(app, "quit", "Quit", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&show, &quit])?;
            TrayIconBuilder::new()
                .icon(app.default_window_icon().unwrap().clone())
                .tooltip("Gold Trading System")
                .menu(&menu)
                .on_menu_event(|app, e| match e.id.as_ref() {
                    "show" => { if let Some(w) = app.get_webview_window("main") { let _ = w.show(); let _ = w.set_focus(); } }
                    "quit" => app.exit(0),
                    _ => {}
                })
                .build(app)?;

            // Start & supervise the backend off the UI thread. The UI shows "Backend: down" until ready
            // (fail closed) and keeps working with DEMO data in the meantime.
            let be = backend_for_setup.clone();
            let res = app.path().resource_dir().ok();
            if let Ok(d) = app.path().app_data_dir() {
                let _ = std::fs::create_dir_all(&d);
                be.set_data_dir(d);
            }
            std::thread::spawn(move || {
                let mut attempts = 0u32;
                loop {
                    if be.exited() {
                        if attempts >= 5 { log::error!("backend failed 5 times; giving up"); break; }
                        attempts += 1;
                        if let Err(e) = be.spawn(res.clone()) { log::error!("{e}"); }
                        if be.wait_ready(Duration::from_secs(20)) { attempts = 0; }
                    }
                    std::thread::sleep(Duration::from_secs(2u64.pow(attempts.min(4))));
                }
            });
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building tauri application");

    app.run(move |_app, event| {
        if let RunEvent::Exit = event {
            backend.stop();
        }
    });
}

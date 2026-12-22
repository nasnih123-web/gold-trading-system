//! Supervises the local Python backend.
//!
//! * Generates a fresh 256-bit token per launch and passes it to the backend via env.
//! * Binds the backend to 127.0.0.1 only (loopback) on a free port chosen per launch (8765 preferred).
//! * Prefers the bundled PyInstaller sidecar (`<resources>/gts-backend/gts-backend.exe`); falls back to the
//!   repository's Python backend in development.
//! * Passes the per-user app-data directory (SQLite database + logs live there).
//! * Polls /api/v1/health/live until ready; restarts on crash with backoff (max 5 attempts).
//! * Kills the child process when the app exits so no orphan server keeps listening.

use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

pub const HOST: &str = "127.0.0.1";
pub const PREFERRED_PORT: u16 = 8765;

fn port_in_use(port: u16) -> bool {
    // On Windows a second bind() to a listening port can succeed (no SO_EXCLUSIVEADDRUSE), so also probe with connect().
    let addr = std::net::SocketAddr::from(([127, 0, 0, 1], port));
    std::net::TcpStream::connect_timeout(&addr, Duration::from_millis(200)).is_ok()
        || std::net::TcpListener::bind(addr).is_err()
}

/// Returns PREFERRED_PORT when it is free on loopback, otherwise any free loopback port.
pub fn pick_port() -> u16 {
    if !port_in_use(PREFERRED_PORT) {
        return PREFERRED_PORT;
    }
    std::net::TcpListener::bind((HOST, 0))
        .and_then(|l| l.local_addr())
        .map(|a| a.port())
        .unwrap_or(PREFERRED_PORT)
}

#[derive(Clone, serde::Serialize)]
pub struct BackendConfig {
    pub base_url: String,
    pub token: String,
}

pub struct Backend {
    pub config: BackendConfig,
    pub port: u16,
    data_dir: Mutex<Option<PathBuf>>,
    child: Arc<Mutex<Option<Child>>>,
}

pub fn new_token() -> String {
    let bytes: [u8; 32] = rand::random();
    hex::encode(bytes)
}

/// The packaged sidecar executable, when present.
fn sidecar_exe(resource_dir: &Option<PathBuf>) -> Option<PathBuf> {
    let name = if cfg!(windows) { "gts-backend.exe" } else { "gts-backend" };
    let mut candidates: Vec<PathBuf> = Vec::new();
    if let Some(r) = resource_dir {
        candidates.push(r.join("gts-backend").join(name));
    }
    // Portable layout: gts-backend/ next to the app executable.
    if let Ok(exe) = std::env::current_exe() {
        if let Some(d) = exe.parent() {
            candidates.push(d.join("gts-backend").join(name));
        }
    }
    candidates.into_iter().find(|p| p.exists())
}

/// Locate the backend directory: env override, then repo layout (dev), then bundled resources.
fn backend_dir(resource_dir: Option<PathBuf>) -> Option<PathBuf> {
    if let Ok(p) = std::env::var("GTS_BACKEND_DIR") {
        return Some(PathBuf::from(p));
    }
    let dev = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../backend");
    if dev.join("app").exists() {
        return Some(dev);
    }
    resource_dir.map(|r| r.join("backend")).filter(|p| p.join("app").exists())
}

fn python_exe(dir: &PathBuf) -> PathBuf {
    let venv = if cfg!(windows) { dir.join(".venv/Scripts/python.exe") } else { dir.join(".venv/bin/python") };
    if venv.exists() { venv } else { PathBuf::from(if cfg!(windows) { "python" } else { "python3" }) }
}

impl Default for Backend {
    fn default() -> Self {
        Self::new()
    }
}

impl Backend {
    pub fn new() -> Self {
        let port = pick_port();
        Self {
            config: BackendConfig { base_url: format!("http://{HOST}:{port}"), token: new_token() },
            port,
            data_dir: Mutex::new(None),
            child: Arc::new(Mutex::new(None)),
        }
    }

    pub fn set_data_dir(&self, dir: PathBuf) {
        *self.data_dir.lock().unwrap() = Some(dir);
    }

    pub fn spawn(&self, resource_dir: Option<PathBuf>) -> Result<(), String> {
        let port = self.port.to_string();
        let mut cmd = if let Some(exe) = sidecar_exe(&resource_dir) {
            let mut c = Command::new(&exe);
            if let Some(d) = exe.parent() {
                c.current_dir(d);
            }
            c
        } else {
            let dir = backend_dir(resource_dir).ok_or("backend not found (no sidecar, no backend directory)")?;
            let mut c = Command::new(python_exe(&dir));
            c.current_dir(&dir).arg("gts_server.py");
            c
        };
        if let Some(d) = self.data_dir.lock().unwrap().as_ref() {
            cmd.env("GTS_DATA_DIR", d);
        }
        cmd.env("GTS_LOCAL_API_TOKEN", &self.config.token)
            .env("GTS_API_HOST", HOST)
            .env("GTS_API_PORT", &port)
            .env("GTS_DEPLOYMENT_MODE", "local")
            .env("GTS_PARENT_PID", std::process::id().to_string())
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null());
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            const CREATE_NO_WINDOW: u32 = 0x0800_0000;
            cmd.creation_flags(CREATE_NO_WINDOW);
        }
        let child = cmd.spawn().map_err(|e| format!("failed to start backend: {e}"))?;
        *self.child.lock().unwrap() = Some(child);
        Ok(())
    }

    pub fn wait_ready(&self, timeout: Duration) -> bool {
        let url = format!("{}/api/v1/health/live", self.config.base_url);
        let start = Instant::now();
        while start.elapsed() < timeout {
            if ureq::get(&url).timeout(Duration::from_millis(500)).call().is_ok() {
                return true;
            }
            std::thread::sleep(Duration::from_millis(300));
        }
        false
    }

    /// Returns true when the child process has exited.
    pub fn exited(&self) -> bool {
        match self.child.lock().unwrap().as_mut() {
            Some(c) => matches!(c.try_wait(), Ok(Some(_))),
            None => true,
        }
    }

    pub fn stop(&self) {
        if let Some(mut c) = self.child.lock().unwrap().take() {
            let _ = c.kill();
            let _ = c.wait();
        }
    }
}

impl Drop for Backend {
    fn drop(&mut self) {
        self.stop();
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn token_is_64_hex_and_unique() {
        let a = new_token();
        let b = new_token();
        assert_eq!(a.len(), 64);
        assert!(a.chars().all(|c| c.is_ascii_hexdigit()));
        assert_ne!(a, b);
    }
    #[test]
    fn binds_loopback_only() {
        assert_eq!(HOST, "127.0.0.1");
        assert!(Backend::new().config.base_url.starts_with("http://127.0.0.1:"));
    }
    #[test]
    fn picks_another_port_when_preferred_is_busy() {
        // Hold the preferred port with a listening socket (or something else already does).
        let _hold = std::net::TcpListener::bind((HOST, PREFERRED_PORT));
        assert!(port_in_use(PREFERRED_PORT));
        let p = pick_port();
        assert!(p > 0);
        assert_ne!(p, PREFERRED_PORT);
    }
}

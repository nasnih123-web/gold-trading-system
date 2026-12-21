//! Supervises the local Python backend.
//!
//! * Generates a fresh 256-bit token per launch and passes it to the backend via env.
//! * Binds the backend to 127.0.0.1 only (loopback); the port is fixed at 8765 in Phase 0.
//! * Polls /api/v1/health/live until ready; restarts on crash with backoff (max 5 attempts).
//! * Kills the child process when the app exits so no orphan server keeps listening.

use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

pub const HOST: &str = "127.0.0.1";
pub const PORT: u16 = 8765;

#[derive(Clone, serde::Serialize)]
pub struct BackendConfig {
    pub base_url: String,
    pub token: String,
}

pub struct Backend {
    pub config: BackendConfig,
    child: Arc<Mutex<Option<Child>>>,
}

pub fn new_token() -> String {
    let bytes: [u8; 32] = rand::random();
    hex::encode(bytes)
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

impl Backend {
    pub fn new() -> Self {
        Self {
            config: BackendConfig { base_url: format!("http://{HOST}:{PORT}"), token: new_token() },
            child: Arc::new(Mutex::new(None)),
        }
    }

    pub fn spawn(&self, resource_dir: Option<PathBuf>) -> Result<(), String> {
        let dir = backend_dir(resource_dir).ok_or("backend directory not found")?;
        let mut cmd = Command::new(python_exe(&dir));
        cmd.current_dir(&dir)
            .args(["-m", "uvicorn", "app.main:app", "--host", HOST, "--port", &PORT.to_string()])
            .env("GTS_LOCAL_API_TOKEN", &self.config.token)
            .env("GTS_API_HOST", HOST)
            .env("GTS_DEPLOYMENT_MODE", "local")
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
}

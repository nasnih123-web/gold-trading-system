/** Syntax highlighting for the strategy code editor overlay (Increment 9 XSS review).
 * Single-pass tokenizer: every character of the source is HTML-escaped (& < > " ') and only fixed <span> markup with a
 * constant colour is emitted, so source text can never become a tag or an attribute. */
const KEYWORDS = "strategy|input|if|else|void|int|double|return|entry|when|and|or|stop_loss|take_profit|risk|instrument|timeframe|true|false";
const TOK = new RegExp(String.raw`\/\/[^\n]*|"[^"\n]*"|\b\d+(?:\.\d+)?\b|\b(?:${KEYWORDS})\b`, "g");

export const escapeHtml = (t: string) =>
  t.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");

export function highlightCode(src: string): string {
  let html = "";
  let last = 0;
  for (const m of src.matchAll(TOK)) {
    const t = m[0];
    const at = m.index ?? 0;
    html += escapeHtml(src.slice(last, at));
    const color = t.startsWith("//") ? "var(--text-3)" : t.startsWith('"') ? "var(--teal)" : /^\d/.test(t) ? "var(--warn)" : "var(--gold)";
    html += `<span style="color:${color}">${escapeHtml(t)}</span>`;
    last = at + t.length;
  }
  return html + escapeHtml(src.slice(last));
}

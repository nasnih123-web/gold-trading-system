import { describe, expect, it } from "vitest";
import { highlightCode } from "@/features/builder/highlight";

describe("code highlighter (XSS review, Increment 9)", () => {
  it("never lets source text become markup", () => {
    for (const payload of ['<img src=x onerror=alert(1)>', '// a" onmouseover="alert(1)', '"x" onclick=alert(1) //"', "'><script>alert(1)</script>",
      'strategy("<svg/onload=alert(1)>")']) {
      const html = highlightCode(payload);
      const div = document.createElement("div");
      div.innerHTML = html;
      expect(div.querySelectorAll("*:not(span)")).toHaveLength(0);
      for (const el of Array.from(div.querySelectorAll("span"))) expect(el.getAttributeNames()).toEqual(["style"]);
      expect(div.textContent).toBe(payload);
    }
  });
  it("still highlights keywords, strings, numbers and comments", () => {
    const html = highlightCode('strategy("Gold") 42 // note');
    expect(html).toContain('<span style="color:var(--gold)">strategy</span>');
    expect(html).toContain('<span style="color:var(--teal)">&quot;Gold&quot;</span>');
    expect(html).toContain('<span style="color:var(--warn)">42</span>');
    expect(html).toContain('<span style="color:var(--text-3)">// note</span>');
  });
});

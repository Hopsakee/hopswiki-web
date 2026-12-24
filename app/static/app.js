// Everything here is an extra: every page works without it.
"use strict";

// Theme: kept in a cookie so the server can send the right colors at once.
const root = document.documentElement;
const toggle = document.getElementById("theme-toggle");
const label = () => { toggle.textContent = root.dataset.theme === "dark" ? "Light" : "Dark"; };
toggle.addEventListener("click", () => {
  root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
  document.cookie = `theme=${root.dataset.theme}; path=/; max-age=31536000; samesite=lax`;
  label();
});
label();

// "/" jumps to search, as on most reading sites.
document.addEventListener("keydown", (e) => {
  if (e.key !== "/" || e.ctrlKey || e.metaKey || e.altKey) return;
  if (e.target.closest("input, textarea, select, [contenteditable]")) return;
  e.preventDefault();
  document.getElementById("q").focus();
});

// Preview of a page when pointing at, or tabbing to, a link to it.
const box = document.getElementById("preview");
const cache = new Map();
let timer, current;
async function show(link) {
  const url = new URL(link.href).pathname.replace("/wiki/", "/preview/");
  if (!cache.has(url)) {
    try {
      const r = await fetch(url);
      cache.set(url, r.ok && !r.redirected ? await r.text() : "");
    } catch { return; }
  }
  if (current !== link || !cache.get(url)) return;
  box.innerHTML = cache.get(url);
  box.hidden = false;
  const r = link.getClientRects()[0];
  const below = r.bottom + box.offsetHeight + 12 < innerHeight;
  box.style.left = `${scrollX + Math.max(12, Math.min(r.left, root.clientWidth - box.offsetWidth - 12))}px`;
  box.style.top = `${scrollY + (below ? r.bottom + 8 : r.top - box.offsetHeight - 8)}px`;
}
function hide() { clearTimeout(timer); current = null; box.hidden = true; }
function over(e) {
  const link = e.target.closest?.("a[data-preview]");
  if (link === current) return;
  hide();
  if (link) { current = link; timer = setTimeout(show, 250, link); }
}
if (matchMedia("(hover: hover)").matches) document.addEventListener("mouseover", over);
document.addEventListener("focusin", (e) => { if (e.target.matches(":focus-visible")) over(e); });
document.addEventListener("keydown", (e) => { if (e.key === "Escape") hide(); });
addEventListener("scroll", () => { if (!box.hidden) hide(); }, { passive: true });

// Side column: show type and title once the big title has scrolled away.
const side = document.getElementById("side");
if (side) {
  const title = document.querySelector(".reading h1");
  new IntersectionObserver(([e]) => {
    side.classList.toggle("at-top", e.isIntersecting);
  }, { rootMargin: "-70px 0px 0px" }).observe(title);

  // And mark the section being read.
  const entries = [...side.querySelectorAll("li a")];
  const heads = entries.map((a) => document.getElementById(decodeURIComponent(a.hash.slice(1))));
  const mark = () => {
    const i = heads.findLastIndex((h) => h.getBoundingClientRect().top < 120);
    entries.forEach((a, n) => a.classList.toggle("here", n === i));
  };
  addEventListener("scroll", mark, { passive: true });
  mark();
}

// Copy the file name of the original.
for (const button of document.querySelectorAll(".copy")) {
  const name = button.previousElementSibling;
  button.hidden = false;
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(name.textContent);
      button.textContent = "Copied";
    } catch {
      // Not allowed by the browser: select it, so it can be copied by hand.
      getSelection().selectAllChildren(name);
      button.textContent = "Selected";
    }
    setTimeout(() => { button.textContent = "Copy"; }, 2000);
  });
}

// On the search page, results follow while typing.
const results = document.getElementById("results");
if (results) {
  const field = document.getElementById("q");
  let wait, latest = 0;
  field.addEventListener("input", () => {
    clearTimeout(wait);
    wait = setTimeout(async () => {
      // The chosen type and tags stay; the page number does not.
      const params = new URLSearchParams(location.search);
      params.set("q", field.value.trim());
      params.delete("page");
      const url = `/search?${params}`, mine = ++latest;
      try {
        const r = await fetch(url);
        if (!r.ok || r.redirected) return;
        const doc = new DOMParser().parseFromString(await r.text(), "text/html");
        if (mine !== latest) return;
        const open = results.querySelector("details")?.open;
        results.replaceChildren(...doc.getElementById("results").childNodes);
        const filter = results.querySelector("details");
        if (filter && open) filter.open = true;
        document.title = doc.title;
        history.replaceState(null, "", url);
      } catch { /* offline: pressing Enter still searches */ }
    }, 200);
  });
  if (!field.value) field.focus();
}

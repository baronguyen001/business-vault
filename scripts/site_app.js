(function () {
  "use strict";
  const C = window.NV.crypto;
  const S = window.NV.unlockStore;
  let PW = null, MAN = null, DATA = null, CHG = [], SITE = null;
  let LESSONS = [], BYID = {}, KOLS = {}, DOCBYPATH = {}, DOCBYID = {};
  let lastList = "#/lessons";
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const AREAS = ["Nguyên tắc chung", "OEM / nhập hàng", "Affiliate", "Kinh doanh tri thức", "Xuyên biên giới", "Solo + AI", "Vĩ mô"];
  const STEPS = ["Chọn", "Kiểm chứng", "Sản phẩm", "Giá", "Kênh", "Vận hành", "Rủi ro"];
  const MARKS = ["✅", "🟡", "⚠", "⏳", "❌"];
  const MARK_NAME = { "✅": "Đã kiểm chứng", "🟡": "Hợp lý, chưa kiểm chứng", "⚠": "Cần thận trọng", "⏳": "Nhận định thời điểm", "❌": "Sai / lỗi thời", "": "Chưa đánh giá" };
  const mkShow = (m) => (m === "⚠" ? "⚠️" : m || "·");
  const PAGE = 48;

  // ---------- lưu cục bộ (ghim, giao diện) ----------
  const LS = {
    get(k, d) { try { const v = localStorage.getItem(k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} },
  };
  let PINS = LS.get("bv.pins", {});
  const pinOf = (id) => PINS[id] || {};
  function setPin(id, patch) {
    const p = Object.assign({}, PINS[id] || {}, patch);
    if (!p.star && !p.done && !p.no && !p.note) delete PINS[id]; else PINS[id] = p;
    LS.set("bv.pins", PINS);
  }
  function dispScore(l) {
    if (l.score == null) return null;
    const p = pinOf(l.id);
    return Math.max(0, Math.min(100, l.score + (p.star ? 15 : 0) - (p.no ? 30 : 0)));
  }

  // ---------- tìm kiếm không dấu, giữ nguyên độ dài chuỗi để tô sáng ----------
  function nch(c) {
    if (c === "đ" || c === "Đ") return "d";
    const d = c.normalize("NFD");
    return d.charAt(0).toLowerCase();
  }
  function nstr(s) { let o = ""; for (let i = 0; i < s.length; i++) o += nch(s[i]); return o; }
  function hl(text, terms) {
    text = String(text || "").normalize("NFC");
    if (!terms.length) return esc(text);
    const n = nstr(text), r = [];
    for (const t of terms) { let i = 0; while (t && (i = n.indexOf(t, i)) >= 0) { r.push([i, i + t.length]); i += t.length; } }
    if (!r.length) return esc(text);
    r.sort((a, b) => a[0] - b[0]);
    const m = [r[0]];
    for (let k = 1; k < r.length; k++) { const l = m[m.length - 1]; if (r[k][0] <= l[1]) l[1] = Math.max(l[1], r[k][1]); else m.push(r[k]); }
    let out = "", p = 0;
    for (const [a, b] of m) { out += esc(text.slice(p, a)) + "<mark>" + esc(text.slice(a, b)) + "</mark>"; p = b; }
    return out + esc(text.slice(p));
  }
  const plain = (s) => String(s || "").replace(/[`*]/g, "").replace(/\[([^\]]+)\]\([^)]*\)/g, "$1");
  function haystack(l) {
    if (l._h) return l._h;
    const kn = l.kols.map((k) => (KOLS[k] ? KOLS[k].name : k)).join(" ");
    const sides = l.sides ? [l.sides.a, l.sides.b, l.sides.lean].join(" ") : "";
    l._h = nstr([l.title, l.summary, l.apply, l.detail, l.evaluation, sides, l.tags.join(" "), kn, l.area, l.step].join(" \n ").normalize("NFC"));
    return l._h;
  }
  function snippet(l, terms) {
    if (!terms.length) return "";
    const fields = [l.apply, l.detail, l.evaluation, l.sides ? l.sides.b + " " + l.sides.lean : ""];
    for (const f of fields) {
      if (!f) continue;
      const t = plain(f).normalize("NFC"), n = nstr(t), i = n.indexOf(terms[0]);
      if (i >= 0) { const a = Math.max(0, i - 50), b = Math.min(t.length, i + 90); return (a > 0 ? "…" : "") + t.slice(a, b) + (b < t.length ? "…" : ""); }
    }
    return "";
  }

  // ---------- markdown ----------
  function renderMd(md) {
    const html = marked.parse(md, { gfm: true, breaks: false });
    return DOMPurify.sanitize(html, { USE_PROFILES: { html: true, svg: true } });
  }
  function postProcess(root) {
    root.querySelectorAll("a[href]").forEach((a) => {
      const h = a.getAttribute("href") || "";
      if (/^https?:\/\//i.test(h)) { a.target = "_blank"; a.rel = "noopener noreferrer"; return; }
      if (h.startsWith("#")) return;
      let p = decodeURIComponent(h.split("#")[0]).replace(/^\.\//, "");
      const it = DOCBYPATH[p];
      if (it) { a.setAttribute("href", "#/doc/" + it.id); return; }
      const c = document.createElement("code"); c.textContent = a.textContent; a.replaceWith(c);
    });
    root.querySelectorAll("table").forEach((t) => {
      if (t.parentElement.classList.contains("tw")) return;
      const w = document.createElement("div"); w.className = "tw"; t.replaceWith(w); w.appendChild(t);
    });
    let n = 0;
    root.querySelectorAll("h2,h3,h4").forEach((h) => { h.id = "s" + n++; });
  }

  // ---------- biểu đồ SVG ----------
  function hbars(rows, opt) {
    opt = opt || {};
    const W = opt.w || 560, lw = opt.lw || 150, bh = 20, gap = 8, H = rows.length * (bh + gap) + 8;
    const max = Math.max(1, ...rows.map((r) => Math.max(r.value, r.value2 || 0)));
    let s = `<svg class="chart" viewBox="0 0 ${W} ${H}" width="${W}" role="img" aria-label="${esc(opt.label || "Biểu đồ")}">`;
    rows.forEach((r, i) => {
      const y = 4 + i * (bh + gap), bw = Math.max(1, (W - lw - 50) * r.value / max);
      const link = r.href ? (c) => `<a href="${r.href}">${c}</a>` : (c) => c;
      s += link(`<text class="lbl" x="${lw - 8}" y="${y + 14}" text-anchor="end">${esc(r.label)}</text><rect class="bar ${r.cls || ""}" x="${lw}" y="${y}" width="${bw}" height="${bh}" rx="3"><title>${esc(r.label)}: ${r.value}</title></rect><text class="val" x="${lw + bw + 6}" y="${y + 14}">${r.value}${r.value2 != null ? " (+" + r.value2 + " thô)" : ""}</text>`);
    });
    return s + "</svg>";
  }

  // ---------- dữ liệu ----------
  function prepare() {
    LESSONS = DATA.lessons;
    SHOTS = DATA.shots || {};
    BYID = {}; KOLS = {};
    LESSONS.forEach((l) => { BYID[l.id] = l; });
    DATA.kols.forEach((k) => { KOLS[k.slug] = k; });
    DOCBYPATH = {}; DOCBYID = {};
    MAN.groups.forEach((g) => g.items.forEach((it) => { DOCBYPATH[it.path] = it; DOCBYID[it.id] = it; }));
  }
  const kolName = (s) => (KOLS[s] ? KOLS[s].name : s);
  const fmtDate = (d) => (d ? d.split("-").reverse().join("/") : "chưa rõ ngày");

  // ---------- sidebar ----------
  function renderNav(filter) {
    const f = (filter || "").toLowerCase();
    const nth = LESSONS.filter((l) => l.origin === "tonghop" && l.type === "lesson").length;
    let h = `<h2>Business vault</h2><div class="top">
      <a href="#/" data-r="home"><span class="t">🏠 Trang chủ</span></a>
      <a href="#/lessons" data-r="lessons"><span class="t">📚 Bài học</span><span class="bd">${nth}</span></a>
      <a href="#/changes" data-r="changes"><span class="t">🕘 Nhật ký thay đổi</span></a>
      <a href="#/scoring" data-r="scoring"><span class="t">🧮 Cách tính điểm</span></a></div>
      <input type="search" id="q" placeholder="Lọc tài liệu..." value="${esc(filter || "")}">`;
    MAN.groups.forEach((g) => {
      const items = g.items.filter((it) => !f || (it.title + " " + it.path).toLowerCase().includes(f));
      if (!items.length) return;
      h += `<h3>${esc(g.name)}</h3>`;
      items.forEach((it) => {
        if (it.kol) {
          const t = it.title.replace(/^Bài học từ\s*/i, "");
          h += `<a href="#/doc/${it.id}" data-id="${it.id}" title="${esc(it.title)}"><span class="t">${it.icons ? esc(it.icons) + " " : ""}${esc(t)}</span>${it.new ? '<span class="dot" title="Có bài mới"></span>' : ""}<span class="bd">${it.n}</span></a>`;
        } else h += `<a href="#/doc/${it.id}" data-id="${it.id}"><span class="t">${esc(it.title)}</span></a>`;
      });
    });
    const th = LS.get("bv.theme", "auto"), fs = LS.get("bv.font", 16);
    h += `<div class="tools"><select id="theme" aria-label="Giao diện"><option value="auto">Tự động</option><option value="light">Sáng</option><option value="dark">Tối</option></select>
      <button id="fm" title="Giảm cỡ chữ">A−</button><button id="fp" title="Tăng cỡ chữ">A+</button></div>
      <div class="meta" id="meta">Cập nhật: ${esc((MAN.built || "").replace("T", " "))}</div>
      <a href="#" id="forget" style="${S && S.isSupported() ? "display:block" : ""}">Quên thiết bị này</a>`;
    $("nav").innerHTML = h;
    $("theme").value = th;
    $("q").addEventListener("input", (e) => { const v = e.target.value; renderNav(v); const q = $("q"); q.focus(); q.setSelectionRange(v.length, v.length); markNav(); });
    $("theme").addEventListener("change", (e) => applyTheme(e.target.value));
    $("fm").addEventListener("click", () => applyFont(fs_get() - 1));
    $("fp").addEventListener("click", () => applyFont(fs_get() + 1));
    $("forget").addEventListener("click", async (e) => { e.preventDefault(); try { await S.clear(); } catch (_) {} C.clearPassword(); location.hash = ""; location.reload(); });
    markNav();
  }
  const fs_get = () => LS.get("bv.font", 16);
  function applyFont(n) { n = Math.max(13, Math.min(22, n)); LS.set("bv.font", n); document.documentElement.style.setProperty("--fs", n + "px"); }
  function applyTheme(t) {
    LS.set("bv.theme", t);
    if (t === "light" || t === "dark") document.documentElement.dataset.theme = t; else delete document.documentElement.dataset.theme;
  }
  function markNav() {
    const r = parseHash();
    document.querySelectorAll("nav a").forEach((a) => {
      let on = false;
      if (a.dataset.id) on = r.p[0] === "doc" && r.p[1] === a.dataset.id;
      else if (a.dataset.r) on = (r.p[0] === a.dataset.r) || (a.dataset.r === "lessons" && r.p[0] === "lesson");
      a.classList.toggle("cur", on);
    });
  }

  // ---------- router ----------
  function parseHash() {
    const h = location.hash.slice(1);
    if (!h || h === "/") return { p: ["home"], q: new URLSearchParams() };
    if (/^[0-9a-f]{20}$/.test(h)) return { p: ["doc", h], q: new URLSearchParams() };
    const [path, qs] = h.split("?");
    return { p: path.split("/").filter(Boolean).map(decodeURIComponent), q: new URLSearchParams(qs || "") };
  }
  function setTitle(t) { document.title = t ? t + " · Business vault" : "Business vault"; $("ttl").textContent = t || "Business vault"; }
  async function route() {
    if (!PW) return;
    const r = parseHash();
    document.body.classList.remove("nav-open");
    markNav();
    const v = $("view");
    try {
      if (r.p[0] === "lessons") { lastList = location.hash || "#/lessons"; viewList(r.q); }
      else if (r.p[0] === "lesson") viewLesson(r.p[1]);
      else if (r.p[0] === "doc") await viewDoc(r.p[1], r.q.get("a"));
      else if (r.p[0] === "changes") viewChanges();
      else if (r.p[0] === "scoring") viewScoring();
      else viewHome();
    } catch (e) { v.innerHTML = `<p class="muted">Lỗi hiển thị: ${esc(e.message || e)}</p>`; }
    if (!(r.p[0] === "lessons")) window.scrollTo(0, 0);
  }

  // ---------- trang chủ ----------
  function viewHome() {
    setTitle("");
    const th = LESSONS.filter((l) => l.origin === "tonghop" && l.type === "lesson");
    const raw = LESSONS.filter((l) => l.origin === "kol");
    const cf = LESSONS.filter((l) => l.type === "conflict");
    const pins = Object.values(PINS);
    const nNew = LESSONS.filter((l) => l.is_new).length;
    const byArea = AREAS.map((a) => ({ label: a, value: th.filter((l) => l.area === a).length, value2: raw.filter((l) => l.area === a).length, href: "#/lessons?area=" + encodeURIComponent(a) }));
    const byMark = MARKS.map((m) => ({ label: m === "⚠" ? "⚠️ Thận trọng" : mkShow(m) + " " + MARK_NAME[m], value: th.filter((l) => l.rating === m).length, href: "#/lessons?mk=" + encodeURIComponent(m),
      cls: m === "✅" ? "c-ok" : m === "⚠" ? "c-warn" : m === "❌" ? "c-bad" : m === "⏳" ? "c-mu" : "" }));
    const newest = th.slice().sort((a, b) => (b.latest_date || "").localeCompare(a.latest_date || "") || (dispScore(b) - dispScore(a))).slice(0, 10);
    let due = th.filter((l) => l.review_due);
    let dueTxt = "Các bài ⏳ có ngày nguồn quá 90 ngày.";
    if (!due.length) {
      due = th.filter((l) => l.rating === "⏳" && l.review_at).sort((a, b) => a.review_at.localeCompare(b.review_at)).slice(0, 5);
      dueTxt = "Chưa có bài quá hạn. Sắp đến hạn xem lại:";
    }
    const top5 = th.slice().sort((a, b) => dispScore(b) - dispScore(a)).slice(0, 5);
    const li = (l, extra) => `<li><a href="#/lesson/${l.id}">${esc(l.title)}</a> <span class="muted small">${mkShow(l.rating)} ${dispScore(l)} · ${fmtDate(l.latest_date)}${extra ? " · " + extra : ""}</span></li>`;
    $("view").innerHTML = `<h1 class="pg">Trang chủ</h1>
      <div class="tiles"><div class="tile"><b>${th.length}</b><span>bài học tổng hợp</span></div><div class="tile"><b>${cf.length}</b><span>điểm KOL mâu thuẫn</span></div>
        <div class="tile"><b>${raw.length}</b><span>bài thô theo KOL</span></div><div class="tile"><b>${DATA.kols.filter((k) => k.n_raw || k.n_th).length}</b><span>KOL có bài học</span></div>
        <div class="tile"><b>${nNew}</b><span>bài mới ở lần build gần nhất</span></div><div class="tile"><b>${pins.filter((p) => p.star || p.done || p.no).length}</b><span>bài anh đã ghim/chấm</span></div></div>
      <div class="grid2 sec"><div class="box cg"><h3>Số bài học theo mảng</h3>${hbars(byArea, { label: "Số bài theo mảng", lw: 140 })}<div class="muted small">Cột đậm: bài tổng hợp. Số trong ngoặc: bài thô theo KOL.</div></div>
        <div class="box cg"><h3>Số bài học theo ký hiệu (bài tổng hợp)</h3>${hbars(byMark, { label: "Số bài theo ký hiệu", lw: 190 })}</div></div>
      <div class="grid2 sec"><div class="box"><h2>10 bài mới nhất</h2><ol class="mini">${newest.map((l) => li(l)).join("")}</ol></div>
        <div class="box"><h2>Cần xem lại</h2><p class="muted small">${dueTxt}</p>${due.length ? `<ul class="mini">${due.map((l) => li(l, l.review_due ? "quá hạn" : "hạn " + fmtDate(l.review_at))).join("")}</ul>` : '<p class="muted">Không có.</p>'}</div></div>
      <div class="grid2 sec"><div class="box"><h2>Top 5 theo điểm</h2><ol class="mini">${top5.map((l) => li(l)).join("")}</ol><p class="small"><a href="#/lessons?sort=score&top=1">Xem Top 20</a></p></div>
        <div class="box"><h2>Ghim của anh</h2><p>⭐ ${pins.filter((p) => p.star).length} · ✔ ${pins.filter((p) => p.done).length} · ✖ ${pins.filter((p) => p.no).length}</p>
        <p class="small"><a href="#/lessons?pin=star">Xem bài đã ⭐</a> · <a href="#/lessons?pin=done">đã áp dụng</a> · <a href="#/lessons?pin=no">không hợp</a></p>
        <p class="muted small">Cập nhật lần build: ${esc((DATA.built || "").replace("T", " "))}</p></div></div>`;
  }

  // ---------- danh sách bài học ----------
  const DEFAULTS = { sort: "new", type: "lesson" };
  function stateFrom(q) {
    const g = (k) => q.get(k) || "";
    return { q: g("q"), sort: g("sort") || DEFAULTS.sort, area: g("area"), step: g("step"), kol: g("kol"), mk: g("mk"), tag: g("tag"), t: g("t"),
      type: g("type") || DEFAULTS.type, pin: g("pin"), top: g("top") === "1", new_: g("new") === "1", raw: g("raw") === "1" };
  }
  function hashFrom(st) {
    const p = new URLSearchParams();
    const put = (k, v) => { if (v) p.set(k, v); };
    put("q", st.q); if (st.sort !== DEFAULTS.sort) put("sort", st.sort); put("area", st.area); put("step", st.step); put("kol", st.kol); put("mk", st.mk);
    put("tag", st.tag); put("t", st.t); if (st.type !== DEFAULTS.type) put("type", st.type); put("pin", st.pin);
    if (st.top) p.set("top", "1"); if (st.new_) p.set("new", "1"); if (st.raw) p.set("raw", "1");
    const s = p.toString();
    return "#/lessons" + (s ? "?" + s : "");
  }
  function filtered(st) {
    const terms = nstr(st.q.normalize("NFC")).split(/\s+/).filter(Boolean);
    const now = Date.now();
    const days = st.t ? parseInt(st.t, 10) : 0;
    let a = LESSONS.filter((l) => {
      if (st.type !== "all" && l.type !== st.type) return false;
      if (l.origin === "kol" && !st.raw) return false;
      if (st.area && l.area !== st.area) return false;
      if (st.step && l.step !== st.step) return false;
      if (st.kol && !l.kols.includes(st.kol)) return false;
      if (st.mk) { if (st.mk === "-" ? l.rating !== "" : l.rating !== st.mk) return false; }
      if (st.tag && !l.tags.includes(st.tag)) return false;
      if (days) { if (!l.latest_date || now - new Date(l.latest_date).getTime() > days * 864e5) return false; }
      if (st.top && !l.top20) return false;
      if (st.new_ && !l.is_new) return false;
      if (st.pin) {
        const p = pinOf(l.id);
        if (st.pin === "any" ? !(p.star || p.done || p.no) : st.pin === "none" ? (p.star || p.done || p.no) : !p[st.pin]) return false;
      }
      if (terms.length) { const h = haystack(l); for (const t of terms) if (!h.includes(t)) return false; }
      return true;
    });
    const sc = (l) => (dispScore(l) == null ? -1 : dispScore(l));
    const tr = { "✅": 4, "🟡": 3, "⏳": 2, "⚠": 1, "❌": 0, "": 1.5 };
    const cmp = {
      new: (x, y) => (y.latest_date || "").localeCompare(x.latest_date || "") || sc(y) - sc(x),
      score: (x, y) => sc(y) - sc(x) || (y.latest_date || "").localeCompare(x.latest_date || ""),
      cons: (x, y) => y.consensus - x.consensus || sc(y) - sc(x),
      trust: (x, y) => tr[y.rating] - tr[x.rating] || sc(y) - sc(x),
    }[st.sort] || ((x, y) => 0);
    a.sort(cmp);
    return { items: a, terms };
  }
  function pinBar(id) {
    const p = pinOf(id);
    return `<div class="pinbar" data-id="${id}"><button data-pin="star" class="${p.star ? "on" : ""}" title="Quan trọng (+15 điểm)">⭐</button><button data-pin="done" class="${p.done ? "on" : ""}" title="Đã áp dụng">✔</button><button data-pin="no" class="${p.no ? "on" : ""}" title="Không hợp (−30 điểm)">✖</button></div>`;
  }
  // ---------- ảnh chụp bài gốc ----------
  let SHOTS = {};
  function shotsOf(l) { return (l.sources || []).map((s) => s.url && SHOTS[s.url]).filter(Boolean); }
  function shotBtn(hid) { return hid ? ` <button class="chip shot" type="button" data-shot="${esc(hid)}" title="Ảnh chụp bài gốc (đã mã hoá)">🖼 Xem bài gốc</button>` : ""; }
  async function openShot(hid) {
    let box = $("shotbox");
    if (!box) {
      box = document.createElement("div"); box.id = "shotbox";
      box.addEventListener("click", (e) => { if (e.target === box || e.target.closest(".x")) box.remove(); });
      document.addEventListener("keydown", (e) => { if (e.key === "Escape" && $("shotbox")) $("shotbox").remove(); });
      document.body.appendChild(box);
    }
    box.innerHTML = '<div class="in"><p class="muted">Đang giải mã ảnh...</p></div>';
    try {
      const d = await C.fetchJson("s/" + hid + ".enc", PW);
      box.innerHTML = `<div class="in"><div class="row"><a href="${esc(d.url)}" target="_blank" rel="noopener noreferrer">Mở bài trên Facebook</a><button class="x" type="button">Đóng ✕</button></div><img alt="Ảnh chụp bài gốc" src="${esc(d.img)}"></div>`;
    } catch (e) { box.innerHTML = '<div class="in"><p>Không tải được ảnh.</p><button class="x" type="button">Đóng ✕</button></div>'; }
  }
  function cardHtml(l, terms) {
    const sc = dispScore(l), p = pinOf(l.id);
    const adj = sc != null && sc !== l.score ? ` <span class="muted small">(gốc ${l.score})</span>` : "";
    const badges = [`<span class="badge">${esc(l.area)}</span>`];
    if (l.step) badges.push(`<span class="badge">${esc(l.step)}</span>`);
    if (l.type === "conflict") badges.push('<span class="badge">Mâu thuẫn</span>');
    if (l.type === "opportunity") badges.push('<span class="badge">Cơ hội</span>');
    if (l.origin === "kol") badges.push('<span class="badge">Bài thô</span>');
    if (l.top20) badges.push(`<span class="badge top">Top ${l.top20}</span>`);
    if (l.is_new) badges.push('<span class="badge new">Mới</span>');
    if (l.review_due) badges.push('<span class="badge due">Cần xem lại</span>');
    const kols = l.kols.slice(0, 4).map((k) => `<button class="chip" data-f="kol:${esc(k)}">${esc(kolName(k))}</button>`).join(" ") + (l.kols.length > 4 ? ` <span class="muted small">+${l.kols.length - 4}</span>` : "");
    const tags = l.tags.slice(0, 6).map((t) => `<button class="chip" data-f="tag:${esc(t)}">#${esc(t)}</button>`).join(" ");
    const sn = snippet(l, terms);
    return `<article class="card"><div class="row"><span class="mk" title="${esc(MARK_NAME[l.rating])}">${mkShow(l.rating)}</span>${sc != null ? `<span class="score" title="Điểm 0-100">${sc}</span>${adj}` : ""}${badges.join("")}</div>
      <h3><a href="#/lesson/${l.id}">${hl(l.title, terms)}</a></h3><p class="sum">${hl(plain(l.summary), terms)}</p>${sn ? `<p class="snip">${hl(sn, terms)}</p>` : ""}
      <div class="row small muted">${kols} · ${esc(fmtDate(l.latest_date))}</div><div class="row">${tags}${shotBtn(shotsOf(l)[0])}</div>${l.type === "lesson" ? pinBar(l.id) : ""}</article>`;
  }
  function opts(list, cur, all) { return `<option value="">${all}</option>` + list.map((x) => { const v = Array.isArray(x) ? x[0] : x, t = Array.isArray(x) ? x[1] : x; return `<option value="${esc(v)}"${v === cur ? " selected" : ""}>${esc(t)}</option>`; }).join(""); }
  function viewList(q) {
    setTitle("Bài học");
    const st = stateFrom(q);
    const steps = STEPS.concat([...new Set(LESSONS.filter((l) => l.step && !STEPS.includes(l.step)).map((l) => l.step))].sort());
    const kols = DATA.kols.filter((k) => k.n_raw || k.n_th).sort((a, b) => a.name.localeCompare(b.name));
    const tagCount = {};
    LESSONS.forEach((l) => l.tags.forEach((t) => { tagCount[t] = (tagCount[t] || 0) + 1; }));
    const tags = Object.keys(tagCount).sort((a, b) => tagCount[b] - tagCount[a] || a.localeCompare(b)).slice(0, 80);
    const small = window.innerWidth <= 800;
    $("view").innerHTML = `<h1 class="pg">Bài học <span class="muted small" id="cnt"></span></h1>
      <div class="toolbar"><input type="search" id="fq" placeholder="Tìm toàn văn (không cần gõ dấu)..." value="${esc(st.q)}">
        <label class="small muted">Sắp xếp <select id="fsort"><option value="new">Mới nhất</option><option value="score">Điểm</option><option value="cons">Đồng thuận</option><option value="trust">Độ tin</option></select></label></div>
      <details class="filters" ${small ? "" : "open"}><summary>Bộ lọc</summary><div class="fgrid">
        <label>Mảng<select id="farea">${opts(AREAS, st.area, "Tất cả")}</select></label>
        <label>Bước<select id="fstep">${opts(steps, st.step, "Tất cả")}</select></label>
        <label>KOL<select id="fkol">${opts(kols.map((k) => [k.slug, k.icons + " " + k.name]), st.kol, "Tất cả")}</select></label>
        <label>Ký hiệu<select id="fmk">${opts([["✅", "✅ Đã kiểm chứng"], ["🟡", "🟡 Hợp lý"], ["⚠", "⚠️ Thận trọng"], ["⏳", "⏳ Thời điểm"], ["❌", "❌ Sai/lỗi thời"], ["-", "· Chưa đánh giá"]], st.mk, "Tất cả")}</select></label>
        <label>Tag<input type="text" id="ftag" list="taglist" value="${esc(st.tag)}" placeholder="vd. oem"><datalist id="taglist">${tags.map((t) => `<option value="${esc(t)}">`).join("")}</datalist></label>
        <label>Thời gian (ngày nguồn)<select id="ft">${opts([["7", "7 ngày"], ["30", "30 ngày"], ["90", "90 ngày"], ["365", "1 năm"]], st.t, "Mọi lúc")}</select></label>
        <label>Loại<select id="ftype">${opts([["lesson", "Bài học"], ["conflict", "Điểm mâu thuẫn"], ["opportunity", "Cơ hội gợi ý"], ["all", "Tất cả"]], st.type, "").replace('<option value="">', '<option value="" hidden>')}</select></label>
        <label>Ghim/chấm<select id="fpin">${opts([["star", "⭐ Quan trọng"], ["done", "✔ Đã áp dụng"], ["no", "✖ Không hợp"], ["any", "Có ghim"], ["none", "Chưa ghim"]], st.pin, "Tất cả")}</select></label>
        <label class="ck"><input type="checkbox" id="ftop"${st.top ? " checked" : ""}> Chỉ Top 20</label>
        <label class="ck"><input type="checkbox" id="fnew"${st.new_ ? " checked" : ""}> Chỉ bài mới</label>
        <label class="ck"><input type="checkbox" id="fraw"${st.raw ? " checked" : ""}> Gồm bài thô theo KOL</label>
        <label class="ck"><button id="fclear" type="button">Xoá lọc</button></label></div>
        <div class="row small"><button id="pexp" type="button">Xuất ghim</button> <button id="pimp" type="button">Nhập ghim</button><input type="file" id="pfile" accept="application/json" style="display:none"> <span class="muted">Ghim lưu trong trình duyệt này; xuất file để chuyển máy.</span></div></details>
      <div class="cards" id="cards"></div><button class="more" id="more" style="display:none"></button>`;
    $("fsort").value = st.sort;
    let shown = PAGE;
    const cur = () => stateFrom(new URLSearchParams(location.hash.split("?")[1] || ""));
    function draw() {
      const s = cur(), r = filtered(s);
      $("cnt").textContent = `${r.items.length} mục`;
      const list = r.items.slice(0, shown);
      $("cards").innerHTML = list.map((l) => cardHtml(l, r.terms)).join("") || '<p class="muted">Không có bài nào khớp bộ lọc.</p>';
      const m = $("more");
      m.style.display = r.items.length > shown ? "block" : "none";
      m.textContent = `Hiện thêm (${r.items.length - shown} mục)`;
    }
    function update() {
      const s = {
        q: $("fq").value.trim(), sort: $("fsort").value, area: $("farea").value, step: $("fstep").value, kol: $("fkol").value, mk: $("fmk").value,
        tag: $("ftag").value.trim().replace(/^#/, ""), t: $("ft").value, type: $("ftype").value || "lesson", pin: $("fpin").value,
        top: $("ftop").checked, new_: $("fnew").checked, raw: $("fraw").checked,
      };
      history.replaceState(null, "", hashFrom(s));
      lastList = location.hash;
      shown = PAGE; draw();
    }
    ["fq", "ftag"].forEach((id) => $(id).addEventListener("input", update));
    ["fsort", "farea", "fstep", "fkol", "fmk", "ft", "ftype", "fpin", "ftop", "fnew", "fraw"].forEach((id) => $(id).addEventListener("change", update));
    $("fclear").addEventListener("click", () => { history.replaceState(null, "", "#/lessons"); route(); });
    $("more").addEventListener("click", () => { shown += PAGE; draw(); });
    $("pexp").addEventListener("click", exportPins);
    $("pimp").addEventListener("click", () => $("pfile").click());
    $("pfile").addEventListener("change", importPins);
    $("cards").addEventListener("click", (e) => {
      const b = e.target.closest("button");
      if (!b) return;
      if (b.dataset.shot) { openShot(b.dataset.shot); return; }
      if (b.dataset.pin) { const id = b.parentElement.dataset.id; setPin(id, { [b.dataset.pin]: !pinOf(id)[b.dataset.pin] }); draw(); return; }
      if (b.dataset.f) { const [k, v] = b.dataset.f.split(":"); const s = cur(); if (k === "kol") { s.kol = v; s.raw = true; } else s.tag = v; history.replaceState(null, "", hashFrom(s)); route(); }
    });
    draw();
  }
  function exportPins() {
    const blob = new Blob([JSON.stringify({ version: 1, exported: new Date().toISOString(), pins: PINS }, null, 1)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob); a.download = "business-vault-ghim-" + new Date().toISOString().slice(0, 10) + ".json";
    document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  function importPins(e) {
    const f = e.target.files[0];
    if (!f) return;
    f.text().then((t) => {
      const d = JSON.parse(t), p = d.pins || d;
      let n = 0;
      Object.keys(p).forEach((id) => { if (typeof p[id] === "object") { PINS[id] = p[id]; n++; } });
      LS.set("bv.pins", PINS);
      alert("Đã nhập " + n + " ghim.");
      route();
    }).catch(() => alert("File không hợp lệ."));
  }

  // ---------- chi tiết bài học ----------
  function inl(s) { return DOMPurify.sanitize(marked.parseInline(String(s || "")), { USE_PROFILES: { html: true } }); }
  function viewLesson(id) {
    const l = BYID[id];
    if (!l) { $("view").innerHTML = '<p class="muted">Không tìm thấy bài học này (có thể đã bị đổi tên sau lần build mới). <a href="#/lessons">Về danh sách</a></p>'; return; }
    setTitle(l.title);
    const sc = dispScore(l), p = pinOf(l.id), doc = DOCBYPATH[l.doc_path];
    const kv = (h, body) => (body ? `<div class="kv"><h3>${h}</h3><div>${body}</div></div>` : "");
    const srcs = l.sources.map((s) => `<li>${s.url ? `<a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">${esc(s.name || kolName(s.kol))}</a>` : esc(s.name || kolName(s.kol))} <span class="muted small">${fmtDate(s.date)}</span>${shotBtn(s.url && SHOTS[s.url])}</li>`).join("");
    let body = "";
    if (l.type === "conflict") body = kv("Bên A", inl(l.sides.a)) + kv("Bên B", inl(l.sides.b)) + kv("Nên nghiêng về", inl(l.sides.lean));
    else if (l.origin === "tonghop") body = kv("Ý chính · Áp dụng", inl(l.summary)) + kv("Đánh giá", inl(l.evaluation));
    else body = kv("Ý chính", inl(l.summary)) + kv("Chi tiết / con số", inl(l.detail)) + kv("Áp dụng", inl(l.apply));
    const pr = l.score_parts;
    const parts = pr ? `<details class="kv"><summary>Chi tiết điểm</summary><table class="t"><tr><th>Thành phần</th><th>Giá trị</th><th>Trọng số</th></tr>
      <tr><td>Độ tin</td><td>${pr.trust}</td><td>40%</td></tr><tr><td>Đồng thuận (${l.consensus} KOL)</td><td>${pr.consensus}</td><td>25%</td></tr>
      <tr><td>Tính hành động</td><td>${pr.action}</td><td>20%</td></tr><tr><td>Độ hợp</td><td>${pr.fit}</td><td>15%</td></tr></table>${l.review_due ? '<p class="small">Đã trừ 10 điểm vì quá hạn xem lại.</p>' : ""}
      ${p.star || p.no ? `<p class="small">Điểm hiển thị đã ${p.star ? "cộng 15 (⭐)" : ""}${p.no ? "trừ 30 (✖)" : ""} so với điểm gốc ${l.score}.</p>` : ""}</details>` : "";
    $("view").innerHTML = `<div class="detail"><p class="small"><a href="${esc(lastList)}">← Danh sách</a></p>
      <div class="row"><span class="mk" title="${esc(MARK_NAME[l.rating])}" style="font-size:1.4rem">${mkShow(l.rating)}</span><span class="muted">${esc(MARK_NAME[l.rating])}</span>${sc != null ? `<span class="score">Điểm ${sc}</span>${sc !== l.score ? ` <span class="muted small">(gốc ${l.score})</span>` : ""}` : ""}
        <span class="badge">${esc(l.area)}</span>${l.step ? `<span class="badge">${esc(l.step)}</span>` : ""}${l.top20 ? `<span class="badge top">Top ${l.top20}</span>` : ""}${l.is_new ? '<span class="badge new">Mới</span>' : ""}${l.review_due ? '<span class="badge due">Cần xem lại</span>' : ""}</div>
      <h1 class="pg">${esc(l.title)}</h1>${l.type === "lesson" ? pinBar(l.id) : ""}
      ${body}${kv("KOL", l.kols.map((k) => `<a class="chip" href="#/lessons?kol=${encodeURIComponent(k)}&raw=1">${esc(KOLS[k] ? KOLS[k].icons + " " + KOLS[k].name : k)}</a>`).join(" · "))}
      ${kv("Nguồn gốc (ngày nguồn gần nhất " + fmtDate(l.latest_date) + ")", srcs ? `<ul class="mini">${srcs}</ul>` : "")}
      ${l.rating === "⏳" && l.review_at ? kv("Xem lại", "Sau ngày " + fmtDate(l.review_at)) : ""}
      ${kv("Tag", l.tags.map((t) => `<a class="chip" href="#/lessons?tag=${encodeURIComponent(t)}${l.origin === "kol" ? "&raw=1" : ""}">#${esc(t)}</a>`).join(" "))}
      ${doc ? `<p><a href="#/doc/${doc.id}?a=${encodeURIComponent(l.anchor)}">Mở trong tài liệu gốc (${esc(l.doc_path)})</a></p>` : ""}${parts}
      ${l.type === "lesson" ? `<div class="kv"><h3>Ghi chú của anh</h3><textarea id="note" placeholder="Ghi chú riêng (lưu trong trình duyệt này)">${esc(p.note || "")}</textarea></div>` : ""}</div>`;
    $("view").querySelectorAll("button[data-shot]").forEach((b) => b.addEventListener("click", () => openShot(b.dataset.shot)));
    let tm;
    const nt = $("note");
    if (nt) nt.addEventListener("input", () => { clearTimeout(tm); tm = setTimeout(() => setPin(l.id, { note: nt.value }), 300); });
    $("view").querySelector(".pinbar") && $("view").querySelector(".pinbar").addEventListener("click", (e) => {
      const b = e.target.closest("button"); if (!b) return;
      setPin(l.id, { [b.dataset.pin]: !pinOf(l.id)[b.dataset.pin] }); viewLesson(l.id);
    });
  }

  // ---------- tài liệu ----------
  async function viewDoc(id, anchor) {
    const it = DOCBYID[id];
    if (!it) { $("view").innerHTML = '<p class="muted">Không tìm thấy tài liệu.</p>'; return; }
    setTitle(it.title);
    $("view").innerHTML = '<p class="muted">Đang giải mã...</p>';
    const d = await C.fetchJson("d/" + id + ".enc", PW);
    if (!parseHash().p[1] || parseHash().p[1] !== id) return;
    $("view").innerHTML = `<div class="docwrap"><article class="md" id="md"></article><aside id="toc"></aside></div>`;
    const box = $("md");
    box.innerHTML = renderMd(d.md);
    postProcess(box);
    const hs = [...box.querySelectorAll("h2,h3")];
    const toc = $("toc");
    if (hs.length >= 4) {
      toc.innerHTML = '<div class="tt">Mục lục</div>' + hs.map((h) => `<a href="#" class="l${h.tagName === "H2" ? 2 : 3}" data-t="${h.id}">${esc(h.textContent)}</a>`).join("");
      toc.addEventListener("click", (e) => { const a = e.target.closest("a"); if (!a) return; e.preventDefault(); const h = document.getElementById(a.dataset.t); h && h.scrollIntoView({ behavior: "smooth", block: "start" }); });
      const links = [...toc.querySelectorAll("a")];
      const spy = () => {
        let cur = 0;
        hs.forEach((h, i) => { if (h.getBoundingClientRect().top < 90) cur = i; });
        links.forEach((a, i) => a.classList.toggle("on", i === cur));
      };
      window.removeEventListener("scroll", window._bvSpy); window._bvSpy = spy; window.addEventListener("scroll", spy, { passive: true }); spy();
    } else { toc.style.display = "none"; window.removeEventListener("scroll", window._bvSpy); }
    if (anchor) {
      const want = nstr(anchor.normalize("NFC")).replace(/[`*]/g, "");
      const h = [...box.querySelectorAll("h1,h2,h3,h4")].find((x) => nstr(x.textContent.normalize("NFC")).trim() === want.trim()) ||
        [...box.querySelectorAll("h1,h2,h3,h4")].find((x) => nstr(x.textContent.normalize("NFC")).includes(want.slice(0, 40)));
      if (h) { h.classList.add("flash"); setTimeout(() => h.scrollIntoView({ block: "start" }), 50); setTimeout(() => h.classList.remove("flash"), 2500); }
    }
  }

  // ---------- nhật ký, cách tính điểm ----------
  function viewChanges() {
    setTitle("Nhật ký thay đổi");
    const link = (a) => `<a href="#/lesson/${a.id}">${esc(a.title)}</a>`;
    const html = CHG.map((c) => {
      if (c.baseline) return `<div class="box sec"><h2>${esc(c.built.replace("T", " "))}</h2><p class="muted">${esc(c.note || "Bản đầu tiên.")}</p></div>`;
      const kn = (c.new_kols || []).map((k) => esc(kolName(k)));
      return `<div class="box sec"><h2>${esc(c.built.replace("T", " "))}</h2>
        ${c.added.length ? `<h3>Bài thêm (${c.added.length})</h3><ul class="mini">${c.added.map((a) => `<li>${mkShow(a.rating)} ${link(a)} <span class="muted small">${a.origin === "kol" ? "bài thô · " : ""}${(a.kols || []).map(kolName).join(", ")}</span></li>`).join("")}</ul>` : ""}
        ${c.changed.length ? `<h3>Đổi ký hiệu (${c.changed.length})</h3><ul class="mini">${c.changed.map((a) => `<li>${link(a)}: ${mkShow(a.from)} → ${mkShow(a.to)}</li>`).join("")}</ul>` : ""}
        ${c.removed.length ? `<h3>Bài bị gỡ/đổi tên (${c.removed.length})</h3><ul class="mini">${c.removed.map((a) => `<li>${esc(a.title)}</li>`).join("")}</ul>` : ""}
        ${kn.length ? `<h3>KOL mới</h3><p>${kn.join(", ")}</p>` : ""}</div>`;
    }).join("") || '<p class="muted">Chưa có thay đổi nào.</p>';
    $("view").innerHTML = `<h1 class="pg">Nhật ký thay đổi</h1><p class="muted small">Mỗi lần build so với bản trước (giữ 30 lần gần nhất).</p>${html}`;
  }
  function viewScoring() {
    setTitle("Cách tính điểm");
    const sc = DATA.scoring;
    $("view").innerHTML = `<div class="detail"><h1 class="pg">Cách tính điểm</h1>
      <p>Điểm 0–100 = <b>40% độ tin + 25% đồng thuận + 20% tính hành động + 15% độ hợp</b>, tính khi build, công khai và có thể kiểm.</p>
      <div class="sec"><h2>Độ tin (40%)</h2><table class="t">${Object.keys(sc.trust).map((k) => `<tr><td>${esc(k)}</td><td>${sc.trust[k]}</td></tr>`).join("")}</table></div>
      <div class="sec"><h2>Đồng thuận (25%)</h2><table class="t">${Object.keys(sc.consensus).map((k) => `<tr><td>${esc(k)}</td><td>${sc.consensus[k]}</td></tr>`).join("")}</table><p class="muted small">Đếm số KOL độc lập, không đếm số bài. Bài thô theo KOL luôn là 1 KOL.</p></div>
      <div class="sec"><h2>Tính hành động (20%)</h2><p>${esc(sc.action)}</p></div>
      <div class="sec"><h2>Độ hợp (15%)</h2><p>${esc(sc.fit)}</p></div>
      <div class="sec"><h2>Quá hạn xem lại</h2><p>${esc(sc.review_due)}</p></div>
      <div class="sec"><h2>Ghim của anh</h2><p>${esc(sc.pins)}</p></div>
      <div class="sec"><h2>Top 20</h2><p>20 bài điểm cao nhất trong các bài tổng hợp (không tính bài thô, mâu thuẫn, cơ hội). Hoà điểm thì xét đồng thuận rồi ngày nguồn mới hơn.</p></div>
      <div class="sec"><h2>Ký hiệu</h2><table class="t">${Object.keys(DATA.mark_label).map((k) => `<tr><td>${mkShow(k)}</td><td>${esc(DATA.mark_label[k])}</td></tr>`).join("")}</table></div></div>`;
  }

  // ---------- mở khoá (giữ nguyên luồng cũ) ----------
  async function site() { if (!SITE) SITE = await (await fetch("site.json", { cache: "no-store" })).json(); return SITE; }
  async function fp() { const s = await site(); return S.fingerprint(s.salt, s.kdf_iterations); }

  async function unlock(secret, opts) {
    MAN = await C.fetchJson("manifest.enc", secret);
    const v = encodeURIComponent(MAN.built || "");
    [DATA, CHG] = await Promise.all([C.fetchJson("lessons.enc?v=" + v, secret), C.fetchJson("changes.enc?v=" + v, secret)]);
    PW = secret;
    if (typeof secret === "string") {
      C.savePassword && C.savePassword(secret);
      if (opts && opts.remember && S && S.isSupported()) {
        try { const s = await site(); await S.save(await C.keyFor(secret, s.salt, s.kdf_iterations), await fp()); } catch (e) {}
      }
    }
    prepare();
    $("lock").style.display = "none"; $("app").classList.add("on");
    renderNav("");
    route();
  }

  async function auto() {
    const pw = C.loadPassword && C.loadPassword();
    if (pw) { try { await unlock(pw); return; } catch (e) { C.clearPassword(); } }
    if (S && S.isSupported()) {
      try { const key = await S.load(await fp()); if (key) { await unlock(key); return; } } catch (e) { try { await S.clear(); } catch (_) {} }
    } else { $("remrow").style.display = "none"; }
  }

  $("f").addEventListener("submit", async (e) => {
    e.preventDefault(); $("err").textContent = "Đang giải mã...";
    try { await unlock($("pw").value, { remember: $("rem").checked }); $("err").textContent = ""; }
    catch (err) { $("err").textContent = err.name === "BadPasswordError" ? "Sai mật khẩu" : (err.message || "Lỗi tải dữ liệu"); C.clearPassword(); }
  });
  $("menu").addEventListener("click", () => document.body.classList.toggle("nav-open"));
  $("scrim").addEventListener("click", () => document.body.classList.remove("nav-open"));
  window.addEventListener("hashchange", () => PW && route());
  auto();
})();

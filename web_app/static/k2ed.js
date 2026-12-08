/* K2 Editorial workspace — front-end for the ComfyUI node "Comfyui-K2-Editorial"
   This file is a client written for this app; it contains no code or motif data from the node.
   The node itself is (c) 2026 灵冻不冻 (lingdongbudong), motif library by 辞雪沐春, under PolyForm Strict 1.0.0
   (personal non-commercial use only); users must install it themselves from the link below and follow its licence.
   https://github.com/lingdongbudong/Comfyui-K2-Editorial
   Prompt assembly runs inside the node; this file drives it through /api/k2ed/* (proxied to ComfyUI /k2ed/*). */
(function () {
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const api = async (path, body) => {
    const r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const t = await r.text(); let d = {}; try { d = JSON.parse(t); } catch (e) { d = { error: t.slice(0, 200) }; }
    if (!r.ok || d.ok === false) throw new Error(d.error || `HTTP ${r.status}`);
    return d;
  };
  const AR_MAP = { "16:9": "16:9 (Widescreen)", "3:2": "3:2 (Photo)", "4:3": "4:3 (Standard)", "1:1": "1:1 (Square)", "4:5": "3:4 (Portrait Standard)", "3:4": "3:4 (Portrait Standard)", "2:3": "2:3 (Portrait Photo)", "9:16": "9:16 (Portrait Widescreen)" };
  const BRANCH_VI = { scene: "Cảnh 3D", poster: "Poster phẳng", short: "Prompt ngắn" };
  const K2_ZH_VI = {
    "白垩原典": "Nguyên bản Phấn trắng", "晨曦海报": "Poster Bình minh", "黑曜暗调": "Tông tối Obsidian",
    "V6 场景": "Cảnh V6", "工业构造": "Kiến trúc Công nghiệp", "全部": "Tất cả", "自动": "Tự động", "保持": "Giữ nguyên",
  };
  const hasZh = (s) => /[\u4e00-\u9fff]/.test(String(s || ""));
  let k2ZhCache = {};
  try { k2ZhCache = JSON.parse(localStorage.getItem("k2ed_zh_vi_cache_v1") || "{}"); } catch {}
  const trK2 = (s, fallback = "") => {
    const k = String(s || "").trim();
    if (!k) return fallback;
    if (K2_ZH_VI[k]) return K2_ZH_VI[k];
    if (k2ZhCache[k]) return k2ZhCache[k];
    return hasZh(k) ? (fallback || k) : k;
  };
  async function translateK2Zh(items) {
    const uniq = [...new Set((items || []).map((x) => String(x || "").trim()).filter((x) => x && hasZh(x) && !K2_ZH_VI[x] && !k2ZhCache[x]))];
    if (!uniq.length) return;
    try {
      const d = await api("/api/translate_vi", { text: "Dịch từng dòng sau từ tiếng Trung sang tiếng Việt ngắn gọn, giữ nguyên số dòng:\n" + uniq.slice(0, 60).join("\n") });
      const lines = String(d.translation || "").split(/\r?\n/).map((x) => x.trim());
      uniq.slice(0, 60).forEach((orig, i) => { if (lines[i]) k2ZhCache[orig] = lines[i]; });
      try { localStorage.setItem("k2ed_zh_vi_cache_v1", JSON.stringify(k2ZhCache)); } catch {}
    } catch {}
  }
  const LS_KEY = "k2ed_ws_state_v1";
  const S = { loaded: false, man: null, motifs: [], favs: { characters: [], motifs: [], works: [], costumes: [] }, pick: new Set(), works: [], char: null, motif: null, tab: "motifs", s2Styles: [], last: null };

  const HTML = `
  <aside class="panel" style="max-height:calc(100vh - 120px); overflow:auto;">
    <div style="font-size:14px; font-weight:800; margin-bottom:4px; color:#fde68a;">🏛️ K2 Editorial</div>
    <div style="font-size:10px; color:var(--muted); margin-bottom:10px;">Prompt dài cho Krea 2 (ánh sáng phấn trắng / editorial) của lingdongbudong, mẫu đề từ Cixue Muchun · chỉ dùng cá nhân, phi thương mại · <a href="https://github.com/lingdongbudong/Comfyui-K2-Editorial" target="_blank" rel="noopener" style="color:#93c5fd;">nguồn</a></div>
    <div id="kStatus" style="font-size:11px; color:var(--muted); margin-bottom:8px;"></div>

    <div class="field"><label>Nhân vật</label>
      <div id="kCharBox" style="display:flex; gap:8px; align-items:center; background:var(--card); border:1px solid var(--border); border-radius:8px; padding:6px;"></div>
      <div class="row" style="gap:6px; margin-top:6px;">
        <select id="kCharRand" style="flex:1; min-width:0;"><option value="all">🎲 Random: mọi nhân vật</option><option value="fav">🎲 Random: nhân vật ★</option><option value="work">🎲 Random: cùng tác phẩm đang lọc</option></select>
        <button type="button" class="btn sm" id="kCharRandBtn">🎲</button>
      </div>
    </div>
    <div class="field"><label>Mẫu đề (motif)</label>
      <div id="kMotifBox" style="display:flex; gap:8px; align-items:center; background:var(--card); border:1px solid var(--border); border-radius:8px; padding:6px;"></div>
      <div class="row" style="gap:6px; margin-top:6px;">
        <select id="kMotifRand" style="flex:1; min-width:0;"><option value="pick">🎲 Random: nhóm đã đánh dấu</option><option value="filter">🎲 Random: theo bộ lọc đang xem</option><option value="fav">🎲 Random: mẫu đề ★</option><option value="all">🎲 Random: tất cả</option></select>
        <button type="button" class="btn sm" id="kMotifRandBtn">🎲</button>
      </div>
      <div id="kPickInfo" style="font-size:10px; color:var(--muted); margin-top:3px;"></div>
    </div>
    <div class="field"><label>Khung hình</label><select id="kAspect"></select></div>
    <div class="field"><label>Trang phục (kiểu dáng)</label><select id="kCostume"></select></div>
    <div class="field"><label>Bộ đồ cụ thể (tab Trang phục)</label>
      <div class="row" style="gap:6px;"><input type="text" id="kItem" placeholder="trống = theo kiểu dáng" style="flex:1;" /><button type="button" class="btn sm" id="kItemClr">✕</button></div></div>
    <div class="field"><label>Chữ trên ảnh (tiêu đề tiếng Anh)</label><input type="text" id="kDisplay" placeholder="trống = giữ chữ của mẫu đề" /></div>
    <div class="field"><label>Thay chữ</label><select id="kTextMode"><option value="all">Thay toàn bộ chữ</option><option value="title">Chỉ giữ tiêu đề chính</option></select></div>
    <label class="toggle-row"><span>Không có chữ trên ảnh</span><input type="checkbox" id="kNoText" /></label>
    <label class="toggle-row"><span>Khoá màu tóc gốc của nhân vật</span><input type="checkbox" id="kHairLock" /></label>
    <label class="toggle-row"><span>Bỏ phần tả trang phục (dùng LoRA trang phục)</span><input type="checkbox" id="kLora" /></label>
    <button type="button" class="btn" id="kBuild" style="width:100%; margin-top:8px; border-color:#facc15; color:#fde68a;">🧩 Ghép prompt</button>
    <button type="button" class="btn sm" id="kBoth" style="width:100%; margin-top:6px;">🎲 Random nhân vật + mẫu đề rồi ghép</button>
  </aside>
  <main class="panel" style="display:flex; flex-direction:column; gap:10px; max-height:calc(100vh - 120px); overflow:auto;">
    <div style="background:var(--card); border:1px solid var(--border); border-radius:10px; padding:10px;">
      <div class="row" style="justify-content:space-between; align-items:center;"><b style="font-size:13px;">📝 Prompt</b><span id="kStats" style="font-size:11px; color:#fde68a;"></span></div>
      <textarea id="kText" rows="9" style="width:100%; margin-top:6px; font-size:12px;" placeholder="Chọn nhân vật + mẫu đề rồi bấm 🧩 Ghép prompt"></textarea>
      <div class="row" style="gap:6px; flex-wrap:wrap; margin-top:6px;"><button type="button" class="btn sm" id="kCopy">📋 Copy</button><button type="button" class="btn sm" id="kLogBtn">📊 Nhật ký ghép</button></div>
      <div id="kLog" style="display:none; font-size:11px; color:var(--muted); margin-top:6px; white-space:pre-wrap;"></div>
      <div class="row" style="gap:6px; flex-wrap:wrap; margin-top:8px; align-items:center;">
        <select id="kDrawStyle" style="flex:1; min-width:150px;"></select>
        <select id="kDrawAR" style="flex:1; min-width:150px;"></select>
        <label style="font-size:11px; display:flex; align-items:center; gap:4px; color:#ddd6fe;" title="Phóng to ×1.5 nét cao cho Krea 2 &amp; Anima"><input type="checkbox" id="kHires" checked style="width:auto; margin:0;" /> 🔎 Hires ×1.5</label>
        <button type="button" class="btn sm" id="kDraw" style="border-color:var(--accent); color:#93c5fd;">🖌️ Vẽ ảnh</button>
      </div>
      <div id="kDrawOut" style="margin-top:8px;"></div>
    </div>
    <div class="tabs" id="kTabs" style="flex-wrap:wrap;">
      <button type="button" class="tab active" data-k="motifs">🖼️ Mẫu đề</button>
      <button type="button" class="tab" data-k="chars">🧍 Nhân vật</button>
      <button type="button" class="tab" data-k="outfits">👚 Trang phục</button>
    </div>
    <div id="kTabBody"></div>
  </main>
  <aside class="panel" id="k2GalleryPane" style="max-height:calc(100vh - 120px); overflow:auto; display:flex; flex-direction:column; gap:8px; min-width:0;">
    <div class="row" style="justify-content:space-between; align-items:center; gap:4px; flex-wrap:wrap;">
      <b style="font-size:13px; color:#fde68a;">🖼️ Thư viện ảnh</b>
      <div class="row" style="gap:4px; flex:0 0 auto;">
        <button type="button" class="btn sm" id="k2GalBulkBtn" style="border-color:rgba(239,68,68,0.55); color:#fca5a5;" title="Chọn nhiều ảnh để xóa cùng lúc">☑️ Xóa</button>
        <button type="button" class="btn sm" id="k2GalToggleAll" title="Hiện/ẩn toàn bộ prompt">Prompt</button>
        <button type="button" class="btn sm" id="k2GalRefresh" title="Làm mới">↻</button>
      </div>
    </div>
    <div class="bulk-del-bar" id="k2BulkBar" style="margin-bottom:0; padding:6px 8px;">
      <span id="k2BulkCount" style="font-weight:700; color:#fecaca; font-size:11px;">Đã chọn: 0</span>
      <div class="row" style="gap:4px; flex:0 0 auto;">
        <button type="button" class="btn sm" id="k2BulkAllBtn" style="padding:2px 6px; font-size:11px;">Tất cả</button>
        <button type="button" class="btn sm" id="k2BulkNoneBtn" style="padding:2px 6px; font-size:11px;">Bỏ</button>
        <button type="button" class="btn sm" id="k2BulkDelBtn" style="background:#dc2626; border-color:#ef4444; color:#fff; padding:2px 7px; font-size:11px;" disabled>🗑️ Xóa (0)</button>
        <button type="button" class="btn sm" id="k2BulkCancelBtn" style="padding:2px 6px; font-size:11px;">✕</button>
      </div>
    </div>
    <div id="k2Gallery" class="gallery" style="grid-template-columns:repeat(2, minmax(0, 1fr)); gap:10px;"></div>
  </aside>`;

  const status = (t, err) => { const e = $("kStatus"); if (e) { e.textContent = t || ""; e.style.color = err ? "var(--err)" : "var(--muted)"; } };
  const thumb = (t) => (t ? `/api/k2ed/thumb/${t.split("/").map(encodeURIComponent).join("/")}` : "");
  function fill(sel, items, val) { sel.innerHTML = ""; items.forEach(([v, t]) => { const o = document.createElement("option"); o.value = v; o.textContent = t; sel.appendChild(o); }); if (val !== undefined && items.some(([v]) => v === val)) sel.value = val; }
  function card(img, title, sub, selected, extra, badge) {
    return `<div class="k-card" ${extra || ""} style="cursor:pointer; position:relative; background:var(--card); border:2px solid ${selected ? "#facc15" : "var(--border)"}; border-radius:9px; padding:5px; display:flex; flex-direction:column; gap:3px;">
      ${badge ? `<div style="position:absolute; top:8px; left:8px; background:rgba(0,0,0,.65); color:#fde68a; font-size:10px; border-radius:5px; padding:1px 5px;">${badge}</div>` : ""}
      <div style="aspect-ratio:3/4; background:#1f2937; border-radius:6px; overflow:hidden; display:flex; align-items:center; justify-content:center; color:#6b7280;">${img ? `<img src="${img}" loading="lazy" style="width:100%; height:100%; object-fit:cover;" onerror="this.replaceWith(document.createTextNode('·'))" />` : "·"}</div>
      <div style="font-size:11px; font-weight:700; line-height:1.2;">${title}</div><div style="font-size:10px; color:var(--muted); line-height:1.2;">${sub}</div></div>`;
  }
  const grid = (inner) => `<div style="display:grid; grid-template-columns:repeat(auto-fill,minmax(120px,1fr)); gap:8px;">${inner}</div>`;
  const save = () => { try { localStorage.setItem(LS_KEY, JSON.stringify({ char: S.char, motif: S.motif && S.motif.id, aspect: $("kAspect").value, costume: $("kCostume").value, item: $("kItem").value, display: $("kDisplay").value, mode: $("kTextMode").value, notext: $("kNoText").checked, hair: $("kHairLock").checked, lora: $("kLora").checked, style: $("kDrawStyle").value })); } catch (e) {} };

  function renderChar() {
    const c = S.char;
    $("kCharBox").innerHTML = c ? `<img src="${thumb(c.thumb)}" style="width:42px; height:56px; object-fit:cover; border-radius:5px;" onerror="this.remove()" /><div style="font-size:12px;"><b>${esc(c.id)}</b><div style="font-size:10px; color:var(--muted);">${esc(c.work || "")}</div></div>` : `<span style="font-size:11px; color:var(--muted);">Chưa chọn (tab Nhân vật)</span>`;
  }
  function renderMotif() {
    const m = S.motif;
    $("kMotifBox").innerHTML = m ? `<img src="${thumb(m.thumb)}" style="width:42px; height:56px; object-fit:cover; border-radius:5px;" onerror="this.remove()" /><div style="font-size:12px;"><b>${esc(m.title)}</b><div style="font-size:10px; color:var(--muted);">${BRANCH_VI[m.branch] || m.branch} · ${esc(m.ratio || "")} · ${m.words || "?"} từ</div></div>` : `<span style="font-size:11px; color:var(--muted);">Chưa chọn (tab Mẫu đề)</span>`;
    $("kPickInfo").textContent = S.pick.size ? `Nhóm random đang có ${S.pick.size} mẫu đề (Shift+bấm thẻ để thêm/bỏ)` : "Shift+bấm thẻ mẫu đề để đưa vào nhóm random";
    syncDrawAR();
  }
  function syncDrawAR() {
    const a = $("kAspect").value === "auto" ? (S.motif && S.motif.ratio) || "16:9" : $("kAspect").value;
    if (AR_MAP[a] && $("kDrawAR")) $("kDrawAR").value = AR_MAP[a];
  }

  // ---------- motifs ----------
  const mf = { q: "", branch: "", series: "", genre: "", tag: "", only: "", n: 120 };
  function filteredMotifs() {
    const q = mf.q.toLowerCase(), fav = new Set(S.favs.motifs);
    return S.motifs.filter((m) => (!mf.branch || m.branch === mf.branch) && (!mf.series || m.series === mf.series) && (!mf.genre || m.genre === mf.genre) &&
      (!mf.tag || (m.tags || []).includes(mf.tag)) && (mf.only !== "fav" || fav.has(m.id)) && (mf.only !== "pick" || S.pick.has(m.id)) &&
      (!q || (m.title || "").toLowerCase().includes(q) || (m.zh || "").includes(mf.q) || (m.title_zh || "").includes(mf.q) || m.id.includes(q)));
  }
  function renderMotifs() {
    const man = S.man, body = $("kTabBody"), fav = new Set(S.favs.motifs);
    const all = filteredMotifs(), list = all.slice(0, mf.n);
    const opt = (arr, cur) => arr.map((x) => `<option value="${esc(x.key)}" ${x.key === cur ? "selected" : ""}>${esc(trK2(x.zh, x.key))} (${x.count})</option>`).join("");
    body.innerHTML = `<div class="row" style="gap:6px; margin-bottom:8px; flex-wrap:wrap;">
        <input type="text" id="kMq" placeholder="Tìm tiêu đề..." value="${esc(mf.q)}" style="flex:2; min-width:140px;" />
        <select id="kMb" style="flex:1;"><option value="">Mọi loại</option>${["scene", "poster", "short"].map((b) => `<option value="${b}" ${b === mf.branch ? "selected" : ""}>${BRANCH_VI[b]}</option>`).join("")}</select>
        <select id="kMs" style="flex:1;"><option value="">Mọi series</option>${opt(man.series || [], mf.series)}</select>
        <select id="kMg" style="flex:1;"><option value="">Mọi thể loại</option>${opt(man.genres || [], mf.genre)}</select>
        <select id="kMt" style="flex:1;"><option value="">Mọi tag</option>${opt(man.tags || [], mf.tag)}</select>
        <select id="kMo" style="flex:1;"><option value="">Tất cả</option><option value="fav" ${mf.only === "fav" ? "selected" : ""}>Chỉ ★</option><option value="pick" ${mf.only === "pick" ? "selected" : ""}>Chỉ nhóm random</option></select>
        <button type="button" class="btn sm" id="kMclr">Bỏ nhóm random</button></div>
      <div style="font-size:11px; color:var(--muted); margin-bottom:6px;">${all.length} mẫu đề · bấm = chọn · Shift+bấm = thêm/bỏ nhóm random (🎲) · chuột phải = ★</div>` +
      grid(list.map((m) => card(thumb(m.thumb), `${fav.has(m.id) ? "★ " : ""}${esc(m.title)}`, `${BRANCH_VI[m.branch] || ""} · ${esc(m.ratio || "")}`, S.motif && S.motif.id === m.id, `data-mid="${esc(m.id)}"`, S.pick.has(m.id) ? "🎲" : "")).join("")) +
      (all.length > mf.n ? `<div style="text-align:center; margin-top:8px;"><button type="button" class="btn sm" id="kMmore">Xem thêm (${all.length - mf.n})</button></div>` : "");
    $("kMq").oninput = (e) => { mf.q = e.target.value; mf.n = 120; clearTimeout(mf.t); mf.t = setTimeout(renderMotifs, 250); };
    [["kMb", "branch"], ["kMs", "series"], ["kMg", "genre"], ["kMt", "tag"], ["kMo", "only"]].forEach(([id, k]) => { $(id).onchange = (e) => { mf[k] = e.target.value; mf.n = 120; renderMotifs(); }; });
    $("kMclr").onclick = async () => { try { const d = await api("/api/k2ed/pick", { clear: true }); S.pick = new Set(d.motif || []); renderMotifs(); renderMotif(); } catch (e) { status(e.message, true); } };
    if ($("kMmore")) $("kMmore").onclick = () => { mf.n += 240; renderMotifs(); };
    body.querySelectorAll(".k-card").forEach((c) => {
      c.onclick = async (e) => {
        const id = c.dataset.mid;
        if (e.shiftKey) { try { const d = await api("/api/k2ed/pick", S.pick.has(id) ? { remove: [id] } : { add: [id] }); S.pick = new Set(d.motif || []); renderMotifs(); renderMotif(); } catch (er) { status(er.message, true); } return; }
        S.motif = S.motifs.find((m) => m.id === id); renderMotif(); renderMotifs(); save();
      };
      c.oncontextmenu = async (e) => { e.preventDefault(); const id = c.dataset.mid;
        try { S.favs = await api("/api/k2ed/favs", { kind: "motif", id, on: !S.favs.motifs.includes(id) }); renderMotifs(); } catch (er) { status(er.message, true); } };
    });
  }

  // ---------- characters (paged on the node side) ----------
  const cf = { q: "", work: "", offset: 0, data: null };
  async function loadChars() {
    const qs = new URLSearchParams({ q: cf.q, work: cf.work, offset: cf.offset, limit: 96 });
    cf.data = await api(`/api/k2ed/chars?${qs}`);
    if (cf.data.works) S.works = cf.data.works;
    if (cf.data.fav) S.favs.characters = cf.data.fav;
  }
  async function renderChars() {
    const body = $("kTabBody");
    try { await loadChars(); } catch (e) { body.innerHTML = `<div style="color:var(--err);">${esc(e.message)}</div>`; return; }
    const d = cf.data, fav = new Set(S.favs.characters);
    body.innerHTML = `<div class="row" style="gap:6px; margin-bottom:8px; flex-wrap:wrap;">
        <input type="text" id="kCq" placeholder="Tìm tên / tác phẩm..." value="${esc(cf.q)}" style="flex:2; min-width:160px;" />
        <select id="kCw" style="flex:1; min-width:140px;"><option value="">Mọi tác phẩm (${S.works.length})</option><option value="__fav__" ${cf.work === "__fav__" ? "selected" : ""}>★ Nhân vật yêu thích</option>${S.works.map((w) => `<option value="${esc(w.en)}" ${w.en === cf.work ? "selected" : ""}>${esc(w.en)} (${w.count})</option>`).join("")}</select></div>
      <div style="font-size:11px; color:var(--muted); margin-bottom:6px;">${d.total} nhân vật · bấm = chọn · chuột phải = ★ · số bộ đồ gốc ghi ở góc</div>` +
      grid((d.items || []).map((c) => card(thumb(c.thumb), `${fav.has(c.id) ? "★ " : ""}${esc(c.id)}`, esc(c.work || ""), S.char && S.char.id === c.id, `data-cid="${esc(c.id)}"`, c.n_outfits ? `👚${c.n_outfits}` : "")).join("")) +
      `<div class="row" style="gap:6px; justify-content:center; margin-top:8px;">${cf.offset > 0 ? `<button type="button" class="btn sm" id="kCprev">← Trước</button>` : ""}<span style="font-size:11px; color:var(--muted);">${cf.offset + 1}–${Math.min(cf.offset + 96, d.total)} / ${d.total}</span>${cf.offset + 96 < d.total ? `<button type="button" class="btn sm" id="kCnext">Sau →</button>` : ""}</div>`;
    $("kCq").oninput = (e) => { cf.q = e.target.value; cf.offset = 0; clearTimeout(cf.t); cf.t = setTimeout(renderChars, 300); };
    $("kCw").onchange = (e) => { cf.work = e.target.value; cf.offset = 0; renderChars(); };
    if ($("kCprev")) $("kCprev").onclick = () => { cf.offset = Math.max(0, cf.offset - 96); renderChars(); };
    if ($("kCnext")) $("kCnext").onclick = () => { cf.offset += 96; renderChars(); };
    body.querySelectorAll(".k-card").forEach((c) => {
      c.onclick = () => { S.char = (d.items || []).find((x) => x.id === c.dataset.cid); $("kItem").value = ""; renderChar(); renderChars(); save(); };
      c.oncontextmenu = async (e) => { e.preventDefault(); const id = c.dataset.cid;
        try { S.favs = await api("/api/k2ed/favs", { kind: "character", id, on: !S.favs.characters.includes(id) }); renderChars(); } catch (er) { status(er.message, true); } };
    });
  }

  // ---------- outfits ----------
  const of = { cat: "" };
  async function renderOutfits() {
    const body = $("kTabBody");
    let d; try { d = await api(`/api/k2ed/outfits?char=${encodeURIComponent((S.char && S.char.id) || "")}`); } catch (e) { body.innerHTML = `<div style="color:var(--err);">${esc(e.message)}</div>`; return; }
    const lib = (d.library || []).filter((o) => (o.level ?? 0) <= 1 && (!of.cat || o.cat === of.cat));
    const cur = $("kItem").value;
    body.innerHTML = `<div style="font-size:12px; font-weight:700; margin-bottom:6px;">Đồ gốc của ${esc((S.char && S.char.id) || "(chưa chọn nhân vật)")}</div>
      <div style="display:flex; flex-wrap:wrap; gap:6px; margin-bottom:12px;">${(d.character || []).map((o) => `<button type="button" class="btn sm k-it" data-it="char:${esc(o.id)}" style="${cur === "char:" + o.id ? "border-color:#facc15; color:#fde68a;" : ""}" title="${esc((o.tags || []).join(", "))}">${esc(trK2(o.zh, o.id))}</button>`).join("") || `<span style="font-size:11px; color:var(--muted);">Không có</span>`}</div>
      <div class="row" style="gap:6px; margin-bottom:8px; align-items:center;"><b style="font-size:12px;">Thư viện đồ (chỉ SFW)</b>
        <select id="kOc" style="flex:1;"><option value="">Mọi nhóm</option>${(d.categories || []).map((c) => `<option value="${esc(c.id)}" ${c.id === of.cat ? "selected" : ""}>${esc(trK2(c.zh, c.id))}</option>`).join("")}</select></div>` +
      grid(lib.map((o) => card(`/api/anima/outfit-thumb/${encodeURIComponent(o.id)}`, esc(trK2(o.zh, (o.tags || [])[0] || o.id)), esc((o.tags || []).slice(0, 3).join(", ")), cur === "lib:" + o.id, `data-it="lib:${esc(o.id)}"`)).join(""));
    $("kOc").onchange = (e) => { of.cat = e.target.value; renderOutfits(); };
    body.querySelectorAll("[data-it]").forEach((b) => b.onclick = () => { $("kItem").value = $("kItem").value === b.dataset.it ? "" : b.dataset.it; save(); renderOutfits(); });
  }

  function showTab(t) {
    S.tab = t;
    document.querySelectorAll("#kTabs .tab").forEach((b) => b.classList.toggle("active", b.dataset.k === t));
    ({ motifs: renderMotifs, chars: renderChars, outfits: renderOutfits })[t]();
  }

  // ---------- actions ----------
  async function randomChar() {
    const mode = $("kCharRand").value;
    const qs = new URLSearchParams({ limit: 1, offset: 0 });
    if (mode === "fav") qs.set("work", "__fav__"); else if (mode === "work" && cf.work) qs.set("work", cf.work);
    const first = await api(`/api/k2ed/chars?${qs}`);
    if (!first.total) throw new Error("Không có nhân vật nào để random");
    qs.set("offset", Math.floor(Math.random() * first.total));
    const d = await api(`/api/k2ed/chars?${qs}`);
    S.char = d.items[0]; $("kItem").value = ""; renderChar(); save();
  }
  function randomMotif() {
    const mode = $("kMotifRand").value;
    let pool = mode === "pick" ? S.motifs.filter((m) => S.pick.has(m.id)) : mode === "filter" ? filteredMotifs() : mode === "fav" ? S.motifs.filter((m) => S.favs.motifs.includes(m.id)) : S.motifs;
    if (!pool.length) { if (mode === "pick") pool = filteredMotifs(); if (!pool.length) throw new Error("Không có mẫu đề nào để random"); }
    S.motif = pool[Math.floor(Math.random() * pool.length)]; renderMotif(); save();
    if (S.tab === "motifs") renderMotifs();
  }
  async function build() {
    if (!S.char || !S.motif) { status("Chọn nhân vật và mẫu đề trước", true); return; }
    status("Đang ghép...");
    const aspect = $("kAspect").value === "auto" ? (S.motif.ratio || "16:9") : $("kAspect").value;
    const qs = new URLSearchParams({ motif: S.motif.id, char: S.char.id, aspect, costume: $("kCostume").value, item: $("kItem").value.trim(), display: $("kDisplay").value.trim(),
      notext: $("kNoText").checked ? 1 : 0, lora: $("kLora").checked ? 1 : 0, hairlock: $("kHairLock").checked ? 1 : 0, mode: $("kTextMode").value });
    try {
      const d = await api(`/api/k2ed/build?${qs}`);
      S.last = d; $("kText").value = d.text || "";
      $("kStats").textContent = `${d.words} từ · ${d.paras} đoạn${(d.issues || []).length ? ` · ⚠ ${d.issues.length} cảnh báo` : " · tự kiểm OK"}`;
      $("kLog").textContent = (d.log || []).join("\n") + ((d.issues || []).length ? "\n\nCảnh báo:\n" + d.issues.map((x) => (typeof x === "string" ? x : JSON.stringify(x))).join("\n") : "") + ((d.outfit_tags || []).length ? `\n\nTag trang phục: ${d.outfit_tags.join(", ")}` : "");
      status(`Đã ghép: ${S.char.id} × ${S.motif.title}`); syncDrawAR();
    } catch (e) { status("Lỗi: " + e.message, true); }
  }
  let k2GalShowAll = false;
  const k2GalVisible = new Set();
  const k2Bulk = { active: false, selected: new Set(), lastIdx: -1, items: [] };

  function updateK2BulkUI() {
    const btn = $("k2GalBulkBtn");
    const bar = $("k2BulkBar");
    const cnt = $("k2BulkCount");
    const del = $("k2BulkDelBtn");
    const n = k2Bulk.selected.size;
    if (btn) {
      btn.style.background = k2Bulk.active ? "rgba(239,68,68,0.22)" : "";
      btn.textContent = k2Bulk.active ? `☑️ (${n})` : "☑️ Xóa";
    }
    if (bar) bar.classList.toggle("open", k2Bulk.active);
    if (cnt) cnt.textContent = `Đã chọn: ${n}/${k2Bulk.items.length}`;
    if (del) {
      del.disabled = n === 0;
      del.textContent = `🗑️ Xóa (${n})`;
    }
  }

  async function loadK2Gallery() {
    const gal = $("k2Gallery");
    if (!gal) return;
    try {
      const d = await api("/api/history?workspace=k2ed");
      const items = (d.items || []).slice(0, 40);
      k2Bulk.items = items;
      const validIds = new Set(items.map((x) => x.id));
      for (const id of Array.from(k2Bulk.selected)) {
        if (!validIds.has(id)) k2Bulk.selected.delete(id);
      }
      updateK2BulkUI();
      if (!items.length) {
        gal.innerHTML = `<div style="grid-column:1/-1; font-size:11.5px; color:var(--muted); text-align:center; padding:16px;">Chưa có ảnh nào.</div>`;
        return;
      }
      gal.innerHTML = "";
      items.forEach((item, idx) => {
        const isShown = k2GalShowAll || k2GalVisible.has(item.id);
        const isSel = k2Bulk.active && k2Bulk.selected.has(item.id);
        const cardEl = document.createElement("div");
        cardEl.className = "card" + (k2Bulk.active ? " select-mode" : "") + (isSel ? " is-selected" : "");
        cardEl.innerHTML = `
          <div class="card-img-wrap" style="cursor:pointer;">
            ${k2Bulk.active ? `<span class="card-sel-badge">${isSel ? "✓" : ""}</span>` : ""}
            <img src="/images/${encodeURIComponent(item.filename)}" loading="lazy" alt="${esc(item.style_label || "")}" />
            <span class="style-badge">${esc(item.style_label || item.style || "")}${item.is_4k ? " • 4K" : ""}</span>
          </div>
          <div class="card-body">
            <div class="meta-line">
              <span>${esc((item.aspect_ratio || "").split(" ")[0])} • ${esc(item.seed || "")}</span>
              <span>${item.elapsed_sec || 0}s</span>
            </div>
            <div class="card-actions">
              <button type="button" class="btn sm k2-gal-toggle">${isShown ? "Ẩn prompt" : "Hiện prompt"}</button>
              <button type="button" class="btn sm k2-gal-copy">Copy</button>
              <button type="button" class="btn sm k2-gal-use" style="border-color:#38bdf8; color:#7dd3fc;">🖼️ Dùng ảnh</button>
              <button type="button" class="btn sm k2-gal-4k" style="border-color:var(--ok); color:var(--ok);">⚡ 4K</button>
              <button type="button" class="btn sm k2-gal-folder" title="Mở thư mục chứa ảnh">📁</button>
              <button type="button" class="btn sm k2-gal-del" style="border-color:var(--err); color:var(--err);" title="Xóa ảnh">🗑️</button>
            </div>
            <div class="prompt-box ${isShown ? "" : "hidden"}">${esc(item.prompt || "(Không có prompt)")}</div>
          </div>
        `;
        cardEl.querySelector(".card-img-wrap").onclick = (e) => {
          if (k2Bulk.active) {
            if (e.shiftKey && k2Bulk.lastIdx >= 0) {
              const lo = Math.min(k2Bulk.lastIdx, idx);
              const hi = Math.max(k2Bulk.lastIdx, idx);
              for (let k = lo; k <= hi; k++) k2Bulk.selected.add(items[k].id);
            } else {
              if (k2Bulk.selected.has(item.id)) k2Bulk.selected.delete(item.id);
              else k2Bulk.selected.add(item.id);
            }
            k2Bulk.lastIdx = idx;
            loadK2Gallery();
            return;
          }
          window.openGalleryModal && window.openGalleryModal(item, items);
        };
        cardEl.querySelector(".k2-gal-toggle").onclick = () => {
          if (k2GalVisible.has(item.id)) k2GalVisible.delete(item.id);
          else k2GalVisible.add(item.id);
          loadK2Gallery();
        };
        cardEl.querySelector(".k2-gal-copy").onclick = async () => {
          await navigator.clipboard.writeText(item.prompt || "");
          status("Đã copy prompt");
        };
        cardEl.querySelector(".k2-gal-use").onclick = () => window.s2UseImage && window.s2UseImage(item);
        cardEl.querySelector(".k2-gal-4k").onclick = (e) => window.s2Upscale4k && window.s2Upscale4k(item, e.currentTarget);
        cardEl.querySelector(".k2-gal-folder").onclick = (e) => window.s2OpenFolder && window.s2OpenFolder(item, e.currentTarget);
        cardEl.querySelector(".k2-gal-del").onclick = () => window.s2DeleteImage && window.s2DeleteImage(item);
        gal.appendChild(cardEl);
      });
    } catch {}
  }
  window.loadK2Gallery = loadK2Gallery;

  async function draw() {
    const text = $("kText").value.trim(); if (!text) { status("Chưa có prompt", true); return; }
    const out = $("kDrawOut"), isPrivate = false;
    out.innerHTML = `<div style="font-size:12px; color:#4ade80;">✓ Đã gửi vào hàng đợi — xem tiến độ ở Danh sách Task.</div>`;
    try {
      const useHires = $("kHires") ? $("kHires").checked : true;
      await api("/api/studio2_generate", { workspace: "k2ed", style: $("kDrawStyle").value, prompt: text, aspect_ratio: $("kDrawAR").value, seed: Math.floor(Math.random() * 2 ** 31), use_ai_prompt: false, use_ref: false, hires: useHires ? undefined : false, private: isPrivate, negative_prompt: "" });
      if (window.pollJobs) window.pollJobs();
      setTimeout(() => { if (out) out.innerHTML = ""; }, 3500);
    } catch (e) { out.innerHTML = `<div style="color:var(--err); font-size:12px;">Lỗi: ${esc(e.message)}</div>`; }
  }

  async function init(force) {
    if (S.loaded && !force) return;
    const root = $("wsK2ed"); if (!root) return;
    root.innerHTML = HTML;
    status("Đang tải thư viện từ node K2 Editorial trong ComfyUI...");
    try {
      const [man, favs, pick, s2, ch] = await Promise.all([api("/api/k2ed/manifest"), api("/api/k2ed/favs"), api("/api/k2ed/pick"), api("/api/studio2_config"), api("/api/k2ed/chars?limit=1")]);
      S.man = man; S.motifs = man.motifs || []; S.favs = favs; S.pick = new Set(pick.motif || []); S.s2Styles = s2.styles || []; S.works = ch.works || [];
      fill($("kAspect"), [["auto", "Theo mẫu đề"]].concat((man.aspects || []).map((a) => [a, a])), "auto");
      fill($("kCostume"), [["auto", trK2(man.auto, "Tự động")], ["keep", trK2(man.keep, "Giữ nguyên")]].concat((man.costume_templates || []).map((t) => [t.id, trK2(t.zh, t.id)])), "auto");
      translateK2Zh([
        ...(man.series || []).map((x) => x.zh),
        ...(man.genres || []).map((x) => x.zh),
        ...(man.tags || []).map((x) => x.zh),
        ...(man.costume_templates || []).map((t) => t.zh),
      ]).then(() => {
        fill($("kCostume"), [["auto", trK2(man.auto, "Tự động")], ["keep", trK2(man.keep, "Giữ nguyên")]].concat((man.costume_templates || []).map((t) => [t.id, trK2(t.zh, t.id)])), $("kCostume").value);
        if (S.tab === "motifs") renderMotifs();
      });
      const krea = S.s2Styles.filter((s) => !s.arch || s.arch === ""), rest = S.s2Styles.filter((s) => s.arch);
      fill($("kDrawStyle"), krea.map((s) => [s.key, "[Krea 2] " + s.label]).concat(rest.map((s) => [s.key, `[${s.arch === "anima" ? "Anima" : s.arch === "sdxl" ? "SDXL" : s.arch}] ${s.label}`])), "k2_chalk");
      fill($("kDrawAR"), (s2.aspect_ratios || []).map((a) => [a, a]), "16:9 (Widescreen)");
      const st = JSON.parse(localStorage.getItem(LS_KEY) || "null");
      if (st) {
        S.char = st.char || null; S.motif = S.motifs.find((m) => m.id === st.motif) || null;
        [["kAspect", st.aspect], ["kCostume", st.costume], ["kItem", st.item], ["kDisplay", st.display], ["kTextMode", st.mode], ["kDrawStyle", st.style]].forEach(([id, v]) => { if (v !== undefined && v !== null) $(id).value = v; });
        $("kNoText").checked = !!st.notext; $("kHairLock").checked = !!st.hair; $("kLora").checked = !!st.lora;
      }
    } catch (e) { status("Không tải được node K2 Editorial: " + e.message + " — ComfyUI đã chạy và đã cài node chưa?", true); return; }
    renderChar(); renderMotif();
    root.querySelectorAll("aside input, aside select").forEach((x) => x.addEventListener("change", save));
    $("kDrawStyle").addEventListener("change", save);
    $("kAspect").addEventListener("change", syncDrawAR);
    $("kItemClr").onclick = () => { $("kItem").value = ""; save(); if (S.tab === "outfits") renderOutfits(); };
    $("kCharRandBtn").onclick = async () => { try { await randomChar(); } catch (e) { status(e.message, true); } };
    $("kMotifRandBtn").onclick = () => { try { randomMotif(); } catch (e) { status(e.message, true); } };
    $("kBuild").onclick = build;
    $("kBoth").onclick = async () => { try { await randomChar(); randomMotif(); await build(); } catch (e) { status(e.message, true); } };
    $("kCopy").onclick = () => { navigator.clipboard.writeText($("kText").value); status("Đã copy prompt"); };
    $("kLogBtn").onclick = () => { const l = $("kLog"); l.style.display = l.style.display === "none" ? "block" : "none"; };
    $("kDraw").onclick = draw;
    if ($("k2GalBulkBtn")) {
      $("k2GalBulkBtn").onclick = () => {
        k2Bulk.active = !k2Bulk.active;
        if (!k2Bulk.active) { k2Bulk.selected.clear(); k2Bulk.lastIdx = -1; }
        loadK2Gallery();
      };
    }
    if ($("k2BulkCancelBtn")) {
      $("k2BulkCancelBtn").onclick = () => {
        k2Bulk.active = false;
        k2Bulk.selected.clear();
        k2Bulk.lastIdx = -1;
        loadK2Gallery();
      };
    }
    if ($("k2BulkAllBtn")) {
      $("k2BulkAllBtn").onclick = () => {
        k2Bulk.items.forEach((it) => k2Bulk.selected.add(it.id));
        loadK2Gallery();
      };
    }
    if ($("k2BulkNoneBtn")) {
      $("k2BulkNoneBtn").onclick = () => {
        k2Bulk.selected.clear();
        k2Bulk.lastIdx = -1;
        loadK2Gallery();
      };
    }
    if ($("k2BulkDelBtn")) {
      $("k2BulkDelBtn").onclick = async () => {
        const toDel = k2Bulk.items.filter((it) => k2Bulk.selected.has(it.id));
        if (!toDel.length) return;
        if (!confirm(`Bạn có chắc muốn xóa ${toDel.length} ảnh đã chọn không?`)) return;
        const delBtn = $("k2BulkDelBtn");
        delBtn.disabled = true;
        delBtn.textContent = `Đang xóa ${toDel.length}...`;
        for (let i = 0; i < toDel.length; i += 8) {
          await Promise.all(toDel.slice(i, i + 8).map((it) =>
            fetch("/api/delete_image", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ id: it.id, filename: it.filename }),
            })
          ));
        }
        k2Bulk.selected.clear();
        k2Bulk.lastIdx = -1;
        k2Bulk.active = false;
        await loadK2Gallery();
      };
    }
    if ($("k2GalRefresh")) $("k2GalRefresh").onclick = loadK2Gallery;
    if ($("k2GalToggleAll")) {
      $("k2GalToggleAll").onclick = () => {
        k2GalShowAll = !k2GalShowAll;
        $("k2GalToggleAll").textContent = k2GalShowAll ? "Ẩn hết" : "Prompt";
        loadK2Gallery();
      };
    }
    loadK2Gallery();
    document.querySelectorAll("#kTabs .tab").forEach((b) => b.onclick = () => showTab(b.dataset.k));
    showTab("motifs");
    status(`Sẵn sàng · ${S.motifs.length} mẫu đề · ${(S.man.anima_status || {}).chars || "?"} nhân vật`);
    S.loaded = true;
  }
  window.k2edInit = init;
})();

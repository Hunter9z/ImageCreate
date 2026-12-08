/* Anima Wardrobe V6 workspace — front-end for the ComfyUI node "Comfyui-Anima-Wardrobe-V6"
   This file is a client written for this app; it contains no code from the node.
   The node itself is (c) 2026 灵冻不冻 (lingdongbudong) under PolyForm Strict 1.0.0 (personal non-commercial use only);
   users must install it themselves from the link below and follow its licence.
   https://github.com/lingdongbudong/Comfyui-Anima-Wardrobe-V6
   All prompt logic runs inside the node; this file only drives it through /api/anima/* (proxied to ComfyUI). */
(function () {
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const api = async (path, body) => {
    const r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(d.error || `HTTP ${r.status}`);
    return d;
  };

  const LEVEL_VI = { sfw: "An toàn", suggestive: "Gợi cảm", explicit: "Người lớn", hardcore: "Người lớn mạnh", extreme: "Cực đoan", any: "Bất kỳ mức nào" };
  const CHOICE_VI = {
    "自动": "Tự động", "不指定": "Không chỉ định", "平胸": "Ngực phẳng", "小胸": "Ngực nhỏ", "中等": "Vừa", "大胸": "Lớn", "巨乳": "Rất lớn", "爆乳": "Cực lớn",
    "随机": "Ngẫu nhiên", "不限": "Không giới hạn", "无": "Không có", "角色标签发型": "Theo kiểu tóc gốc của nhân vật",
    "学院": "Học đường", "职场": "Công sở", "传统": "Truyền thống", "运动": "Thể thao", "日常": "Thường ngày",
    "居家": "Ở nhà", "夜店": "Bar / Hộp đêm", "奇幻": "Giả tưởng", "泳装": "Đồ bơi", "哥特": "Gothic",
    "洛丽塔": "Lolita", "朋克": "Punk", "战术风": "Chiến thuật (Tactical)", "暗黑少女": "Dark Girl", "辣妹": "Gyaru", "女仆": "Hầu gái",
    "及腰超长发｜very long hair": "Siêu dài quá eo (very long hair)",
    "齐腰长发｜long hair": "Dài ngang eo (long hair)",
    "锁骨中长发｜medium hair": "Trung bình ngang xương quai xanh (medium hair)",
    "肩部长度｜shoulder-length hair": "Ngang vai (shoulder-length hair)",
    "齐颈短发｜short hair": "Ngắn ngang cổ (short hair)",
    "波波头｜bob cut": "Tóc Bob (bob cut)",
    "超短发｜pixie cut": "Tóc tém ngắn (pixie cut)",
    "低马尾｜low ponytail": "Buộc đuôi ngựa thấp",
    "高马尾｜high ponytail": "Buộc đuôi ngựa cao",
    "侧马尾｜side ponytail": "Buộc lệch một bên",
    "双马尾｜twintails": "Hai bím / hai đuôi (twintails)",
    "丸子头｜hair bun": "Búi tròn",
    "双丸子头｜double bun": "Búi hai bên",
    "单编发｜braid": "Tết bím đơn",
    "麻花辫｜twin braids": "Tết hai bím",
    "公主编｜french braid": "Tết kiểu Pháp / Công chúa",
    "半扎发｜half updo": "Buộc nửa đầu",
    "公主切｜hime cut": "Tóc Hime (cắt mai vuông)",
    "不对称剪裁｜asymmetrical hair": "Cắt bất đối xứng",
    "低双辫｜low twin braids": "Hai bím thấp",
    "直发顺滑｜straight hair": "Thẳng mượt",
    "自然微卷｜wavy hair": "Gợn sóng nhẹ tự nhiên",
    "大波浪｜curly hair": "Xoăn sóng lớn",
    "羊毛卷｜drill hair": "Xoăn lọn ống",
    "蓬松凌乱｜messy hair": "Bồng bềnh rối nhẹ",
    "发夹｜hairclip": "Kẹp tóc",
    "发带｜hairband": "Băng đô vải",
    "蝴蝶结｜hair bow": "Nơ cài tóc",
    "花朵发饰｜flower in hair": "Hoa cài tóc",
    "珍珠发饰｜pearl hair ornament": "Phụ kiện ngọc trai",
    "兽耳｜animal ears": "Tai thú",
    "兔耳｜rabbit ears": "Tai thỏ",
    "缎带发饰｜hair ribbon": "Ruy-băng buộc tóc",
    "头花｜hair flower": "Hoa cài đầu",
    "头箍｜headband": "Bờm tóc",
    "女仆头饰｜maid headdress": "Mũ cài hầu gái",
    "皮肤": "Da", "天气与水": "Thời tiết & Nước", "头发": "Tóc", "衣物与体液": "Trang phục & Chất lỏng", "光效": "Hiệu ứng ánh sáng",
    "① 数量与身份": "1. Số lượng & Danh tính", "② 头发": "2. Kiểu tóc", "③ 五官与表情": "3. Ngũ quan & Biểu cảm",
    "④ 身材与肤质": "4. Dáng người & Da", "⑤ 妆容与细节": "5. Trang điểm & Chi tiết", "⑥ 服装（SFW）": "6. Trang phục (SFW)",
    "⑦ 服装（NSFW）": "7. Trang phục (NSFW)", "⑧ 姿势与动作": "8. Tư thế & Hành động", "⑨ 场景与环境": "9. Bối cảnh & Môi trường",
    "⑩ 镜头与光影": "10. Góc máy & Ánh sáng", "⑪ 画风与质量": "11. Phong cách & Chất lượng",
    "短发": "Tóc ngắn", "中长发": "Tóc vừa", "长发": "Tóc dài", "超长发": "Tóc siêu dài",
    "披发": "Xõa tự nhiên", "单马尾": "Đuôi ngựa đơn", "双马尾": "Hai bím / hai đuôi", "丸子头": "Búi tròn", "编发": "Tết bím",
    "直发": "Tóc thẳng", "微卷": "Xoăn nhẹ", "大波浪": "Sóng lớn", "蓬松": "Bồng bềnh",
    "发卡": "Kẹp tóc", "蝴蝶结": "Nơ", "发带": "Băng đô", "发簪": "Trâm cài", "皇冠": "Vương miện",
    "日常休闲": "Thường ngày", "校园制服": "Đồng phục học sinh", "礼服晚装": "Váy dạ hội", "古风汉服": "Cổ trang / Hán phục",
    "和风浴衣": "Kimono / Yukata", "女仆装": "Đồ hầu gái", "科幻机能": "Sci-Fi / Techwear", "哥特萝莉": "Gothic Lolita",
    "运动服": "Đồ thể thao", "泳装": "Đồ bơi", "职场OL": "Công sở", "奇幻魔法": "Giả tưởng / Ma pháp",
  };
  const hasZh = (s) => /[\u4e00-\u9fff]/.test(String(s || ""));
  const ZH_CACHE_KEY = "anima_zh_vi_cache_v1";
  let zhCache = {};
  try { zhCache = JSON.parse(localStorage.getItem(ZH_CACHE_KEY) || "{}"); } catch {}
  const vi = (s) => {
    const k = String(s || "").trim();
    if (!k) return "";
    if (CHOICE_VI[k]) return CHOICE_VI[k];
    if (zhCache[k]) return zhCache[k];
    return k;
  };
  async function translateDynamicZh(items) {
    const uniq = [...new Set((items || []).map((x) => String(x || "").trim()).filter((x) => x && hasZh(x) && !CHOICE_VI[x] && !zhCache[x]))];
    if (!uniq.length) return;
    try {
      const joined = uniq.slice(0, 60).join("\n");
      const d = await api("/api/translate_vi", { text: "Dịch từng dòng sau từ tiếng Trung sang tiếng Việt ngắn gọn, giữ nguyên số dòng:\n" + joined });
      const lines = String(d.translation || "").split(/\r?\n/).map((x) => x.trim());
      uniq.slice(0, 60).forEach((orig, i) => { if (lines[i]) zhCache[orig] = lines[i]; });
      try { localStorage.setItem(ZH_CACHE_KEY, JSON.stringify(zhCache)); } catch {}
    } catch {}
  }
  const QUALITY = { anim: "masterpiece, high score, great score, absurdres, ", yume: "masterpiece, best quality, " };
  const LS_KEY = "anima_ws_state_v1";

  const S = {
    loaded: false, opts: {}, rollOpts: {}, chars: [], works: [], scenes: [], sceneGroups: [], sceneLevels: [],
    outfits: [], outfitCats: [], library: {}, favChars: new Set(), favScenes: new Set(), favWorks: new Set(), presets: [],
    selRoles: [], selScenes: new Set(), tab: "chars", last: null, s2Styles: [], aspect: [],
  };

  const HTML = `
  <aside class="panel" style="max-height:calc(100vh - 120px); overflow:auto;">
    <div style="font-size:14px; font-weight:800; margin-bottom:4px; color:#f9a8d4;">👗 Anima Wardrobe V6</div>
    <div style="font-size:10px; color:var(--muted); margin-bottom:10px;">Bộ sinh prompt của lingdongbudong · chỉ dùng cá nhân, phi thương mại · <a href="https://github.com/lingdongbudong/Comfyui-Anima-Wardrobe-V6" target="_blank" rel="noopener" style="color:#93c5fd;">nguồn</a></div>
    <div id="anStatus" style="font-size:11px; color:var(--muted); margin-bottom:8px;"></div>

    <div class="row" style="gap:6px;">
      <div class="field" style="flex:1;"><label>Seed (-1 = ngẫu nhiên)</label><input type="number" id="anSeed" value="-1" /></div>
      <div class="field" style="flex:1;"><label>Số tag tối đa</label><select id="anTagCap"></select></div>
    </div>
    <div class="field"><label>Xác suất mỗi trường (base_prob): <b id="anProbVal"></b></label><input type="range" id="anProb" min="0" max="1" step="0.05" /></div>

    <div style="font-size:12px; font-weight:700; color:#ddd6fe; margin:10px 0 6px;">🧍 Nhân vật</div>
    <label class="toggle-row"><span>Có chọn nhân vật (role_pick)</span><input type="checkbox" id="anRolePick" checked /></label>
    <div class="field"><label>Nhân vật đã chọn (bấm ở tab Nhân vật, hoặc gõ tay, cách nhau bằng |)</label><input type="text" id="anSelRoles" placeholder="trống = ngẫu nhiên" /></div>
    <div class="field"><label>Chỉ random trong các tác phẩm (role_works, cách nhau |)</label><input type="text" id="anRoleWorks" placeholder="vd: genshin impact|vocaloid" /></div>
    <div class="row" style="justify-content:space-between; align-items:center; margin:6px 0 4px;">
      <span style="font-size:11px; color:var(--muted);">Tùy chọn ngoại hình &amp; kiểu tóc</span>
      <button type="button" class="btn sm" id="anCharAdvToggleBtn" style="padding:2px 8px; font-size:10.5px;">🔼 Thu gọn</button>
    </div>
    <div id="anCharAdvWrap">
      <label class="toggle-row"><span>Chỉ random trong nhân vật yêu thích</span><input type="checkbox" id="anFavOnly" /></label>
      <label class="toggle-row"><span>Ngoại hình theo nhân vật (appearance_follow)</span><input type="checkbox" id="anAppear" checked /></label>
      <label class="toggle-row"><span>Kiểu tóc theo nhân vật (hair_follow)</span><input type="checkbox" id="anHairFollow" checked /></label>
      <label class="toggle-row"><span>Tự thêm người thứ 2 cùng tác phẩm (duo_role_fill)</span><input type="checkbox" id="anDuo" checked /></label>
      <div class="field"><label>Cỡ ngực (breast_size)</label><select id="anBreast"></select></div>
      <div class="row" style="gap:6px;">
        <div class="field" style="flex:1;"><label>Độ dài tóc</label><select id="anHairLen"></select></div>
        <div class="field" style="flex:1;"><label>Buộc tóc</label><select id="anHairTie"></select></div>
      </div>
      <div class="row" style="gap:6px;">
        <div class="field" style="flex:1;"><label>Độ xoăn</label><select id="anHairCurl"></select></div>
        <div class="field" style="flex:1;"><label>Phụ kiện tóc</label><select id="anHairAcc"></select></div>
      </div>
    </div>

    <div style="margin-top:10px; padding:8px; background:rgba(56,189,248,0.08); border:1px solid rgba(56,189,248,0.35); border-radius:8px;">
      <label class="toggle-row" style="margin:0 0 6px 0;">
        <span style="font-weight:700; color:#7dd3fc;">📌 Dùng Prompt sẵn có (bỏ thư viện)</span>
        <input type="checkbox" id="anUseCustomTpl" />
      </label>
      <textarea id="anCustomTpl" rows="3" style="width:100%; font-size:11.5px;" placeholder="Dán prompt sẵn có tại đây... (dùng {char} để đặt vị trí nhân vật, hoặc để trống {char} sẽ tự ghép nhân vật ở đầu)"></textarea>
      <div style="font-size:10px; color:var(--muted); margin-top:4px;">Khi tick: 🎲 Sinh prompt / 🚀 Vẽ nhiều ảnh sẽ ghép nhân vật đã chọn (hoặc random) vào prompt này, không lấy tag từ thư viện.</div>
    </div>

    <div style="font-size:12px; font-weight:700; color:#ddd6fe; margin:10px 0 6px;">👚 Trang phục &amp; cảnh</div>
    <div class="field"><label>Phong cách trang phục (outfit_style)</label><select id="anOutfitStyle"></select></div>
    <div id="anOutfitActive" style="font-size:11px; color:var(--muted); margin-bottom:6px;"></div>
    <label class="toggle-row"><span>Random cảnh từ cả thư viện (scene_pick)</span><input type="checkbox" id="anScenePick" /></label>
    <div class="field"><label>Cảnh đã chọn → mỗi lần random 1 cảnh trong nhóm</label><div id="anSelScenesBox" style="font-size:11px; color:var(--muted);">Chưa chọn (tab Cảnh)</div></div>

    <details style="margin-top:8px;"><summary style="cursor:pointer; font-size:12px; font-weight:700; color:#ddd6fe;">⚙️ Nâng cao</summary>
      <div class="field" style="margin-top:6px;"><label>Tắt các đoạn (disabled_sections)</label><div id="anSections" style="display:flex; flex-direction:column; gap:2px; font-size:11px;"></div></div>
      <div class="field"><label>Khoá trường (lock_fields, id cách nhau dấu phẩy)</label><input type="text" id="anLocks" /></div>
      <label class="toggle-row"><span>Lọc tag da ướt/bóng (dry_skin_filter)</span><input type="checkbox" id="anDry" /></label>
      <div class="field"><label>Nhóm lọc da</label><div id="anDryGroups" style="display:flex; flex-wrap:wrap; gap:6px; font-size:11px;"></div></div>
      <div class="field"><label>Thêm vào cuối prompt (extra_body)</label><textarea id="anExtra" rows="2"></textarea></div>
      <div class="field"><label>Trọng số (weights_json)</label><textarea id="anWeights" rows="2" placeholder='{"sections":{},"fields":{},"options":{}}'></textarea></div>
    </details>

    <div class="row" style="gap:6px; margin-top:10px;">
      <button type="button" class="btn" id="anRoll" style="flex:1; border-color:#f472b6; color:#f9a8d4;">🎲 Sinh prompt</button>
      <button type="button" class="btn sm" id="anReseed" title="Seed mới">🔁</button>
    </div>
    <div class="row" style="gap:6px; margin-top:6px;">
      <select id="anPresetSel" style="flex:1; min-width:0;"></select>
      <button type="button" class="btn sm" id="anPresetLoad">Nạp</button>
      <button type="button" class="btn sm" id="anPresetSave">Lưu</button>
      <button type="button" class="btn sm" id="anPresetDel" style="color:var(--err);">✕</button>
    </div>
  </aside>
  <main class="panel" style="display:flex; flex-direction:column; gap:10px; max-height:calc(100vh - 120px); overflow:auto;">
    <div style="background:var(--card); border:1px solid var(--border); border-radius:10px; padding:10px;">
      <div class="row" style="justify-content:space-between; align-items:center;">
        <b style="font-size:13px;">📝 Prompt</b>
        <span id="anLevelOut" style="font-size:11px; color:#f9a8d4;"></span>
      </div>
      <textarea id="anText" rows="5" style="width:100%; margin-top:6px; font-size:12px;" placeholder="Bấm 🎲 Sinh prompt, hoặc dán prompt của bạn để kiểm tra"></textarea>
      <div id="anAdvBox" style="margin-top:8px; background:rgba(15,23,42,0.55); border:1px solid rgba(167,139,250,0.38); border-radius:9px; padding:8px;">
        <div class="row" style="justify-content:space-between; align-items:center; gap:6px; flex-wrap:wrap; margin-bottom:6px;">
          <span style="font-size:12px; font-weight:800; color:#ddd6fe;">🧩 Cấu trúc Prompt 7 dòng (EN + VI)</span>
          <div class="row" style="gap:6px; flex:0 0 auto;">
            <button type="button" class="btn sm" id="anSplitBtn" style="border-color:#38bdf8; color:#7dd3fc;">🌐 Chia 7 dòng &amp; Dịch TV</button>
            <button type="button" class="btn sm" id="anTransAllBtn" style="border-color:#a78bfa; color:#ddd6fe;">✓ Dịch hết TV → EN</button>
            <button type="button" class="btn sm" id="anAdvToggleBtn" title="Thu gọn / mở rộng bảng 7 dòng">🔽 Mở rộng</button>
          </div>
        </div>
        <div id="anAdvRows" style="display:none; flex-direction:column; gap:6px;"></div>
      </div>
      <div class="row" style="gap:6px; flex-wrap:wrap; margin-top:6px;">
        <button type="button" class="btn sm" id="anCopy">📋 Copy</button>
        <button type="button" class="btn sm" id="anCheck">🩺 Kiểm tra &amp; sửa</button>
        <button type="button" class="btn sm" id="anGrade">📏 Chấm mức</button>
        <label style="font-size:11px; display:flex; align-items:center; gap:4px;"><input type="checkbox" id="anAutoFix" checked /> tự sửa</label>
      </div>
      <div class="row" style="gap:6px; flex-wrap:wrap; margin-top:8px; align-items:center;">
        <select id="anDrawStyle" style="flex:1; min-width:140px;"></select>
        <select id="anDrawAR" style="flex:1; min-width:140px;"></select>
        <label style="font-size:11px; display:flex; align-items:center; gap:4px;"><input type="checkbox" id="anQuality" checked /> tag chất lượng</label>
        <label style="font-size:11px; display:flex; align-items:center; gap:4px; color:#ddd6fe;" title="Phóng to ×1.5 nét cao cho Krea 2 &amp; Anima"><input type="checkbox" id="anHires" checked style="width:auto; margin:0;" /> 🔎 Hires ×1.5</label>
        <button type="button" class="btn sm" id="anDraw" style="border-color:var(--accent); color:#93c5fd;">🖌️ Vẽ ảnh</button>
        <input type="number" id="anDrawCount" min="1" max="20" value="3" title="Số lượng ảnh cần vẽ" style="width:52px; padding:4px 6px; font-size:11.5px; text-align:center;" />
        <button type="button" class="btn sm" id="anDrawMulti" style="border-color:#10b981; color:#6ee7b7; font-weight:700;">🚀 Vẽ nhiều ảnh</button>
      </div>
      <div id="anDrawOut" style="margin-top:8px;"></div>
    </div>
    <div class="tabs" id="anTabs" style="flex-wrap:wrap;">
      <button type="button" class="tab active" data-an="chars">🧍 Nhân vật</button>
      <button type="button" class="tab" data-an="outfits">👚 Trang phục</button>
      <button type="button" class="tab" data-an="scenes">🏙 Cảnh</button>
      <button type="button" class="tab" data-an="report">📊 Báo cáo</button>
    </div>
    <div id="anTabBody"></div>
  </main>
  <aside class="panel" id="anGalleryPane" style="max-height:calc(100vh - 120px); overflow:auto; display:flex; flex-direction:column; gap:8px; min-width:0;">
    <div class="row" style="justify-content:space-between; align-items:center; gap:4px; flex-wrap:wrap;">
      <b style="font-size:13px; color:#f9a8d4;">🖼️ Thư viện ảnh</b>
      <div class="row" style="gap:4px; flex:0 0 auto;">
        <button type="button" class="btn sm" id="anGalBulkBtn" style="border-color:rgba(239,68,68,0.55); color:#fca5a5;" title="Chọn nhiều ảnh để xóa cùng lúc">☑️ Xóa</button>
        <button type="button" class="btn sm" id="anGalToggleAll" title="Hiện/ẩn toàn bộ prompt">Prompt</button>
        <button type="button" class="btn sm" id="anGalRefresh" title="Làm mới">↻</button>
      </div>
    </div>
    <div class="bulk-del-bar" id="anBulkBar" style="margin-bottom:0; padding:6px 8px;">
      <span id="anBulkCount" style="font-weight:700; color:#fecaca; font-size:11px;">Đã chọn: 0</span>
      <div class="row" style="gap:4px; flex:0 0 auto;">
        <button type="button" class="btn sm" id="anBulkAllBtn" style="padding:2px 6px; font-size:11px;">Tất cả</button>
        <button type="button" class="btn sm" id="anBulkNoneBtn" style="padding:2px 6px; font-size:11px;">Bỏ</button>
        <button type="button" class="btn sm" id="anBulkDelBtn" style="background:#dc2626; border-color:#ef4444; color:#fff; padding:2px 7px; font-size:11px;" disabled>🗑️ Xóa (0)</button>
        <button type="button" class="btn sm" id="anBulkCancelBtn" style="padding:2px 6px; font-size:11px;">✕</button>
      </div>
    </div>
    <div id="anGallery" class="gallery" style="grid-template-columns:repeat(2, minmax(0, 1fr)); gap:10px;"></div>
  </aside>`;

  function fill(sel, items, val) {
    sel.innerHTML = "";
    items.forEach(([v, t]) => { const o = document.createElement("option"); o.value = v; o.textContent = t; sel.appendChild(o); });
    if (val !== undefined && items.some(([v]) => v === val)) sel.value = val;
  }
  const status = (t, err) => { const e = $("anStatus"); if (e) { e.textContent = t || ""; e.style.color = err ? "var(--err)" : "var(--muted)"; } };

  function collect() {
    const disabled = [...document.querySelectorAll("#anSections input:checked")].map((c) => c.value).join(",");
    const dryGroups = [...document.querySelectorAll("#anDryGroups input:checked")].map((c) => c.value).join(",");
    const seed = parseInt($("anSeed").value, 10);
    return {
      nsfw_level: "sfw", seed: Number.isFinite(seed) && seed >= 0 ? seed : null,
      tag_cap: $("anTagCap").value, base_prob: parseFloat($("anProb").value),
      disabled_sections: disabled, lock_fields: $("anLocks").value.trim(), weights_json: $("anWeights").value.trim(),
      extra_body: $("anExtra").value, appearance_follow: $("anAppear").checked, selected_roles: $("anSelRoles").value.trim(),
      role_works: $("anRoleWorks").value.trim(), breast_size: $("anBreast").value, outfit_style: $("anOutfitStyle").value,
      role_fav_only: $("anFavOnly").checked, hair_follow: $("anHairFollow").checked,
      hair_len_pick: $("anHairLen").value, hair_tie_pick: $("anHairTie").value, hair_curl_pick: $("anHairCurl").value, hair_acc_pick: $("anHairAcc").value,
      role_pick: $("anRolePick").checked, scene_pick: $("anScenePick").checked,
      dry_skin_filter: $("anDry").checked, dry_skin_groups: dryGroups, duo_role_fill: $("anDuo").checked,
      pick_pool_mode: S.selScenes.size ? "pose" : "", pick_pool_ids: [...S.selScenes].join(","),
      use_custom_tpl: Boolean($("anUseCustomTpl") && $("anUseCustomTpl").checked),
      custom_tpl: ($("anCustomTpl") && $("anCustomTpl").value) || "",
      char_adv_collapsed: Boolean($("anCharAdvWrap") && $("anCharAdvWrap").style.display === "none"),
    };
  }
  function apply(d) {
    if (!d) return;
    const set = (id, v) => { if (v !== undefined && v !== null && $(id)) $(id).value = v; };
    const chk = (id, v) => { if (v !== undefined && $(id)) $(id).checked = !!v; };
    set("anSeed", d.seed ?? -1); set("anTagCap", d.tag_cap); set("anProb", d.base_prob);
    set("anLocks", d.lock_fields); set("anWeights", d.weights_json); set("anExtra", d.extra_body); set("anSelRoles", d.selected_roles);
    set("anRoleWorks", d.role_works); set("anBreast", d.breast_size); set("anOutfitStyle", d.outfit_style);
    set("anHairLen", d.hair_len_pick); set("anHairTie", d.hair_tie_pick); set("anHairCurl", d.hair_curl_pick); set("anHairAcc", d.hair_acc_pick);
    chk("anAppear", d.appearance_follow); chk("anFavOnly", d.role_fav_only); chk("anHairFollow", d.hair_follow); chk("anRolePick", d.role_pick);
    chk("anScenePick", d.scene_pick); chk("anDry", d.dry_skin_filter); chk("anDuo", d.duo_role_fill);
    const dis = new Set(String(d.disabled_sections || "").split(",").filter(Boolean));
    document.querySelectorAll("#anSections input").forEach((c) => { c.checked = dis.has(c.value); });
    const dg = new Set(String(d.dry_skin_groups || "").split(",").filter(Boolean));
    document.querySelectorAll("#anDryGroups input").forEach((c) => { c.checked = dg.has(c.value); });
    S.selScenes = new Set(String(d.pick_pool_ids || "").split(",").filter(Boolean));
    chk("anUseCustomTpl", d.use_custom_tpl);
    set("anCustomTpl", d.custom_tpl);
    if (d.char_adv_collapsed && $("anCharAdvWrap")) {
      $("anCharAdvWrap").style.display = "none";
      if ($("anCharAdvToggleBtn")) $("anCharAdvToggleBtn").textContent = "🔽 Mở rộng";
    }
    syncRoles(); renderSelScenes(); $("anProbVal").textContent = $("anProb").value; levelDesc();
  }
  const save = () => { try { localStorage.setItem(LS_KEY, JSON.stringify(collect())); } catch (e) {} };

  function updateThemeBadge() {
    if (!$("anThemeCharBadge")) return;
    const lvKey = "sfw";
    const lvLabel = LEVEL_VI[lvKey] || lvKey;
    const charTxt = S.selRoles.length ? S.selRoles.join(" | ") : "Chưa chọn (AI tự do)";
    $("anThemeCharBadge").textContent = `Nhân vật: ${charTxt} · Mức: ${lvLabel}`;
  }
  function levelDesc() {
    updateThemeBadge();
  }
  function syncRoles() {
    S.selRoles = $("anSelRoles").value.split("|").map((x) => x.trim()).filter(Boolean);
    updateThemeBadge();
    if (S.tab === "chars") renderChars();
  }
  function renderSelScenes() {
    const box = $("anSelScenesBox");
    if (!box) return;
    if (!S.selScenes.size) { box.textContent = "Chưa chọn (tab Cảnh)"; return; }
    box.innerHTML = [...S.selScenes].map((id) => {
      const sc = S.scenes.find((s) => s.id === id);
      return `<span class="pill" style="margin:2px; display:inline-block;">${esc(sc ? sc.zh : id)} <a href="#" data-unsc="${esc(id)}" style="color:var(--err);">✕</a></span>`;
    }).join("") + ` <a href="#" id="anClrSc" style="color:var(--err); font-size:11px;">bỏ hết</a>`;
    box.querySelectorAll("[data-unsc]").forEach((a) => a.onclick = (e) => { e.preventDefault(); S.selScenes.delete(a.dataset.unsc); renderSelScenes(); if (S.tab === "scenes") renderScenes(); save(); });
    $("anClrSc").onclick = (e) => { e.preventDefault(); S.selScenes.clear(); renderSelScenes(); if (S.tab === "scenes") renderScenes(); save(); };
  }

  // ---------- tabs ----------
  const pageState = { chars: { q: "", work: "", fav: false, n: 120 }, outfits: { cat: "" }, scenes: { q: "", group: "", level: "", fav: false, n: 120 } };
  function card(img, title, sub, selected, extra) {
    return `<div class="an-card" ${extra || ""} style="cursor:pointer; background:var(--card); border:2px solid ${selected ? "#f472b6" : "var(--border)"}; border-radius:9px; padding:5px; display:flex; flex-direction:column; gap:3px;">
      <div style="aspect-ratio:3/4; background:#1f2937; border-radius:6px; overflow:hidden; display:flex; align-items:center; justify-content:center; font-size:22px; color:#6b7280;">${img ? `<img src="${img}" loading="lazy" style="width:100%; height:100%; object-fit:cover;" onerror="this.replaceWith(document.createTextNode('·'))" />` : "·"}</div>
      <div style="font-size:11px; font-weight:700; line-height:1.2;">${title}</div><div style="font-size:10px; color:var(--muted); line-height:1.2;">${sub}</div></div>`;
  }
  const grid = (inner) => `<div style="display:grid; grid-template-columns:repeat(auto-fill,minmax(120px,1fr)); gap:8px;">${inner}</div>`;

  function renderChars() {
    const st = pageState.chars, body = $("anTabBody");
    const q = st.q.toLowerCase();
    const sel = new Set(S.selRoles);
    let list = S.chars.filter((c) => (!st.work || c.work_id === st.work) && (!st.fav || S.favChars.has(c.tag)) &&
      (!q || c.name.toLowerCase().includes(q) || (c.zh || "").includes(st.q) || (c.work || "").toLowerCase().includes(q) || c.tag.includes(q)));
    const total = list.length; list = list.slice(0, st.n);
    body.innerHTML = `<div class="row" style="gap:6px; margin-bottom:8px; flex-wrap:wrap;">
        <input type="text" id="anCq" placeholder="Tìm tên / tên Trung / tác phẩm..." value="${esc(st.q)}" style="flex:2; min-width:160px;" />
        <select id="anCw" style="flex:1; min-width:140px;"><option value="">Mọi tác phẩm (${S.works.length})</option>${S.works.map((w) => `<option value="${esc(w.id)}" ${w.id === st.work ? "selected" : ""}>${S.favWorks.has(w.id) ? "★ " : ""}${esc(w.en || w.id)} (${w.count})</option>`).join("")}</select>
        <button type="button" class="btn sm" id="anCwFav" title="Yêu thích tác phẩm này">${st.work && S.favWorks.has(st.work) ? "★" : "☆"} tác phẩm</button>
        <label style="font-size:11px; display:flex; align-items:center; gap:4px;"><input type="checkbox" id="anCf" ${st.fav ? "checked" : ""}/> chỉ ★</label>
        <button type="button" class="btn sm" id="anCclr">Bỏ chọn</button></div>
      <div style="font-size:11px; color:var(--muted); margin-bottom:6px;">${total} nhân vật · bấm thẻ để chọn/bỏ (nhiều người được) · chuột phải để ★ yêu thích</div>` +
      grid(list.map((c) => card(c.thumb ? `/api/anima/thumb/${encodeURIComponent(c.thumb)}` : "", `${S.favChars.has(c.tag) ? "★ " : ""}${esc(c.name)}`, esc(c.work || ""), sel.has(c.trigger), `data-ct="${esc(c.trigger)}" data-tag="${esc(c.tag)}"`)).join("")) +
      (total > st.n ? `<div style="text-align:center; margin-top:8px;"><button type="button" class="btn sm" id="anCmore">Xem thêm (${total - st.n})</button></div>` : "");
    $("anCq").oninput = (e) => { st.q = e.target.value; st.n = 120; clearTimeout(st.t); st.t = setTimeout(renderChars, 250); };
    $("anCw").onchange = (e) => { st.work = e.target.value; st.n = 120; renderChars(); };
    $("anCf").onchange = (e) => { st.fav = e.target.checked; renderChars(); };
    $("anCwFav").onclick = async () => { if (!st.work) return; try { const d = await api("/api/anima/works/favorites/toggle", { work: st.work, on: !S.favWorks.has(st.work) }); S.favWorks = new Set((d.favorites || []).map((x) => x.id || x.work || x)); renderChars(); } catch (e) { status(e.message, true); } };
    $("anCclr").onclick = () => { $("anSelRoles").value = ""; syncRoles(); save(); };
    if ($("anCmore")) $("anCmore").onclick = () => { st.n += 240; renderChars(); };
    body.querySelectorAll(".an-card").forEach((c) => {
      c.onclick = async (e) => {
        if (e.shiftKey || e.target.closest(".an-fav")) return;
        const t = c.dataset.ct; const cur = S.selRoles.slice(); const i = cur.indexOf(t);
        if (i >= 0) cur.splice(i, 1); else cur.push(t);
        $("anSelRoles").value = cur.join(" | "); syncRoles(); save();
      };
      c.oncontextmenu = async (e) => {
        e.preventDefault(); const tag = c.dataset.tag;
        try { const d = await api("/api/anima/favorites/toggle", { tag, on: !S.favChars.has(tag) }); S.favChars = new Set((d.favorites || []).map((x) => x.tag || x)); renderChars(); } catch (er) { status(er.message, true); }
      };
    });
    const hint = document.createElement("div"); hint.style.cssText = "font-size:10px; color:var(--muted); margin-top:6px;"; hint.textContent = "Mẹo: chuột phải vào thẻ để thêm/bỏ ★ yêu thích.";
    body.appendChild(hint);
  }

  function renderOutfits() {
    const st = pageState.outfits, body = $("anTabBody"), lib = S.library || {};
    const active = lib.active || "", pool = lib.pool || {};
    const poolIds = new Set(pool.ids || []);
    const list = S.outfits.filter((o) => !st.cat || o.cat === st.cat);
    body.innerHTML = `<div class="row" style="gap:6px; margin-bottom:8px; flex-wrap:wrap; align-items:center;">
        <select id="anOc" style="flex:1; min-width:160px;"><option value="">Mọi nhóm (${S.outfits.length})</option>${S.outfitCats.map((c) => `<option value="${esc(c.id)}" ${c.id === st.cat ? "selected" : ""}>${esc(vi(c.zh) !== c.zh ? vi(c.zh) : c.id)} (${(lib.counts || {})[c.id] || 0})</option>`).join("")}</select>
        <button type="button" class="btn sm" id="anOoff">Không dùng thư viện</button>
        <label style="font-size:11px; display:flex; align-items:center; gap:4px;"><input type="checkbox" id="anOpool" ${pool.on ? "checked" : ""}/> Mỗi lần random 1 bộ trong nhóm đánh dấu</label></div>
      <div style="font-size:11px; color:var(--muted); margin-bottom:6px;">Bấm thẻ = mặc cố định bộ đó · chuột phải = thêm/bỏ khỏi nhóm random${pool.on ? ` (đang random trong ${poolIds.size || "tất cả"} bộ)` : ""}</div>` +
      grid(list.map((o) => card(`/api/anima/outfit-thumb/${encodeURIComponent(o.id)}`, `${poolIds.has(o.id) ? "🎲 " : ""}${esc(vi(o.zh) !== o.zh ? vi(o.zh) : ((o.tags || [])[0] || o.id))}`, `L${o.level} · ${esc((o.tags || []).slice(0, 3).join(", "))}`, o.id === active, `data-oid="${esc(o.id)}"`)).join(""));
    $("anOc").onchange = (e) => { st.cat = e.target.value; renderOutfits(); };
    $("anOoff").onclick = async () => { try { const d = await api("/api/anima/outfit-library/enable", { id: "" }); S.library = d.library; renderOutfits(); outfitActive(); } catch (e) { status(e.message, true); } };
    $("anOpool").onchange = async (e) => { try { const d = await api("/api/anima/outfit-library/pool", { on: e.target.checked }); S.library = d.library; renderOutfits(); outfitActive(); } catch (er) { status(er.message, true); } };
    body.querySelectorAll(".an-card").forEach((c) => {
      c.onclick = async () => { const id = c.dataset.oid; try { const d = await api("/api/anima/outfit-library/enable", { id: id === active ? "" : id }); S.library = d.library; renderOutfits(); outfitActive(); } catch (e) { status(e.message, true); } };
      c.oncontextmenu = async (e) => { e.preventDefault(); const id = c.dataset.oid; const ids = new Set(poolIds); if (ids.has(id)) ids.delete(id); else ids.add(id);
        try { const d = await api("/api/anima/outfit-library/pool", { ids: [...ids] }); S.library = d.library; renderOutfits(); outfitActive(); } catch (er) { status(er.message, true); } };
    });
  }
  function outfitActive() {
    const lib = S.library || {}, e = $("anOutfitActive"); if (!e) return;
    const o = S.outfits.find((x) => x.id === lib.active);
    e.textContent = o ? `Đang mặc cố định: ${o.zh}` : (lib.pool && lib.pool.on ? `Random trang phục trong thư viện (${(lib.pool.ids || []).length || "mọi"} bộ)` : "Trang phục: random theo bộ từ vựng");
  }

  function renderScenes() {
    const st = pageState.scenes, body = $("anTabBody"); const q = st.q.toLowerCase();
    let list = S.scenes.filter((s) => (!st.group || s.group === st.group) && (st.level === "" || String(s.level) === st.level) && (!st.fav || S.favScenes.has(s.id)) &&
      (!q || (s.zh || "").includes(st.q) || (s.desc || "").includes(st.q) || s.id.includes(q) || (s.fields || []).some((f) => (f.en || "").toLowerCase().includes(q))));
    const total = list.length; list = list.slice(0, st.n);
    body.innerHTML = `<div class="row" style="gap:6px; margin-bottom:8px; flex-wrap:wrap;">
        <input type="text" id="anSq" placeholder="Tìm cảnh (tag Anh / tiếng Việt)..." value="${esc(st.q)}" style="flex:2; min-width:160px;" />
        <select id="anSg" style="flex:1;"><option value="">Mọi nhóm</option>${S.sceneGroups.map((g) => `<option value="${esc(g.id)}" ${g.id === st.group ? "selected" : ""}>${esc(vi(g.title) !== g.title ? vi(g.title) : g.id)}</option>`).join("")}</select>
        <select id="anSl" style="flex:1;"><option value="">Mọi mức</option>${S.sceneLevels.map((l) => `<option value="${l.num}" ${String(l.num) === st.level ? "selected" : ""}>Mức ${l.num} (${l.count})</option>`).join("")}</select>
        <label style="font-size:11px; display:flex; align-items:center; gap:4px;"><input type="checkbox" id="anSf" ${st.fav ? "checked" : ""}/> chỉ ★</label></div>
      <div style="font-size:11px; color:var(--muted); margin-bottom:6px;">${total} cảnh · bấm để thêm/bỏ khỏi nhóm random · chuột phải = ★ · cảnh mức cao sẽ tự nâng mức nội dung</div>` +
      grid(list.map((s) => card(`/api/anima/scene-thumb/${encodeURIComponent(s.id)}`, `${S.favScenes.has(s.id) ? "★ " : ""}${esc(vi(s.zh) !== s.zh ? vi(s.zh) : ((s.fields || [])[0]?.en || s.id))}`, `L${s.level} · ${esc((s.fields || []).slice(0, 4).map((f) => f.en).join(", "))}`, S.selScenes.has(s.id), `data-sid="${esc(s.id)}"`)).join("")) +
      (total > st.n ? `<div style="text-align:center; margin-top:8px;"><button type="button" class="btn sm" id="anSmore">Xem thêm (${total - st.n})</button></div>` : "");
    $("anSq").oninput = (e) => { st.q = e.target.value; st.n = 120; clearTimeout(st.t); st.t = setTimeout(renderScenes, 250); };
    $("anSg").onchange = (e) => { st.group = e.target.value; st.n = 120; renderScenes(); };
    $("anSl").onchange = (e) => { st.level = e.target.value; st.n = 120; renderScenes(); };
    $("anSf").onchange = (e) => { st.fav = e.target.checked; renderScenes(); };
    if ($("anSmore")) $("anSmore").onclick = () => { st.n += 240; renderScenes(); };
    body.querySelectorAll(".an-card").forEach((c) => {
      c.onclick = () => { const id = c.dataset.sid; if (S.selScenes.has(id)) S.selScenes.delete(id); else S.selScenes.add(id); renderScenes(); renderSelScenes(); save(); };
      c.oncontextmenu = async (e) => { e.preventDefault(); const id = c.dataset.sid;
        try { const d = await api("/api/anima/scenes/favorites/toggle", { id, on: !S.favScenes.has(id) }); S.favScenes = new Set((d.favorites || []).map((x) => x.id || x)); renderScenes(); } catch (er) { status(er.message, true); } };
    });
  }

  function renderReport() {
    const body = $("anTabBody"), d = S.last;
    if (!d) { body.innerHTML = `<div style="color:var(--muted); font-size:12px;">Chưa có lần sinh nào.</div>`; return; }
    const r = d.report || {};
    body.innerHTML = `<div style="font-size:12px; display:flex; flex-direction:column; gap:6px;">
      <div><b>Mức thực tế:</b> ${esc(d.level_label || d.level)} · tự kiểm: trường ${r.ok_f}/${r.total_f}, đoạn ${r.ok_s}/${r.total_s}</div>
      ${(r.role_full || []).length ? `<div><b>Nhân vật:</b> ${esc(r.role_full.join(" | "))}</div>` : ""}
      <div><b>Tóm tắt (tiếng Trung):</b><pre style="white-space:pre-wrap; font-size:11px;">${esc(d.cn_summary || "")}</pre></div>
      ${(d.notes || []).length ? `<div><b>Ghi chú:</b><ul style="margin:4px 0 0 16px;">${d.notes.map((n) => `<li>${esc(n)}</li>`).join("")}</ul></div>` : ""}
      ${(d.dropped || []).length ? `<div><b>Tag bị bỏ (vượt mức / trùng):</b> ${esc(d.dropped.map((x) => (typeof x === "string" ? x : x.tag || JSON.stringify(x))).join(", "))}</div>` : ""}
      ${d.check ? `<div><b>Kiểm tra:</b><pre style="white-space:pre-wrap; font-size:11px;">${esc(d.check)}</pre></div>` : ""}
    </div>`;
  }
  function showTab(t) {
    S.tab = t;
    document.querySelectorAll("#anTabs .tab").forEach((b) => b.classList.toggle("active", b.dataset.an === t));
    ({ chars: renderChars, outfits: renderOutfits, scenes: renderScenes, report: renderReport })[t]();
  }

  // ---------- 7-line bilingual prompt table ----------
  const AN_ADV_ROWS = [
    { idx: 1, title: "1. Góc máy & Bố cục", color: "#38bdf8" },
    { idx: 2, title: "2. Chủ thể & Trang phục", color: "#c4b5fd" },
    { idx: 3, title: "3. Tư thế & Hành động", color: "#fbbf24" },
    { idx: 4, title: "4. Biểu cảm & Chi tiết", color: "#34d399" },
    { idx: 5, title: "5. Bối cảnh & Môi trường", color: "#f472b6" },
    { idx: 6, title: "6. Ánh sáng, Màu sắc & Phong cách", color: "#fb923c" },
    { idx: 7, title: "7. Negative prompt (Không muốn)", color: "#f87171" },
  ];
  const anAdvTimers = {};

  function syncAnAdvToPrompt() {
    const parts = [];
    for (let i = 1; i <= 6; i++) {
      const v = ($("anAdvEn_" + i) && $("anAdvEn_" + i).value.trim()) || "";
      if (v) parts.push(v);
    }
    if (parts.length) $("anText").value = parts.join(", ");
  }

  async function autoTranslateAnRow(idx) {
    const enEl = $("anAdvEn_" + idx), viEl = $("anAdvVi_" + idx);
    if (!enEl || !viEl) return;
    const txt = enEl.value.trim();
    if (!txt) { viEl.value = ""; return; }
    viEl.placeholder = "⏳ Đang dịch...";
    try {
      const d = await api("/api/translate_vi", { text: txt });
      viEl.value = d.translation || txt;
    } catch { viEl.placeholder = "(Lỗi dịch tạm thời)"; }
  }

  function renderAnAdvRows() {
    const box = $("anAdvRows");
    if (!box || box.children.length) return;
    AN_ADV_ROWS.forEach((row) => {
      const wrap = document.createElement("div");
      wrap.style.cssText = "background:var(--panel); border:1px solid var(--border); border-radius:7px; padding:6px 8px;";
      const title = document.createElement("div");
      title.textContent = row.title;
      title.style.cssText = `font-size:11px; font-weight:800; color:${row.color}; margin-bottom:4px;`;
      const body = document.createElement("div");
      body.style.cssText = "display:grid; grid-template-columns:44% 1fr; gap:6px; align-items:stretch;";

      const viCol = document.createElement("div");
      viCol.style.cssText = "display:flex; flex-direction:column; gap:3px;";
      const viBox = document.createElement("textarea");
      viBox.id = "anAdvVi_" + row.idx;
      viBox.placeholder = "Tiếng Việt (sửa rồi bấm TV → EN)";
      viBox.style.cssText = "background:rgba(15,23,42,0.75); border:1px dashed var(--border); border-radius:6px; padding:5px 7px; font-size:11px; color:#cbd5e1; line-height:1.35; min-height:42px; resize:vertical;";
      const viBtn = document.createElement("button");
      viBtn.type = "button";
      viBtn.className = "btn sm";
      viBtn.textContent = "✓ TV → EN";
      viBtn.style.cssText = "padding:2px 6px; font-size:10px; border-color:#38bdf8; color:#7dd3fc;";
      viBtn.onclick = async () => {
        const viTxt = viBox.value.trim();
        if (!viTxt) return;
        const old = viBtn.textContent;
        viBtn.disabled = true; viBtn.textContent = "⏳...";
        try {
          const d = await api("/api/translate_en", { text: viTxt });
          if (d.translation) {
            $("anAdvEn_" + row.idx).value = d.translation;
            syncAnAdvToPrompt();
          }
        } catch (e) { status("Lỗi dịch: " + e.message, true); }
        finally { viBtn.disabled = false; viBtn.textContent = old; }
      };
      viCol.append(viBox, viBtn);

      const enTa = document.createElement("textarea");
      enTa.id = "anAdvEn_" + row.idx;
      enTa.placeholder = "English...";
      enTa.style.cssText = `min-height:42px; resize:vertical; font-size:11px; color:${row.color};`;
      enTa.addEventListener("input", () => {
        syncAnAdvToPrompt();
      });
      body.append(viCol, enTa);
      wrap.append(title, body);
      box.appendChild(wrap);
    });
  }

  async function splitAnimaTo7Lines(txt) {
    const src = (txt !== undefined ? txt : $("anText").value).trim();
    if (!src) return;
    renderAnAdvRows();
    const btn = $("anSplitBtn");
    const old = btn ? btn.textContent : "";
    if (btn) { btn.disabled = true; btn.textContent = "⏳ Đang chia 7 dòng..."; }
    if ($("anAdvRows") && $("anAdvRows").style.display === "none") {
      $("anAdvRows").style.display = "flex";
      if ($("anAdvToggleBtn")) $("anAdvToggleBtn").textContent = "🔼 Thu gọn";
    }
    try {
      const d = await api("/api/anima_split_prompt", { text: src });
      if (d.lines_en) {
        for (let i = 1; i <= 7; i++) {
          const k = String(i);
          if ($("anAdvEn_" + i)) $("anAdvEn_" + i).value = d.lines_en[k] || "";
          if ($("anAdvVi_" + i)) $("anAdvVi_" + i).value = (d.lines_vi && d.lines_vi[k]) || d.lines_en[k] || "";
        }
      }
    } catch (e) { status("Lỗi chia 7 dòng: " + e.message, true); }
    finally { if (btn) { btn.disabled = false; btn.textContent = old; } }
  }

  async function translateAnAdvAllViToEn() {
    const btn = $("anTransAllBtn");
    const old = btn ? btn.textContent : "";
    if (btn) { btn.disabled = true; btn.textContent = "⏳ Đang dịch..."; }
    try {
      const jobs = [];
      for (let i = 1; i <= 7; i++) {
        const viEl = $("anAdvVi_" + i), enEl = $("anAdvEn_" + i);
        const viTxt = viEl ? viEl.value.trim() : "";
        if (!viTxt || !enEl) continue;
        jobs.push(
          api("/api/translate_en", { text: viTxt }).then((d) => {
            if (d.translation) enEl.value = d.translation;
          })
        );
      }
      await Promise.all(jobs);
      syncAnAdvToPrompt();
      status("Đã dịch toàn bộ 7 dòng TV → EN");
    } catch (e) { status("Lỗi dịch: " + e.message, true); }
    finally { if (btn) { btn.disabled = false; btn.textContent = old; } }
  }

  const BREAST_EN = { "平胸": "flat chest", "小胸": "small breasts", "中等": "medium breasts", "大胸": "large breasts", "巨乳": "huge breasts", "爆乳": "gigantic breasts" };
  const extractEnTag = (val) => {
    const s = String(val || "").trim();
    if (!s || s === "角色标签发型" || s === "随机" || s === "不指定") return "";
    const parts = s.split(/[｜|]/);
    return (parts.length > 1 ? parts[parts.length - 1] : s).trim();
  };

  let anGalShowAll = false;
  const anGalVisible = new Set();
  const anBulk = { active: false, selected: new Set(), lastIdx: -1, items: [] };

  function updateAnBulkUI() {
    const btn = $("anGalBulkBtn");
    const bar = $("anBulkBar");
    const cnt = $("anBulkCount");
    const del = $("anBulkDelBtn");
    const n = anBulk.selected.size;
    if (btn) {
      btn.style.background = anBulk.active ? "rgba(239,68,68,0.22)" : "";
      btn.textContent = anBulk.active ? `☑️ (${n})` : "☑️ Xóa";
    }
    if (bar) bar.classList.toggle("open", anBulk.active);
    if (cnt) cnt.textContent = `Đã chọn: ${n}/${anBulk.items.length}`;
    if (del) {
      del.disabled = n === 0;
      del.textContent = `🗑️ Xóa (${n})`;
    }
  }

  async function loadAnimaGallery() {
    const gal = $("anGallery");
    if (!gal) return;
    try {
      const d = await api("/api/history?workspace=anima");
      const items = (d.items || []).slice(0, 40);
      anBulk.items = items;
      const validIds = new Set(items.map((x) => x.id));
      for (const id of Array.from(anBulk.selected)) {
        if (!validIds.has(id)) anBulk.selected.delete(id);
      }
      updateAnBulkUI();
      if (!items.length) {
        gal.innerHTML = `<div style="font-size:11.5px; color:var(--muted); text-align:center; padding:16px;">Chưa có ảnh nào.</div>`;
        return;
      }
      gal.innerHTML = "";
      items.forEach((item, idx) => {
        const isShown = anGalShowAll || anGalVisible.has(item.id);
        const isSel = anBulk.active && anBulk.selected.has(item.id);
        const cardEl = document.createElement("div");
        cardEl.className = "card" + (anBulk.active ? " select-mode" : "") + (isSel ? " is-selected" : "");
        cardEl.innerHTML = `
          <div class="card-img-wrap" style="cursor:pointer;">
            ${anBulk.active ? `<span class="card-sel-badge">${isSel ? "✓" : ""}</span>` : ""}
            <img src="/images/${encodeURIComponent(item.filename)}" loading="lazy" alt="${esc(item.style_label || "")}" />
            <span class="style-badge">${esc(item.style_label || item.style || "")}${item.is_4k ? " • 4K" : ""}</span>
          </div>
          <div class="card-body">
            <div class="meta-line">
              <span>${esc((item.aspect_ratio || "").split(" ")[0])} • ${esc(item.seed || "")}</span>
              <span>${item.elapsed_sec || 0}s</span>
            </div>
            <div class="card-actions">
              <button type="button" class="btn sm an-gal-toggle">${isShown ? "Ẩn prompt" : "Hiện prompt"}</button>
              <button type="button" class="btn sm an-gal-copy">Copy</button>
              <button type="button" class="btn sm an-gal-use" style="border-color:#38bdf8; color:#7dd3fc;">🖼️ Dùng ảnh</button>
              <button type="button" class="btn sm an-gal-4k" style="border-color:var(--ok); color:var(--ok);">⚡ 4K</button>
              <button type="button" class="btn sm an-gal-folder" title="Mở thư mục chứa ảnh">📁</button>
              <button type="button" class="btn sm an-gal-del" style="border-color:var(--err); color:var(--err);" title="Xóa ảnh">🗑️</button>
            </div>
            <div class="prompt-box ${isShown ? "" : "hidden"}">${esc(item.prompt || "(Không có prompt)")}</div>
          </div>
        `;
        cardEl.querySelector(".card-img-wrap").onclick = (e) => {
          if (anBulk.active) {
            if (e.shiftKey && anBulk.lastIdx >= 0) {
              const lo = Math.min(anBulk.lastIdx, idx);
              const hi = Math.max(anBulk.lastIdx, idx);
              for (let k = lo; k <= hi; k++) anBulk.selected.add(items[k].id);
            } else {
              if (anBulk.selected.has(item.id)) anBulk.selected.delete(item.id);
              else anBulk.selected.add(item.id);
            }
            anBulk.lastIdx = idx;
            loadAnimaGallery();
            return;
          }
          window.openGalleryModal && window.openGalleryModal(item, items);
        };
        cardEl.querySelector(".an-gal-toggle").onclick = () => {
          if (anGalVisible.has(item.id)) anGalVisible.delete(item.id);
          else anGalVisible.add(item.id);
          loadAnimaGallery();
        };
        cardEl.querySelector(".an-gal-copy").onclick = async () => {
          await navigator.clipboard.writeText(item.prompt || "");
          status("Đã copy prompt");
        };
        cardEl.querySelector(".an-gal-use").onclick = () => window.s2UseImage && window.s2UseImage(item);
        cardEl.querySelector(".an-gal-4k").onclick = (e) => window.s2Upscale4k && window.s2Upscale4k(item, e.currentTarget);
        cardEl.querySelector(".an-gal-folder").onclick = (e) => window.s2OpenFolder && window.s2OpenFolder(item, e.currentTarget);
        cardEl.querySelector(".an-gal-del").onclick = () => window.s2DeleteImage && window.s2DeleteImage(item);
        gal.appendChild(cardEl);
      });
    } catch {}
  }
  window.loadAnimaGallery = loadAnimaGallery;

  async function getSelectedCharFullDesc(includeDefaultOutfit = true) {
    const roles = S.selRoles || [];
    const breastTag = BREAST_EN[($("anBreast") && $("anBreast").value) || ""] || "";
    const hairLen = extractEnTag($("anHairLen") && $("anHairLen").value);
    const hairTie = extractEnTag($("anHairTie") && $("anHairTie").value);
    const hairCurl = extractEnTag($("anHairCurl") && $("anHairCurl").value);
    const hairAcc = extractEnTag($("anHairAcc") && $("anHairAcc").value);
    const hairOverride = Boolean(hairLen || hairTie || hairCurl || hairAcc);
    const hairLenSet = new Set(["very long hair", "long hair", "medium hair", "shoulder-length hair", "short hair", "bob cut", "pixie cut"]);
    const duoFill = Boolean($("anDuo") && $("anDuo").checked);

    const parts = [];
    const seen = new Set();
    const add = (p) => {
      const s = String(p || "").trim();
      if (!s) return;
      const k = s.toLowerCase();
      if (!seen.has(k)) { seen.add(k); parts.push(s); }
    };

    for (const r of roles) {
      const ch = S.chars.find((c) => c.trigger === r || c.name === r || c.tag === r);
      if (!ch) { add(r); continue; }
      String(ch.trigger || ch.name || "").split(",").forEach(add);
      (ch.tags || []).forEach((t) => {
        const tl = String(t || "").toLowerCase();
        if (hairLen && hairLenSet.has(tl)) return;
        if (breastTag && (tl.includes("breast") || tl.includes("chest"))) return;
        add(t);
      });
      if (ch.hair && ![...seen].some((x) => x.includes("hair") && !hairLenSet.has(x))) add(`${ch.hair} hair`);
      if (ch.eyes && ![...seen].some((x) => x.includes("eyes"))) add(`${ch.eyes} eyes`);
      if (includeDefaultOutfit) {
        try {
          const oRes = await api(`/api/k2ed/outfits?char=${encodeURIComponent(ch.tag)}`);
          const charOutfits = oRes.character || [];
          const defOutfit = charOutfits.find((o) => o.id === "default") || charOutfits[0];
          if (defOutfit && Array.isArray(defOutfit.tags)) defOutfit.tags.forEach(add);
        } catch {}
      }
    }

    if (breastTag) add(breastTag);
    if (hairLen) add(hairLen);
    if (hairTie) add(hairTie);
    if (hairCurl) add(hairCurl);
    if (hairAcc) add(hairAcc);
    if (hairOverride && !roles.length) add("custom hairstyle");
    if (duoFill && roles.length === 1) {
      const ch0 = S.chars.find((c) => c.trigger === roles[0] || c.name === roles[0] || c.tag === roles[0]);
      add(`2girls, accompanied by another character from ${ch0 && ch0.work ? ch0.work : "the same series"}`);
    }
    return parts.join(", ");
  }

  async function runThemeBatch() {
    const themeVi = ($("anThemeInput") && $("anThemeInput").value.trim()) || "";
    if (!themeVi) { alert("Hãy nhập hoặc chọn chủ đề muốn tạo!"); return; }
    const count = Math.max(1, Math.min(20, parseInt(($("anThemeCount") && $("anThemeCount").value) || "3", 10)));
    const style = ($("anThemeStyle") && $("anThemeStyle").value) || $("anDrawStyle").value || "anime_in_real";
    const ar = ($("anThemeAR") && $("anThemeAR").value) || $("anDrawAR").value || "2:3 (Portrait Photo)";
    const isPrivate = false;
    const changeOutfit = Boolean($("anThemeChangeOutfit") && $("anThemeChangeOutfit").checked);
    const customOutfit = ($("anThemeCustomOutfit") && $("anThemeCustomOutfit").value.trim()) || "";
    const nsfwLevel = "sfw";
    const batchId = (S._themeBatchSeq = (S._themeBatchSeq || 0) + 1);
    const btn = $("anThemeRunBtn"), stEl = $("anThemeStatus"), resEl = $("anThemeResults");
    const useHires = $("anHires") ? $("anHires").checked : true;
    const oldTxt = btn.dataset.origLabel || btn.textContent;
    btn.dataset.origLabel = oldTxt;
    if (stEl) stEl.textContent = "⏳ Đang gửi vào hàng đợi viết prompt & vẽ ảnh...";
    let themeJobId = "";
    try {
      const charDesc = await getSelectedCharFullDesc(!changeOutfit);
      const jr = await api("/api/anima_theme_batch_prompts", {
        async: true,
        theme_vi: themeVi, count, char_desc: charDesc, style,
        aspect_ratio: ar,
        change_outfit: changeOutfit, custom_outfit: customOutfit,
        nsfw_level: "sfw",
        private: false,
        hires: useHires ? undefined : false,
      });
      themeJobId = jr.job_id || "";
      if (!themeJobId) throw new Error("Không xếp hàng được tác vụ chủ đề");
      btn.textContent = "✓ Đã xếp hàng!";
      clearTimeout(btn._resetTmr);
      btn._resetTmr = setTimeout(() => { btn.textContent = oldTxt; }, 1200);
      if (window.pollJobs) window.pollJobs();
      if (stEl) stEl.textContent = `✓ Đã xếp hàng viết ${count} prompt & vẽ ảnh — bạn có thể tạo thêm chủ đề khác ngay!`;
    } catch (e) {
      if (stEl) stEl.textContent = "Lỗi: " + e.message;
      return;
    }
    // Theo dõi nền: chờ job viết prompt sinh các job ảnh rồi cập nhật kết quả
    (async () => {
      let jobIds = [];
      for (let w = 0; w < 600 && !jobIds.length; w++) {
        await new Promise((r) => setTimeout(r, 1500));
        try {
          const jr = await api("/api/jobs");
          const list = Array.isArray(jr) ? jr : (jr.jobs || []);
          const tj = list.find((x) => x.id === themeJobId);
          if (!tj) continue;
          if (tj.status === "done") {
            jobIds = (tj.result && tj.result.spawned_job_ids) || [];
            if (stEl && S._themeBatchSeq === batchId && jobIds.length) {
              stEl.textContent = `Đã tạo ${jobIds.length} prompt (${(tj.result && tj.result.theme_en) || ""}) — đang vẽ ${jobIds.length} ảnh...`;
            }
            if (window.pollJobs) window.pollJobs();
            break;
          }
          if (["error", "failed", "cancelled"].includes(tj.status)) {
            if (stEl && S._themeBatchSeq === batchId) stEl.textContent = "Lỗi: " + (tj.error || tj.status);
            return;
          }
        } catch {}
      }
      if (!jobIds.length) return;
      const doneSet = new Set();
      for (let t = 0; t < 600 && doneSet.size < jobIds.length; t++) {
        await new Promise((r) => setTimeout(r, 2500));
        try {
          const jr = await api("/api/jobs");
          const list = Array.isArray(jr) ? jr : (jr.jobs || []);
          for (const jid of jobIds) {
            if (doneSet.has(jid)) continue;
            const j = list.find((x) => x.id === jid);
            if (!j) continue;
            if (j.status === "done") {
              doneSet.add(jid);
              const f = (j.result || {}).filename;
              if (resEl && f) {
                const img = document.createElement("img");
                img.src = `/images/${encodeURIComponent(f)}`;
                img.style.cssText = "width:100%; border-radius:6px; display:block; border:1px solid var(--border);";
                resEl.prepend(img);
              }
              if (stEl && S._themeBatchSeq === batchId) {
                stEl.textContent = `Hoàn thành ${doneSet.size}/${jobIds.length} ảnh`;
              }
              loadAnimaGallery();
            } else if (["error", "failed", "cancelled"].includes(j.status)) {
              doneSet.add(jid);
            }
          }
        } catch {}
      }
    })();
  }

  function buildCustomTplPrompt() {
    const tpl = ($("anCustomTpl") && $("anCustomTpl").value.trim()) || "";
    if (!tpl) throw new Error("Hãy nhập nội dung vào ô Prompt sẵn có trước!");

    const rolePick = $("anRolePick") ? $("anRolePick").checked : true;
    const appearFollow = $("anAppear") ? $("anAppear").checked : true;
    const hairFollow = $("anHairFollow") ? $("anHairFollow").checked : true;
    const favOnly = $("anFavOnly") ? $("anFavOnly").checked : false;
    const duoFill = $("anDuo") ? $("anDuo").checked : false;
    const worksRaw = ($("anRoleWorks") && $("anRoleWorks").value.trim()) || "";
    const worksFilter = worksRaw ? worksRaw.split("|").map((w) => w.trim().toLowerCase()).filter(Boolean) : [];

    let pickedChars = [];
    if (rolePick) {
      if (S.selRoles && S.selRoles.length) {
        pickedChars = S.selRoles.map((r) => {
          const found = S.chars.find((c) => c.trigger === r || c.name === r || c.tag === r);
          return found || { trigger: r, name: r, tags: [] };
        });
      } else if (S.chars && S.chars.length) {
        let pool = S.chars;
        if (favOnly && S.favChars && S.favChars.size) {
          const fp = pool.filter((c) => S.favChars.has(c.tag) || S.favChars.has(c.trigger) || S.favChars.has(c.name));
          if (fp.length) pool = fp;
        }
        if (worksFilter.length) {
          const wp = pool.filter((c) => worksFilter.some((w) => String(c.work || "").toLowerCase().includes(w)));
          if (wp.length) pool = wp;
        }
        const c1 = pool[Math.floor(Math.random() * pool.length)];
        if (c1) {
          pickedChars.push(c1);
          if (duoFill && c1.work) {
            const mates = pool.filter((c) => c !== c1 && c.work === c1.work);
            if (mates.length) pickedChars.push(mates[Math.floor(Math.random() * mates.length)]);
          }
        }
      }
    }

    const breastTag = BREAST_EN[($("anBreast") && $("anBreast").value) || ""] || "";
    const hairLen = extractEnTag($("anHairLen") && $("anHairLen").value);
    const hairTie = extractEnTag($("anHairTie") && $("anHairTie").value);
    const hairCurl = extractEnTag($("anHairCurl") && $("anHairCurl").value);
    const hairAcc = extractEnTag($("anHairAcc") && $("anHairAcc").value);
    const hairLenSet = new Set(["very long hair", "long hair", "medium hair", "shoulder-length hair", "short hair", "bob cut", "pixie cut"]);

    const parts = [];
    const seen = new Set();
    const add = (p) => {
      const s = String(p || "").trim();
      if (!s) return;
      const k = s.toLowerCase();
      if (!seen.has(k)) { seen.add(k); parts.push(s); }
    };

    pickedChars.forEach((ch) => {
      String(ch.trigger || ch.name || "").split(",").forEach(add);
      if (appearFollow) {
        (ch.tags || []).forEach((t) => {
          const tl = String(t || "").toLowerCase();
          if (!hairFollow && tl.includes("hair")) return;
          if (hairLen && hairLenSet.has(tl)) return;
          if (breastTag && (tl.includes("breast") || tl.includes("chest"))) return;
          add(t);
        });
        if (hairFollow && ch.hair && ![...seen].some((x) => x.includes("hair") && !hairLenSet.has(x))) add(`${ch.hair} hair`);
        if (ch.eyes && ![...seen].some((x) => x.includes("eyes"))) add(`${ch.eyes} eyes`);
      }
    });
    if (breastTag) add(breastTag);
    if (hairLen) add(hairLen);
    if (hairTie) add(hairTie);
    if (hairCurl) add(hairCurl);
    if (hairAcc) add(hairAcc);

    const charStr = parts.join(", ");
    const hasCountTag = /\b(1girl|2girls|3girls|4girls|1boy|2boys|solo)\b/i.test(tpl);
    const countTag = !hasCountTag && pickedChars.length ? (pickedChars.length === 1 ? "1girl" : `${pickedChars.length}girls`) : "";

    let finalText = tpl;
    if (/\{char\}/i.test(tpl)) {
      finalText = tpl.replace(/\{char\}/gi, charStr);
      if (countTag) finalText = `${countTag}, ${finalText}`;
    } else if (charStr) {
      finalText = [countTag, charStr, tpl].filter(Boolean).join(", ");
    }
    const charNames = pickedChars.map((c) => c.name || c.trigger).filter(Boolean);
    return { text: finalText, charNames };
  }

  function applyDrawStylePrefix(text, style) {
    let out = String(text || "").trim();
    const stObj = S.s2Styles.find((s) => s.key === style) || {};
    if (stObj.arch === "anima") {
      const rating = "safe";
      if (!/(^|,)\s*(safe|sensitive|nsfw|explicit)\s*(,|$)/i.test(out)) out = `${rating}, ${out}`;
      if ($("anQuality") && $("anQuality").checked && !out.includes("masterpiece")) out = "masterpiece, best quality, " + out;
    } else if ($("anQuality") && $("anQuality").checked && QUALITY[style] && !out.startsWith("masterpiece")) {
      out = QUALITY[style] + out;
    }
    return out;
  }

  // ---------- actions ----------
  async function roll() {
    if ($("anUseCustomTpl") && $("anUseCustomTpl").checked) {
      try {
        const { text, charNames } = buildCustomTplPrompt();
        $("anText").value = text;
        const lv = "sfw";
        $("anLevelOut").textContent = `${LEVEL_VI[lv] || lv} · Prompt sẵn có`;
        save();
        status(`Xong (Prompt sẵn có${charNames.length ? " + " + charNames.join(", ") : ""})`);
      } catch (e) { status("Lỗi: " + e.message, true); }
      return;
    }
    status("Đang sinh prompt...");
    try {
      const d = await api("/api/anima/roll", collect());
      S.last = d; $("anText").value = d.text || "";
      $("anLevelOut").textContent = `${LEVEL_VI[d.level] || d.level} · ${d.level_label || ""}`;
      save();
      if (S.tab === "report") renderReport();
      status(`Xong · ${(d.text || "").split(",").length} tag`);
    } catch (e) { status("Lỗi: " + e.message, true); }
  }
  async function check(mode) {
    const text = $("anText").value.trim(); if (!text) return;
    status(mode === "grade" ? "Đang chấm mức..." : "Đang kiểm tra...");
    try {
      const d = await api("/api/anima_check", { text, level: "sfw", mode, auto_fix: $("anAutoFix").checked });
      if (mode !== "grade" && d.text) $("anText").value = d.text;
      $("anLevelOut").textContent = `Mức: ${LEVEL_VI[d.level] || d.level} (${d.num})`;
      S.last = Object.assign({}, S.last || {}, { check: d.report, level: d.level });
      status(mode === "grade" ? `Prompt ở mức ${LEVEL_VI[d.level] || d.level}` : "Đã kiểm tra — xem tab Báo cáo"); showTab("report");
    } catch (e) { status("Lỗi: " + e.message, true); }
  }
  async function draw() {
    let text = $("anText").value.trim();
    if (!text && $("anUseCustomTpl") && $("anUseCustomTpl").checked) {
      try { text = buildCustomTplPrompt().text; $("anText").value = text; } catch (e) { status("Lỗi: " + e.message, true); return; }
    }
    if (!text) { status("Chưa có prompt", true); return; }
    const style = $("anDrawStyle").value;
    text = applyDrawStylePrefix(text, style);
    const out = $("anDrawOut"); out.innerHTML = `<div style="font-size:12px; color:var(--muted);">⏳ Đang vẽ bằng ${esc($("anDrawStyle").selectedOptions[0].textContent)}...</div>`;
    try {
      const isPrivate = false;
      const useHires = $("anHires") ? $("anHires").checked : true;
      const neg7 = ($("anAdvEn_7") && $("anAdvEn_7").value.trim()) || "";
      const { job_id } = await api("/api/studio2_generate", { workspace: "anima", style, prompt: text, aspect_ratio: $("anDrawAR").value, seed: Math.floor(Math.random() * 2 ** 31), use_ai_prompt: false, use_ref: false, hires: useHires ? undefined : false, private: isPrivate, negative_prompt: neg7 });
      if (window.pollJobs) window.pollJobs();
      for (let i = 0; i < 400; i++) {
        await new Promise((r) => setTimeout(r, 2000));
        const jr = await api("/api/jobs"); const list = Array.isArray(jr) ? jr : (jr.jobs || []);
        const j = list.find((x) => x.id === job_id); if (!j) continue;
        if (j.status === "done") {
          const f = (j.result || {}).filename;
          if (isPrivate) { out.innerHTML = `<div style="font-size:12px; color:#fbbf24;">🔒 Xong · ảnh đã lưu vào mục Private (xem bằng nút 🔒 Private ở Nhánh 2: Anime)</div>`; return; }
          out.innerHTML = f ? `<img src="/images/${encodeURIComponent(f)}" style="max-width:100%; max-height:520px; border-radius:8px; display:block;" /><div style="font-size:11px; color:var(--muted); margin-top:4px;">${esc(f)} · ${(j.result || {}).elapsed_sec || "?"} s</div>` : "Xong";
          loadAnimaGallery();
          return;
        }
        if (j.status === "error" || j.status === "failed" || j.status === "cancelled") { out.innerHTML = `<div style="color:var(--err); font-size:12px;">Lỗi: ${esc(j.error || j.status)}</div>`; return; }
        out.firstChild && (out.firstChild.textContent = `⏳ Đang vẽ... ${j.step_text || ""} ${j.progress != null ? j.progress + "%" : ""}`);
      }
    } catch (e) { out.innerHTML = `<div style="color:var(--err); font-size:12px;">Lỗi: ${esc(e.message)}</div>`; }
  }

  async function drawMulti() {
    const count = Math.max(1, Math.min(20, parseInt(($("anDrawCount") && $("anDrawCount").value) || "3", 10)));
    const style = $("anDrawStyle").value;
    const ar = $("anDrawAR").value;
    const isPrivate = false;
    const neg7 = ($("anAdvEn_7") && $("anAdvEn_7").value.trim()) || "";
    const useCustom = Boolean($("anUseCustomTpl") && $("anUseCustomTpl").checked);
    const btn = $("anDrawMulti"), out = $("anDrawOut");
    const oldTxt = btn ? btn.textContent : "";
    if (btn) { btn.disabled = true; btn.textContent = "⏳ Đang gửi..."; }
    const jobIds = [];
    try {
      const existingPrompt = $("anText").value.trim();
      for (let i = 0; i < count; i++) {
        let p = "";
        if (useCustom) {
          const built = buildCustomTplPrompt();
          p = built.text;
          if (i === 0) $("anText").value = p;
        } else if (existingPrompt) {
          p = existingPrompt;
        } else {
          const d = await api("/api/anima/roll", Object.assign(collect(), { seed: null }));
          p = (d.text || "").trim();
          if (i === 0 && p) $("anText").value = p;
        }
        if (!p) continue;
        p = applyDrawStylePrefix(p, style);
        const jr = await api("/api/studio2_generate", {
          workspace: "anima", style, prompt: p, aspect_ratio: ar,
          seed: Math.floor(Math.random() * 2 ** 31),
          hires: ($("anHires") && !$("anHires").checked) ? false : undefined,
          use_ai_prompt: false, use_ref: false, private: isPrivate, negative_prompt: neg7,
        });
        if (jr.job_id) jobIds.push(jr.job_id);
      }
      if (window.pollJobs) window.pollJobs();
      if (out) out.innerHTML = `<div style="font-size:12px; color:#6ee7b7;">✓ Đã gửi ${jobIds.length} ảnh vào hàng đợi${isPrivate ? " (🔒 Private)" : ""} — xem tiến độ ở Danh sách Task.</div>`;
    } catch (e) {
      if (out) out.innerHTML = `<div style="color:var(--err); font-size:12px;">Lỗi: ${esc(e.message)}</div>`;
    } finally {
      if (btn) { btn.disabled = false; btn.textContent = oldTxt; }
    }
    if (!jobIds.length) return;
    (async () => {
      const doneSet = new Set();
      for (let t = 0; t < 500 && doneSet.size < jobIds.length; t++) {
        await new Promise((r) => setTimeout(r, 2500));
        try {
          const jr = await api("/api/jobs");
          const list = Array.isArray(jr) ? jr : (jr.jobs || []);
          for (const jid of jobIds) {
            if (doneSet.has(jid)) continue;
            const j = list.find((x) => x.id === jid);
            if (!j) continue;
            if (j.status === "done") {
              doneSet.add(jid);
              loadAnimaGallery();
            } else if (["error", "failed", "cancelled"].includes(j.status)) {
              doneSet.add(jid);
            }
          }
        } catch {}
      }
    })();
  }
  function renderPresets() {
    fill($("anPresetSel"), [["", S.presets.length ? `— Preset (${S.presets.length}) —` : "— Chưa có preset —"]].concat(S.presets.map((p) => [p.name, p.name])));
  }
  const presetList = (d) => { const p = d.presets || []; return Array.isArray(p) ? p.map((x) => (typeof x === "string" ? { name: x } : x)) : Object.entries(p).map(([name, data]) => ({ name, data })); };

  async function init(force) {
    if (S.loaded && !force) return;
    const root = $("wsAnima"); if (!root) return;
    root.innerHTML = HTML;
    status("Đang tải thư viện từ node Anima trong ComfyUI...");
    try {
      const [opts, ro, ch, sc, lib, fc, fs, fw, pr, s2] = await Promise.all([
        api("/api/anima_node_options"), api("/api/anima/roll-options"), api("/api/anima/characters"), api("/api/anima/scenes"),
        api("/api/anima/outfit-library"), api("/api/anima/favorites"), api("/api/anima/scenes/favorites"), api("/api/anima/works/favorites"),
        api("/api/anima/presets"), api("/api/studio2_config")]);
      S.opts = opts; S.rollOpts = ro; S.chars = ch.characters || []; S.works = (ch.works || []).slice().sort((a, b) => (b.count || 0) - (a.count || 0));
      S.scenes = sc.scenes || []; S.sceneGroups = sc.groups || []; S.sceneLevels = sc.level_groups || [];
      S.library = lib; S.outfits = lib.outfits || []; S.outfitCats = lib.categories || [];
      S.favChars = new Set((fc.favorites || []).map((x) => x.tag || x)); S.favScenes = new Set((fs.favorites || []).map((x) => x.id || x));
      S.favWorks = new Set((fw.favorites || []).map((x) => x.id || x.work || x)); S.presets = presetList(pr);
      S.s2Styles = s2.styles || []; S.aspect = s2.aspect_ratios || [];
    } catch (e) { status("Không tải được node Anima: " + e.message + " — ComfyUI đã chạy và đã cài node chưa?", true); return; }

    fill($("anTagCap"), (S.rollOpts.tag_cap_choices || ["自动"]).map((c) => [c, vi(c)]));
    $("anProb").value = S.rollOpts.base_prob_default ?? 0.65;
    fill($("anBreast"), (S.opts.breast_size || ["不指定"]).map((c) => [c, vi(c)]));
    fill($("anOutfitStyle"), (S.opts.outfit_style || ["随机"]).map((c) => [c, vi(c)]));
    [["anHairLen", "hair_len_pick"], ["anHairTie", "hair_tie_pick"], ["anHairCurl", "hair_curl_pick"], ["anHairAcc", "hair_acc_pick"]].forEach(([id, k]) => fill($(id), (S.opts[k] || [""]).map((c) => [c, vi(c)])));
    $("anSections").innerHTML = (S.rollOpts.sections || []).map((s) => `<label style="display:flex; gap:6px; align-items:center;"><input type="checkbox" value="${esc(s.id)}" /> ${esc(vi(s.title))} <span style="color:var(--muted);">(${esc(s.id)})</span></label>`).join("");
    $("anDryGroups").innerHTML = (S.rollOpts.dry_skin_groups || []).map((g) => `<label style="display:flex; gap:4px; align-items:center;" title="${esc((g.tags || []).join(", "))}"><input type="checkbox" value="${esc(g.id)}" /> ${esc(vi(g.zh))}</label>`).join("");
    translateDynamicZh([
      ...(S.rollOpts.sections || []).map((s) => s.title),
      ...(S.rollOpts.dry_skin_groups || []).map((g) => g.zh),
      ...(S.opts.outfit_style || []),
      ...(S.opts.hair_len_pick || []),
      ...(S.opts.hair_tie_pick || []),
      ...(S.opts.hair_curl_pick || []),
      ...(S.opts.hair_acc_pick || []),
      ...(S.outfitCats || []).map((c) => c.zh),
      ...(S.sceneGroups || []).map((g) => g.title),
    ]).then(() => {
      fill($("anOutfitStyle"), (S.opts.outfit_style || ["随机"]).map((c) => [c, vi(c)]), $("anOutfitStyle").value);
      [["anHairLen", "hair_len_pick"], ["anHairTie", "hair_tie_pick"], ["anHairCurl", "hair_curl_pick"], ["anHairAcc", "hair_acc_pick"]].forEach(([id, k]) => fill($(id), (S.opts[k] || [""]).map((c) => [c, vi(c)]), $(id).value));
      $("anSections").innerHTML = (S.rollOpts.sections || []).map((s) => `<label style="display:flex; gap:6px; align-items:center;"><input type="checkbox" value="${esc(s.id)}" /> ${esc(vi(s.title))} <span style="color:var(--muted);">(${esc(s.id)})</span></label>`).join("");
      $("anDryGroups").innerHTML = (S.rollOpts.dry_skin_groups || []).map((g) => `<label style="display:flex; gap:4px; align-items:center;" title="${esc((g.tags || []).join(", "))}"><input type="checkbox" value="${esc(g.id)}" /> ${esc(vi(g.zh))}</label>`).join("");
    });
    const rank = (s) => (s.arch === "anima" ? 2 : (s.arch === "sdxl" || s.key === "anim" || s.key === "yume") ? 1 : 0);
    const sdxlFirst = S.s2Styles.slice().sort((a, b) => rank(b) - rank(a));
    fill($("anDrawStyle"), sdxlFirst.map((s) => [s.key, (s.arch === "anima" ? "[Anima] " : s.key === "anim" || s.key === "yume" || s.arch === "sdxl" ? "[SDXL] " : "[Krea 2] ") + s.label]), "anima_a");
    fill($("anDrawAR"), S.aspect.map((a) => [a, a]), "2:3 (Portrait Photo)");
    if ($("anThemeStyle")) fill($("anThemeStyle"), sdxlFirst.map((s) => [s.key, (s.arch === "anima" ? "[Anima] " : s.key === "anim" || s.key === "yume" || s.arch === "sdxl" ? "[SDXL] " : "[Krea 2] ") + s.label]), "anime_in_real");
    if ($("anThemeAR")) fill($("anThemeAR"), S.aspect.map((a) => [a, a]), "2:3 (Portrait Photo)");
    if ($("anThemePreset") && $("anThemeInput")) {
      $("anThemePreset").onchange = () => {
        if ($("anThemePreset").value) $("anThemeInput").value = $("anThemePreset").value;
      };
    }
    if ($("anThemeRunBtn")) {
      $("anThemeRunBtn").onclick = runThemeBatch;
    }
    if ($("anThemeChangeOutfit") && $("anThemeCustomOutfitWrap")) {
      $("anThemeChangeOutfit").onchange = () => {
        $("anThemeCustomOutfitWrap").style.display = $("anThemeChangeOutfit").checked ? "block" : "none";
      };
    }
    if ($("anGalBulkBtn")) {
      $("anGalBulkBtn").onclick = () => {
        anBulk.active = !anBulk.active;
        if (!anBulk.active) { anBulk.selected.clear(); anBulk.lastIdx = -1; }
        loadAnimaGallery();
      };
    }
    if ($("anBulkCancelBtn")) {
      $("anBulkCancelBtn").onclick = () => {
        anBulk.active = false;
        anBulk.selected.clear();
        anBulk.lastIdx = -1;
        loadAnimaGallery();
      };
    }
    if ($("anBulkAllBtn")) {
      $("anBulkAllBtn").onclick = () => {
        anBulk.items.forEach((it) => anBulk.selected.add(it.id));
        loadAnimaGallery();
      };
    }
    if ($("anBulkNoneBtn")) {
      $("anBulkNoneBtn").onclick = () => {
        anBulk.selected.clear();
        anBulk.lastIdx = -1;
        loadAnimaGallery();
      };
    }
    if ($("anBulkDelBtn")) {
      $("anBulkDelBtn").onclick = async () => {
        const toDel = anBulk.items.filter((it) => anBulk.selected.has(it.id));
        if (!toDel.length) return;
        if (!confirm(`Bạn có chắc muốn xóa ${toDel.length} ảnh đã chọn không?`)) return;
        const delBtn = $("anBulkDelBtn");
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
        anBulk.selected.clear();
        anBulk.lastIdx = -1;
        anBulk.active = false;
        await loadAnimaGallery();
      };
    }
    if ($("anGalRefresh")) {
      $("anGalRefresh").onclick = loadAnimaGallery;
    }
    if ($("anGalToggleAll")) {
      $("anGalToggleAll").onclick = () => {
        anGalShowAll = !anGalShowAll;
        $("anGalToggleAll").textContent = anGalShowAll ? "Ẩn hết" : "Prompt";
        loadAnimaGallery();
      };
    }
    loadAnimaGallery();
    renderPresets();

    try { apply(JSON.parse(localStorage.getItem(LS_KEY) || "null")); } catch (e) {}
    levelDesc(); outfitActive(); renderSelScenes(); $("anProbVal").textContent = $("anProb").value;

    $("anProb").oninput = () => { $("anProbVal").textContent = $("anProb").value; };
    root.querySelectorAll("aside input, aside select, aside textarea").forEach((x) => x.addEventListener("change", save));
    $("anSelRoles").addEventListener("change", syncRoles);
    $("anRoll").onclick = roll;
    $("anReseed").onclick = () => { $("anSeed").value = Math.floor(Math.random() * 2 ** 31); save(); roll(); };
    $("anCopy").onclick = () => { navigator.clipboard.writeText($("anText").value); status("Đã copy prompt"); };
    $("anCheck").onclick = () => check("check");
    $("anGrade").onclick = () => check("grade");
    $("anDraw").onclick = draw;
    if ($("anDrawMulti")) $("anDrawMulti").onclick = drawMulti;
    if ($("anCharAdvToggleBtn") && $("anCharAdvWrap")) {
      $("anCharAdvToggleBtn").onclick = () => {
        const wrap = $("anCharAdvWrap");
        const hidden = wrap.style.display === "none";
        wrap.style.display = hidden ? "block" : "none";
        $("anCharAdvToggleBtn").textContent = hidden ? "🔼 Thu gọn" : "🔽 Mở rộng";
        save();
      };
    }
    renderAnAdvRows();
    if ($("anSplitBtn")) $("anSplitBtn").onclick = () => splitAnimaTo7Lines();
    if ($("anTransAllBtn")) $("anTransAllBtn").onclick = translateAnAdvAllViToEn;
    if ($("anAdvToggleBtn") && $("anAdvRows")) {
      $("anAdvToggleBtn").onclick = () => {
        const rows = $("anAdvRows");
        const hidden = rows.style.display === "none";
        rows.style.display = hidden ? "flex" : "none";
        $("anAdvToggleBtn").textContent = hidden ? "🔼 Thu gọn" : "🔽 Mở rộng";
      };
    }
    $("anPresetSave").onclick = async () => {
      const name = prompt("Tên preset:", $("anPresetSel").value || ""); if (!name) return;
      try { const d = await api("/api/anima/presets/save", { name, data: collect() }); S.presets = presetList(d); renderPresets(); $("anPresetSel").value = name; status("Đã lưu preset"); } catch (e) { status(e.message, true); }
    };
    $("anPresetLoad").onclick = () => { const p = S.presets.find((x) => x.name === $("anPresetSel").value); if (p) { apply(p.data || p); save(); status(`Đã nạp preset ${p.name}`); } };
    $("anPresetDel").onclick = async () => { const n = $("anPresetSel").value; if (!n || !confirm(`Xoá preset "${n}"?`)) return;
      try { const d = await api("/api/anima/presets/delete", { name: n }); S.presets = presetList(d); renderPresets(); } catch (e) { status(e.message, true); } };
    document.querySelectorAll("#anTabs .tab").forEach((b) => b.onclick = () => showTab(b.dataset.an));
    showTab("chars");
    status(`Sẵn sàng · ${S.chars.length} nhân vật · ${S.outfits.length} bộ đồ · ${S.scenes.length} cảnh`);
    S.loaded = true;
  }
  window.animaInit = init;
})();

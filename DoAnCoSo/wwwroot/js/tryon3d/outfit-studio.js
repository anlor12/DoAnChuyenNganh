import { FittingRoom3D } from '/js/tryon3d/avatar-studio-3d.js';
import { analyzeFullBodyPhoto, computeAnthropometrics } from '/js/tryon3d/body-scanner.js';
import { evaluateGarmentSizes } from '/js/tryon3d/fit-advisor.js';

let studio = null;
let catalog = [];
let lastRatios = null;

const bodyState = {
  gender: 'male',
  heightCm: 170,
  weightKg: 65,
  skinHex: '#E5B89B',
  nguonDuLieu: 'default',
  measurements: { heightCm: 170, weightKg: 65, bmi: 22.5, shoulderCm: 42, chestCm: 92, waistCm: 76, hipCm: 94 },
  morphTargets: { Fat: 0, Thin: 0, ShoulderWidth: 0.25, ChestSize: 0.27, WaistWidth: 0.25, HipWidth: 0.29 }
};

const worn = {
  top: { product: null, colorName: null, sizeCode: null, fitResult: null },
  bottom: { product: null, colorName: null, sizeCode: null, fitResult: null },
  full_body: { product: null, colorName: null, sizeCode: null, fitResult: null }
};

let activeCatalogSlot = 'top';

function syncSlidersUI() {
  const setVal = (id, v, txtId, suffix = '') => {
    const el = document.getElementById(id);
    if (el) el.value = v;
    const t = document.getElementById(txtId);
    if (t) t.textContent = `${v}${suffix}`;
  };
  setVal('out3dHeight', bodyState.heightCm, 'out3dHeightVal', ' cm');
  setVal('out3dWeight', bodyState.weightKg, 'out3dWeightVal', ' kg');

  const morphMap = [
    ['Fat', 'out3dMorphFat', 'out3dMorphFatVal'],
    ['Thin', 'out3dMorphThin', 'out3dMorphThinVal'],
    ['ShoulderWidth', 'out3dMorphShoulder', 'out3dMorphShoulderVal'],
    ['ChestSize', 'out3dMorphChest', 'out3dMorphChestVal'],
    ['WaistWidth', 'out3dMorphWaist', 'out3dMorphWaistVal'],
    ['HipWidth', 'out3dMorphHip', 'out3dMorphHipVal']
  ];
  for (const [k, sId, tId] of morphMap) {
    const val = Number(bodyState.morphTargets[k] ?? 0).toFixed(2);
    setVal(sId, val, tId, '');
  }

  document.querySelectorAll('[data-out3d-gender]').forEach((btn) => {
    const active = btn.getAttribute('data-out3d-gender') === bodyState.gender;
    btn.classList.toggle('btn-dark', active);
    btn.classList.toggle('btn-outline-dark', !active);
  });

  const m = bodyState.measurements;
  const metricsEl = document.getElementById('out3dMetricsBox');
  if (metricsEl && m) {
    metricsEl.innerHTML = `
      <span>BMI <strong>${m.bmi}</strong></span>
      <span>Vai <strong>${m.shoulderCm}</strong>cm</span>
      <span>Ngực <strong>${m.chestCm}</strong>cm</span>
      <span>Eo <strong>${m.waistCm}</strong>cm</span>
      <span>Hông <strong>${m.hipCm}</strong>cm</span>
    `;
  }
}

function getVariant(slotObj) {
  const p = slotObj.product;
  if (!p?.bienThes?.length) return null;
  return p.bienThes.find((b) =>
    (!slotObj.colorName || b.mauSac === slotObj.colorName) &&
    (!slotObj.sizeCode || b.kichThuoc.toUpperCase() === slotObj.sizeCode.toUpperCase())
  ) || p.bienThes.find((b) => !slotObj.colorName || b.mauSac === slotObj.colorName) || p.bienThes[0];
}

async function equipSlotOn3D(slot) {
  if (!studio) return;
  const slotObj = worn[slot];
  if (!slotObj?.product) return;
  const p = slotObj.product;
  const v = getVariant(slotObj);
  await studio.equipGarment({
    slot,
    baseMeshCode: p.maPhoi3D || (slot === 'bottom' ? 'Bottom_Jeans' : slot === 'full_body' ? 'Full_Dress' : 'Top_TShirt'),
    colorHex: v?.maMauHex || '#F8FAFC',
    textureUrl: v?.anhTextureVaiUrl || null,
    fabricType: p.chatLieuVai3D || 'cotton',
    customGlbUrl: p.customGlbUrl || null
  });
}

async function selectProductForSlot(slot, product) {
  if (slot === 'full_body') {
    worn.top.product = null;
    worn.bottom.product = null;
  } else {
    worn.full_body.product = null;
  }
  worn[slot] = {
    product,
    colorName: product.bienThes?.[0]?.mauSac || null,
    sizeCode: null,
    fitResult: null
  };
  await equipSlotOn3D(slot);
  if (slot !== 'full_body') {
    const other = slot === 'top' ? 'bottom' : 'top';
    if (!worn[other].product) {
      const fallback = catalog.find((p) => p.viTriMac3D === other);
      if (fallback) {
        worn[other] = { product: fallback, colorName: fallback.bienThes?.[0]?.mauSac || null, sizeCode: null, fitResult: null };
        await equipSlotOn3D(other);
      }
    }
  }
  recalcAllFits();
  renderWornOutfitPanel();
  renderCatalogGrid();
}

function recalcAllFits() {
  for (const slot of ['top', 'bottom', 'full_body']) {
    const sObj = worn[slot];
    if (!sObj.product) continue;
    sObj.fitResult = evaluateGarmentSizes(
      bodyState.measurements,
      sObj.product.bangKichCos || [],
      sObj.product.viTriMac3D || slot,
      sObj.product.doCoGianVai ?? 5
    );
    if (!sObj.sizeCode || !sObj.fitResult.evaluations[sObj.sizeCode]) {
      sObj.sizeCode = sObj.fitResult.recommendedSize;
    }
  }
  updateHeatmapIfEnabled();
}

function updateHeatmapIfEnabled() {
  const hmToggle = document.getElementById('out3dHeatmapToggle');
  if (!studio || !hmToggle) return;
  if (!hmToggle.checked) {
    studio.setFitHeatmap(false);
    return;
  }
  const activeSlots = worn.full_body.product ? ['full_body'] : ['top', 'bottom'];
  let worstColor = '#10B981';
  for (const s of activeSlots) {
    const sObj = worn[s];
    const ev = sObj.fitResult?.evaluations?.[sObj.sizeCode];
    if (ev?.overallColor === '#EF4444') { worstColor = '#EF4444'; break; }
    if (ev?.overallColor === '#F59E0B') worstColor = '#F59E0B';
  }
  studio.setFitHeatmap(true, worstColor);
}

function renderCatalogGrid() {
  const grid = document.getElementById('out3dCatalogGrid');
  if (!grid) return;
  const filtered = catalog.filter((p) => (p.viTriMac3D || 'top') === activeCatalogSlot);
  if (filtered.length === 0) {
    grid.innerHTML = `<div class="text-muted small p-3 text-center">Chưa có sản phẩm thuộc nhóm này.</div>`;
    return;
  }
  grid.innerHTML = '';
  filtered.forEach((p) => {
    const isWearing = worn[activeCatalogSlot]?.product?.maSanPham === p.maSanPham;
    const card = document.createElement('div');
    card.className = `d-flex align-items-center gap-2 p-2 rounded border mb-2 bg-white ${isWearing ? 'border-dark border-2 shadow-sm' : ''}`;
    card.style.cursor = 'pointer';
    card.innerHTML = `
      <img src="${p.hinhAnh}" alt="${p.tenSanPham}" class="rounded border object-fit-cover flex-shrink-0" style="width:46px;height:46px;" onerror="this.src='https://pzhiqmhnrmgklkeyxckq.supabase.co/storage/v1/object/public/annguyen/images/no-image.png'" />
      <div class="flex-grow-1 min-width-0">
        <div class="fw-bold text-truncate" style="font-size:12px;">${p.tenSanPham}</div>
        <div class="d-flex align-items-center justify-content-between">
          <span class="text-danger fw-bold" style="font-size:11.5px;">${Number(p.gia).toLocaleString('vi-VN')} ₫</span>
          <span class="badge bg-light text-dark border" style="font-size:9.5px;">${p.formDang3D || 'regular'}</span>
        </div>
      </div>
    `;
    card.onclick = () => selectProductForSlot(activeCatalogSlot, p);
    grid.appendChild(card);
  });
}

function renderWornOutfitPanel() {
  const wrap = document.getElementById('out3dWornList');
  const totalEl = document.getElementById('out3dTotalPrice');
  if (!wrap) return;

  const activeSlots = worn.full_body.product ? ['full_body'] : ['top', 'bottom'];
  const slotLabels = { top: 'Áo đang mặc', bottom: 'Quần đang mặc', full_body: 'Đầm / Bộ đang mặc' };
  wrap.innerHTML = '';
  let total = 0;

  activeSlots.forEach((slot) => {
    const sObj = worn[slot];
    if (!sObj.product) return;
    const p = sObj.product;
    const variant = getVariant(sObj);
    total += Number(variant?.gia || p.gia || 0);

    const uniqueColors = [];
    const seenC = new Set();
    for (const bt of (p.bienThes || [])) {
      if (!seenC.has(bt.mauSac)) { seenC.add(bt.mauSac); uniqueColors.push(bt); }
    }

    const ev = sObj.fitResult?.evaluations?.[sObj.sizeCode];
    const rec = sObj.fitResult?.recommendedSize || 'M';
    const sizeKeys = Object.keys(sObj.fitResult?.evaluations || {});

    const box = document.createElement('div');
    box.className = 'p-2 rounded border bg-light mb-2';
    box.innerHTML = `
      <div class="d-flex justify-content-between align-items-center mb-1">
        <span class="text-uppercase fw-bold text-muted" style="font-size:10px;">${slotLabels[slot]}</span>
        <span class="badge bg-warning text-dark" style="font-size:9.5px;">Gợi ý: ${rec}</span>
      </div>
      <div class="fw-bold text-truncate mb-1" style="font-size:12.5px;">${p.tenSanPham}</div>
      <div class="d-flex flex-wrap gap-1 mb-2" data-color-row="${slot}"></div>
      <div class="d-flex flex-wrap gap-1 mb-2" data-size-row="${slot}"></div>
      <div class="d-flex flex-wrap gap-1" style="font-size:10.5px;">
        ${(ev?.zoneDetails || []).map((z) => `<span class="badge text-white" style="background:${z.color};">${z.label}: ${z.badge}</span>`).join('')}
      </div>
    `;

    const colorRow = box.querySelector(`[data-color-row="${slot}"]`);
    uniqueColors.forEach((c) => {
      const cb = document.createElement('button');
      cb.type = 'button';
      cb.className = `btn btn-xs px-2 py-0 border ${c.mauSac === sObj.colorName ? 'border-dark fw-bold bg-white' : 'bg-transparent'}`;
      cb.style.fontSize = '10.5px';
      cb.innerHTML = `<span class="rounded-circle d-inline-block me-1 border" style="width:9px;height:9px;background:${c.maMauHex};"></span>${c.mauSac}`;
      cb.onclick = async () => {
        sObj.colorName = c.mauSac;
        await equipSlotOn3D(slot);
        renderWornOutfitPanel();
      };
      colorRow.appendChild(cb);
    });

    const sizeRow = box.querySelector(`[data-size-row="${slot}"]`);
    sizeKeys.forEach((sz) => {
      const sev = sObj.fitResult.evaluations[sz];
      const sb = document.createElement('button');
      sb.type = 'button';
      sb.className = `btn btn-sm py-0 px-2 ${sz === sObj.sizeCode ? 'btn-dark' : 'btn-outline-secondary'}`;
      sb.style.fontSize = '11px';
      sb.innerHTML = `${sz} <span class="d-inline-block rounded-circle" style="width:6px;height:6px;background:${sev.overallColor};"></span>`;
      sb.onclick = () => {
        sObj.sizeCode = sz;
        updateHeatmapIfEnabled();
        renderWornOutfitPanel();
      };
      sizeRow.appendChild(sb);
    });

    wrap.appendChild(box);
  });

  if (totalEl) totalEl.textContent = `${total.toLocaleString('vi-VN')} ₫`;
}

async function applyMorphsAndSync(reloadAvatar = false) {
  if (!studio) return;
  if (reloadAvatar) {
    await studio.loadAvatar(bodyState.gender);
    if (worn.full_body.product) await equipSlotOn3D('full_body');
    else {
      if (worn.top.product) await equipSlotOn3D('top');
      if (worn.bottom.product) await equipSlotOn3D('bottom');
    }
  }
  studio.applyBodyProfile({
    heightCm: bodyState.heightCm,
    morphTargets: bodyState.morphTargets,
    skinHex: bodyState.skinHex
  });
  recalcAllFits();
  renderWornOutfitPanel();
}

async function initOutfitStudio3D() {
  const wrap = document.getElementById('outfit3dCanvasWrap');
  if (!wrap) return;

  studio = new FittingRoom3D(wrap);

  const [profileRes, catalogRes, presetsRes] = await Promise.allSettled([
    fetch('/api/tryon3d/body-profile', { cache: 'no-store' }).then((r) => r.json()),
    fetch('/api/tryon3d/catalog', { cache: 'no-store' }).then((r) => r.json()),
    fetch('/samples/tryon/presets.json').then((r) => r.json())
  ]);

  if (profileRes.status === 'fulfilled' && profileRes.value?.success && profileRes.value.profile) {
    const p = profileRes.value.profile;
    let morphs = bodyState.morphTargets;
    try { if (p.morphTargetsJson) morphs = JSON.parse(p.morphTargetsJson); } catch { /* ignore */ }
    bodyState.gender = p.gioiTinh === 'female' ? 'female' : 'male';
    bodyState.heightCm = Number(p.chieuCaoCm) || 170;
    bodyState.weightKg = Number(p.canNangKg) || 65;
    bodyState.skinHex = p.maMauDaHex || '#E5B89B';
    bodyState.nguonDuLieu = p.nguonDuLieu || 'default';
    bodyState.morphTargets = morphs;
    bodyState.measurements = {
      heightCm: bodyState.heightCm,
      weightKg: bodyState.weightKg,
      bmi: Number((bodyState.weightKg / Math.pow(bodyState.heightCm / 100, 2)).toFixed(1)),
      shoulderCm: Number(p.rongVaiCm) || 42,
      chestCm: Number(p.vongNgucCm) || 92,
      waistCm: Number(p.vongEoCm) || 76,
      hipCm: Number(p.vongHongCm) || 94
    };
  }

  if (catalogRes.status === 'fulfilled' && catalogRes.value?.success) {
    catalog = catalogRes.value.products || [];
  }

  const presets = (presetsRes.status === 'fulfilled' && Array.isArray(presetsRes.value)) ? presetsRes.value : [];
  const presetsWrap = document.getElementById('out3dPresetsWrap');
  if (presetsWrap) {
    presetsWrap.innerHTML = '';
    presets.forEach((p) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'btn btn-outline-dark btn-sm flex-fill';
      btn.style.fontSize = '10.5px';
      btn.innerHTML = `<div class="fw-bold">${p.name}</div><div class="text-muted" style="font-size:9.5px;">${p.subtitle}</div>`;
      btn.onclick = async () => {
        const prevGender = bodyState.gender;
        bodyState.gender = p.gender || bodyState.gender;
        bodyState.heightCm = p.heightCm;
        bodyState.weightKg = p.weightKg;
        bodyState.skinHex = p.skinHex || '#E5B89B';
        bodyState.morphTargets = { ...p.morphTargets };
        bodyState.measurements = {
          heightCm: p.heightCm,
          weightKg: p.weightKg,
          bmi: Number((p.weightKg / Math.pow(p.heightCm / 100, 2)).toFixed(1)),
          shoulderCm: p.shoulderCm,
          chestCm: p.chestCm,
          waistCm: p.waistCm,
          hipCm: p.hipCm
        };
        bodyState.nguonDuLieu = 'slider';
        lastRatios = null;
        syncSlidersUI();
        await applyMorphsAndSync(prevGender !== bodyState.gender);
      };
      presetsWrap.appendChild(btn);
    });
  }

  await studio.loadAvatar(bodyState.gender);
  syncSlidersUI();

  // Mặc phối mặc định hoặc theo ?topId=...&bottomId=...
  const params = new URLSearchParams(window.location.search);
  const topIdParam = Number(params.get('topId') || 0);
  const bottomIdParam = Number(params.get('bottomId') || 0);

  const initialTop = catalog.find((p) => p.maSanPham === topIdParam) || catalog.find((p) => p.viTriMac3D === 'top');
  const initialBottom = catalog.find((p) => p.maSanPham === bottomIdParam) || catalog.find((p) => p.viTriMac3D === 'bottom');
  if (initialTop?.viTriMac3D === 'full_body') {
    worn.full_body = { product: initialTop, colorName: initialTop.bienThes?.[0]?.mauSac || null, sizeCode: null, fitResult: null };
    await equipSlotOn3D('full_body');
  } else {
    if (initialTop) {
      worn.top = { product: initialTop, colorName: initialTop.bienThes?.[0]?.mauSac || null, sizeCode: null, fitResult: null };
      await equipSlotOn3D('top');
    }
    if (initialBottom) {
      worn.bottom = { product: initialBottom, colorName: initialBottom.bienThes?.[0]?.mauSac || null, sizeCode: null, fitResult: null };
      await equipSlotOn3D('bottom');
    }
  }

  await applyMorphsAndSync(false);
  renderCatalogGrid();
  bindEvents();
}

function bindEvents() {
  document.querySelectorAll('[data-out3d-gender]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const g = btn.getAttribute('data-out3d-gender');
      if (g && g !== bodyState.gender) {
        bodyState.gender = g;
        syncSlidersUI();
        await applyMorphsAndSync(true);
      }
    });
  });

  document.querySelectorAll('[data-out3d-slot]').forEach((btn) => {
    btn.addEventListener('click', () => {
      activeCatalogSlot = btn.getAttribute('data-out3d-slot') || 'top';
      document.querySelectorAll('[data-out3d-slot]').forEach((b) => {
        const active = b === btn;
        b.classList.toggle('btn-dark', active);
        b.classList.toggle('btn-outline-dark', !active);
      });
      renderCatalogGrid();
    });
  });

  const onHWChange = async () => {
    const h = Number(document.getElementById('out3dHeight')?.value || 170);
    const w = Number(document.getElementById('out3dWeight')?.value || 65);
    const res = computeAnthropometrics(h, w, lastRatios);
    bodyState.heightCm = h;
    bodyState.weightKg = w;
    bodyState.measurements = res.measurements;
    bodyState.morphTargets = res.morphTargets;
    bodyState.skinHex = res.skinHex;
    bodyState.nguonDuLieu = 'slider';
    syncSlidersUI();
    await applyMorphsAndSync(false);
  };
  document.getElementById('out3dHeight')?.addEventListener('input', onHWChange);
  document.getElementById('out3dWeight')?.addEventListener('input', onHWChange);

  const morphInputs = [
    ['out3dMorphFat', 'Fat'],
    ['out3dMorphThin', 'Thin'],
    ['out3dMorphShoulder', 'ShoulderWidth'],
    ['out3dMorphChest', 'ChestSize'],
    ['out3dMorphWaist', 'WaistWidth'],
    ['out3dMorphHip', 'HipWidth']
  ];
  morphInputs.forEach(([elId, key]) => {
    document.getElementById(elId)?.addEventListener('input', async (e) => {
      bodyState.morphTargets[key] = Number(e.target.value);
      bodyState.nguonDuLieu = 'slider';
      // Ước lượng lại số đo cm theo morph sliders
      bodyState.measurements.shoulderCm = Number((38 + bodyState.morphTargets.ShoulderWidth * 12).toFixed(1));
      bodyState.measurements.chestCm = Number((84 + bodyState.morphTargets.ChestSize * 30 + bodyState.morphTargets.Fat * 6).toFixed(1));
      bodyState.measurements.waistCm = Number((68 + bodyState.morphTargets.WaistWidth * 32 + bodyState.morphTargets.Fat * 8).toFixed(1));
      bodyState.measurements.hipCm = Number((86 + bodyState.morphTargets.HipWidth * 28 + bodyState.morphTargets.Fat * 6).toFixed(1));
      syncSlidersUI();
      await applyMorphsAndSync(false);
    });
  });

  document.getElementById('out3dPhotoInput')?.addEventListener('change', (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const statusEl = document.getElementById('out3dScanStatus');
    const canvas = document.getElementById('out3dOverlayCanvas');
    if (statusEl) statusEl.innerHTML = '<span class="text-primary"><i class="fas fa-spinner fa-spin me-1"></i>AI đang phân tích dáng người...</span>';

    const img = new Image();
    img.onload = async () => {
      try {
        const res = await analyzeFullBodyPhoto(img, canvas, bodyState.heightCm, bodyState.weightKg);
        lastRatios = res.baseRatios;
        bodyState.measurements = res.measurements;
        bodyState.morphTargets = res.morphTargets;
        bodyState.skinHex = res.skinHex;
        bodyState.nguonDuLieu = 'ai_scan';
        canvas?.classList.remove('d-none');
        syncSlidersUI();
        await applyMorphsAndSync(false);
        if (statusEl) statusEl.innerHTML = '<span class="text-success fw-bold"><i class="fas fa-check-circle me-1"></i>Quét AI hoàn tất!</span>';
      } catch (err) {
        if (statusEl) statusEl.innerHTML = `<span class="text-danger">${err?.message || 'Lỗi phân tích ảnh.'}</span>`;
      } finally {
        URL.revokeObjectURL(img.src);
      }
    };
    img.src = URL.createObjectURL(file);
  });

  document.getElementById('out3dSaveProfileBtn')?.addEventListener('click', async () => {
    const m = bodyState.measurements;
    const res = await fetch('/api/tryon3d/body-profile', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        gioiTinh: bodyState.gender,
        chieuCaoCm: bodyState.heightCm,
        canNangKg: bodyState.weightKg,
        rongVaiCm: m.shoulderCm,
        vongNgucCm: m.chestCm,
        vongEoCm: m.waistCm,
        vongHongCm: m.hipCm,
        maMauDaHex: bodyState.skinHex,
        morphTargetsJson: JSON.stringify(bodyState.morphTargets),
        nguonDuLieu: bodyState.nguonDuLieu
      })
    });
    const data = await res.json();
    if (typeof showCartToast === 'function') showCartToast(data?.message || 'Đã lưu số đo!', Boolean(data?.success));
  });

  document.querySelectorAll('[data-out3d-cam]').forEach((btn) => {
    btn.addEventListener('click', () => studio?.setCameraPreset(btn.getAttribute('data-out3d-cam')));
  });
  document.querySelectorAll('[data-out3d-skinmode]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const mode = btn.getAttribute('data-out3d-skinmode') || 'skin';
      studio?.setMannequinMode(mode);
      document.querySelectorAll('[data-out3d-skinmode]').forEach((b) => {
        const active = b === btn;
        b.classList.toggle('btn-dark', active);
        b.classList.toggle('btn-outline-dark', !active);
      });
    });
  });
  document.getElementById('out3dAutoRotate')?.addEventListener('change', (e) => studio?.setAutoRotate(e.target.checked));
  document.getElementById('out3dHeatmapToggle')?.addEventListener('change', () => updateHeatmapIfEnabled());
  document.getElementById('out3dScreenshotBtn')?.addEventListener('click', () => studio?.downloadScreenshot('mix-match-3d.png'));

  document.getElementById('out3dBuyAllBtn')?.addEventListener('click', async () => {
    const activeSlots = worn.full_body.product ? ['full_body'] : ['top', 'bottom'];
    const items = [];
    for (const slot of activeSlots) {
      const v = getVariant(worn[slot]);
      if (v?.maBienThe > 0) items.push({ maBienThe: v.maBienThe, soLuong: 1 });
    }
    if (items.length === 0) {
      alert('Vui lòng chọn ít nhất 1 sản phẩm trên Ma-nơ-canh.');
      return;
    }

    const btn = document.getElementById('out3dBuyAllBtn');
    if (btn) btn.disabled = true;
    try {
      const res = await fetch('/api/tryon3d/add-outfit', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(items)
      });
      const data = await res.json();
      if (data.success) {
        if (typeof showCartToast === 'function') showCartToast(data.message, true);
        if (typeof updateCartBadge === 'function') updateCartBadge(data.cartCount);
      } else if (data.redirectUrl) {
        if (typeof showCartToast === 'function') showCartToast(data.message, false);
        setTimeout(() => { window.location.href = data.redirectUrl; }, 1200);
      } else {
        alert(data.message || 'Không thể thêm bộ đồ vào giỏ.');
      }
    } finally {
      if (btn) btn.disabled = false;
    }
  });
}

document.addEventListener('DOMContentLoaded', initOutfitStudio3D);

import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

const glbBufferCache = new Map();
const imageColorCache = new Map();

function normalizeViText(str = '') {
  return String(str || '').toLowerCase().replace(/đ/g, 'd').normalize('NFD').replace(/[\u0300-\u036f]/g, '');
}

function inferColorHexFromProductName(name = '') {
  const n = normalizeViText(name);
  const rules = [
    ['xam sang', '#D1D5DB'], ['ghi sang', '#D1D5DB'], ['xam', '#B8BEC8'], ['ghi', '#9CA3AF'],
    ['xanh navy', '#1E3A5F'], ['navy', '#1E3A5F'], ['xanh than', '#1B2A4A'],
    ['xanh jean', '#3B6EA5'], ['denim', '#3B6EA5'], ['xanh duong', '#2563EB'], ['xanh baby', '#93C5FD'],
    ['xanh reu', '#3F6212'], ['olive', '#4D7C0F'], ['xanh la', '#15803D'],
    ['trang kem', '#F5F2EB'], ['trang', '#F8FAFC'], ['white', '#F8FAFC'],
    ['den', '#1F242D'], ['black', '#1F242D'],
    ['do do', '#7F1D1D'], ['burgundy', '#7F1D1D'], ['do', '#DC2626'],
    ['hong', '#EC4899'], ['nau bo', '#9A5B25'], ['nau', '#6B4423'],
    ['be', '#E8DCC4'], ['beige', '#E8DCC4'], ['kem', '#EFE6D5'],
    ['vang', '#EAB308'], ['cam', '#EA580C'], ['tim', '#7C3AED']
  ];
  for (const [kw, hex] of rules) {
    if (n.includes(kw)) return hex;
  }
  return null;
}

async function sampleProductImageHex(imageUrl) {
  if (!imageUrl || imageUrl.includes('no-image.png')) return null;
  if (imageColorCache.has(imageUrl)) return imageColorCache.get(imageUrl);
  const promise = new Promise((resolve) => {
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => {
      try {
        const w = 48, h = 48;
        const c = document.createElement('canvas');
        c.width = w; c.height = h;
        const ctx = c.getContext('2d', { willReadFrequently: true });
        ctx.drawImage(img, 0, 0, w, h);
        const data = ctx.getImageData(10, 10, 28, 28).data;
        let rSum = 0, gSum = 0, bSum = 0, count = 0;
        for (let i = 0; i < data.length; i += 4) {
          const r = data[i], g = data[i + 1], b = data[i + 2], a = data[i + 3];
          if (a < 180) continue;
          // Ignore near-pure-white studio backdrop
          if (r > 240 && g > 240 && b > 240) continue;
          rSum += r; gSum += g; bSum += b; count++;
        }
        if (count < 10) { resolve(null); return; }
        const toHex = (v) => Math.min(255, Math.max(0, Math.round(v / count))).toString(16).padStart(2, '0');
        resolve(`#${toHex(rSum)}${toHex(gSum)}${toHex(bSum)}`);
      } catch {
        resolve(null);
      }
    };
    img.onerror = () => resolve(null);
    img.src = imageUrl;
  });
  const res = await promise;
  imageColorCache.set(imageUrl, res);
  return res;
}

const FABRIC_PBR = {
  cotton:  { roughness: 0.86, metalness: 0.00, bumpScale: 0.0045 },
  denim:   { roughness: 0.92, metalness: 0.00, bumpScale: 0.0075 },
  wool:    { roughness: 0.95, metalness: 0.00, bumpScale: 0.0095 },
  silk:    { roughness: 0.28, metalness: 0.06, bumpScale: 0.0018 },
  leather: { roughness: 0.40, metalness: 0.08, bumpScale: 0.0065 }
};

function createProceduralFabricBumpTexture(fabricType = 'cotton') {
  const size = 128;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');

  ctx.fillStyle = '#808080';
  ctx.fillRect(0, 0, size, size);

  if (fabricType === 'denim') {
    ctx.strokeStyle = '#d4d4d4';
    ctx.lineWidth = 3;
    for (let i = -size; i < size * 2; i += 8) {
      ctx.beginPath(); ctx.moveTo(i, 0); ctx.lineTo(i + size, size); ctx.stroke();
    }
    ctx.strokeStyle = '#3f3f3f';
    ctx.lineWidth = 1.5;
    for (let i = -size; i < size * 2; i += 8) {
      ctx.beginPath(); ctx.moveTo(i + 4, 0); ctx.lineTo(i + size + 4, size); ctx.stroke();
    }
  } else if (fabricType === 'wool') {
    ctx.lineWidth = 2.5;
    for (let y = 0; y < size; y += 10) {
      for (let x = 0; x < size; x += 12) {
        ctx.strokeStyle = '#e5e5e5';
        ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + 6, y + 8); ctx.lineTo(x + 12, y); ctx.stroke();
        ctx.strokeStyle = '#404040';
        ctx.beginPath(); ctx.moveTo(x, y + 3); ctx.lineTo(x + 6, y + 11); ctx.lineTo(x + 12, y + 3); ctx.stroke();
      }
    }
  } else if (fabricType === 'leather') {
    for (let y = 0; y < size; y += 8) {
      for (let x = 0; x < size; x += 8) {
        const jx = ((x * 17 + y * 31) % 5) - 2;
        const jy = ((x * 29 + y * 13) % 5) - 2;
        const grad = ctx.createRadialGradient(x + 4 + jx, y + 4 + jy, 0.5, x + 4 + jx, y + 4 + jy, 4.2);
        grad.addColorStop(0, '#dfdfdf');
        grad.addColorStop(1, '#4a4a4a');
        ctx.fillStyle = grad;
        ctx.beginPath();
        ctx.arc(x + 4 + jx, y + 4 + jy, 4.2, 0, Math.PI * 2);
        ctx.fill();
      }
    }
  } else if (fabricType === 'silk') {
    for (let y = 0; y < size; y += 2) {
      ctx.fillStyle = (y % 4 === 0) ? '#9a9a9a' : '#747474';
      ctx.fillRect(0, y, size, 1);
    }
  } else {
    // cotton plain weave
    for (let y = 0; y < size; y += 4) {
      for (let x = 0; x < size; x += 4) {
        const alt = ((x + y) / 4) % 2 === 0;
        ctx.fillStyle = alt ? '#b8b8b8' : '#585858';
        ctx.fillRect(x, y, 3, 3);
      }
    }
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(16, 16);
  tex.needsUpdate = true;
  return tex;
}

function createSkinMicroPoreNormalTexture() {
  const size = 256;
  const data = new Uint8Array(size * size * 4);
  // Deterministic procedural micro-pore skin heightfield -> tangent-space normal map
  const h = new Float32Array(size * size);
  let seed = 1337;
  const rand = () => {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    return seed / 4294967296;
  };
  for (let i = 0; i < size * size; i++) {
    const r = rand();
    // Subtle pores + micro grain
    h[i] = (r < 0.08 ? -0.65 : (r - 0.5) * 0.35);
  }
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const xm = (x - 1 + size) % size;
      const xp = (x + 1) % size;
      const ym = (y - 1 + size) % size;
      const yp = (y + 1) % size;
      const dx = (h[y * size + xp] - h[y * size + xm]) * 0.65;
      const dy = (h[yp * size + x] - h[ym * size + x]) * 0.65;
      const len = Math.hypot(-dx, -dy, 1.0) || 1.0;
      const nx = (-dx / len) * 0.5 + 0.5;
      const ny = (-dy / len) * 0.5 + 0.5;
      const nz = (1.0 / len) * 0.5 + 0.5;
      const idx = (y * size + x) * 4;
      data[idx] = Math.round(nx * 255);
      data[idx + 1] = Math.round(ny * 255);
      data[idx + 2] = Math.round(nz * 255);
      data[idx + 3] = 255;
    }
  }
  const tex = new THREE.DataTexture(data, size, size, THREE.RGBAFormat);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(28, 28);
  tex.needsUpdate = true;
  return tex;
}

function createRadialStudioBackdropTexture(centerHex = '#E8EDF4', edgeHex = '#BCC6D4') {
  const size = 512;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  const grad = ctx.createRadialGradient(size * 0.5, size * 0.44, size * 0.06, size * 0.5, size * 0.5, size * 0.72);
  grad.addColorStop(0, centerHex);
  grad.addColorStop(1, edgeHex);
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, size, size);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

export class FittingRoom3D {
  constructor(containerEl) {
    this.container = containerEl;
    this.scene = new THREE.Scene();
    this.studioTheme = 'light';
    this.lightBackdropTex = createRadialStudioBackdropTexture('#E8EDF4', '#BCC6D4');
    this.darkBackdropTex = createRadialStudioBackdropTexture('#2B3548', '#1E2430');
    this.scene.background = this.lightBackdropTex;

    const initW = Math.max(300, containerEl.clientWidth || 480);
    const initH = Math.max(380, containerEl.clientHeight || 560);

    this.camera = new THREE.PerspectiveCamera(34, initW / initH, 0.1, 40);
    this.camera.position.set(0, 1.05, 3.05);

    containerEl.innerHTML = '';
    if (getComputedStyle(containerEl).position === 'static') {
      containerEl.style.position = 'relative';
    }

    const probeCanvas = document.createElement('canvas');
    const hasGl = Boolean(
      window.WebGLRenderingContext &&
      (probeCanvas.getContext('webgl2') || probeCanvas.getContext('webgl') || probeCanvas.getContext('experimental-webgl'))
    );

    this.webglSupported = false;
    this._contextLost = false;
    this.renderer = null;
    if (hasGl) {
      try {
        this.renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
        this.webglSupported = true;
      } catch {
        this.renderer = null;
        this.webglSupported = false;
      }
    }

    this.errorOverlay = document.createElement('div');
    this.errorOverlay.style.cssText = 'position:absolute;inset:0;display:none;flex-direction:column;align-items:center;justify-content:center;padding:20px;text-align:center;background:rgba(248,250,252,0.95);z-index:30;';
    containerEl.appendChild(this.errorOverlay);

    if (!this.webglSupported || !this.renderer) {
      this._disposed = false;
      this.slotMeshes = {
        top: ['Top_TShirt', 'Top_Polo', 'Top_Shirt', 'Top_Hoodie'],
        bottom: ['Bottom_Jeans', 'Bottom_Trousers', 'Bottom_Shorts'],
        full_body: ['Full_Dress']
      };
      this.customMeshes = new Map();
      this.originalStyles = new Map();
      this.bumpTextures = new Map();
      this._showWebGLError(
        'Trình duyệt chưa hỗ trợ hoặc đang tắt tăng tốc đồ họa WebGL.',
        'Vui lòng bật Hardware Acceleration trong cài đặt trình duyệt hoặc bấm tải lại khung 3D.'
      );
      return;
    }

    this.renderer.setSize(initW, initH);
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 0.96;
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.domElement.addEventListener('webglcontextlost', (e) => {
      e.preventDefault();
      this._contextLost = true;
      this._showWebGLError(
        'Kết nối đồ họa 3D tạm thời bị gián đoạn (WebGL Context Lost).',
        'Bấm nút bên dưới để khôi phục Ma-nơ-canh 3D.'
      );
    });
    this.renderer.domElement.addEventListener('webglcontextrestored', () => {
      this._contextLost = false;
      this._hideWebGLError();
    });
    containerEl.appendChild(this.renderer.domElement);

    this.loadingOverlay = document.createElement('div');
    this.loadingOverlay.style.cssText = 'position:absolute;inset:0;display:none;flex-direction:column;align-items:center;justify-content:center;background:rgba(241,245,249,0.82);backdrop-filter:blur(4px);z-index:20;pointer-events:none;transition:opacity 0.25s ease;';
    this.loadingOverlay.innerHTML = `
      <div style="width:220px;max-width:80%;text-align:center;background:#fff;padding:14px 16px;border-radius:14px;box-shadow:0 10px 25px rgba(15,23,42,0.12);border:1px solid #e2e8f0;">
        <div class="d-flex justify-content-between align-items-center mb-2" style="font-size:11.5px;font-weight:700;color:#0f172a;">
          <span data-load-label>Đang tải Ma-nơ-canh 3D...</span>
          <span data-load-pct>0%</span>
        </div>
        <div style="width:100%;height:7px;background:#e2e8f0;border-radius:99px;overflow:hidden;">
          <div data-load-bar style="width:0%;height:100%;background:linear-gradient(90deg,#0f172a,#3b82f6);transition:width 0.12s linear;"></div>
        </div>
      </div>
    `;
    containerEl.appendChild(this.loadingOverlay);

    const pmrem = new THREE.PMREMGenerator(this.renderer);
    this.pmrem = pmrem;
    this.scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    this.scene.environmentIntensity = 0.55;

    // Cinematic AAA 3-Point Studio Lighting + high-res finger shadow frustum
    const ambientLight = new THREE.AmbientLight(0xffffff, 0.22);

    const keyLight = new THREE.DirectionalLight(0xFFF4E6, 1.85);
    keyLight.position.set(2.2, 3.2, 2.5);
    keyLight.castShadow = true;
    keyLight.shadow.mapSize.set(2048, 2048);
    keyLight.shadow.camera.near = 0.5;
    keyLight.shadow.camera.far = 10;
    keyLight.shadow.camera.left = -0.85;
    keyLight.shadow.camera.right = 0.85;
    keyLight.shadow.camera.top = 1.85;
    keyLight.shadow.camera.bottom = -0.1;
    keyLight.shadow.bias = -0.0003;
    keyLight.shadow.normalBias = 0.012;

    const fillLight = new THREE.DirectionalLight(0xC7D2FE, 0.45);
    fillLight.position.set(-2.4, 1.9, 2.0);

    const rimLight = new THREE.DirectionalLight(0xFFFFFF, 1.35);
    rimLight.position.set(0.2, 2.5, -2.6);

    const hemiLight = new THREE.HemisphereLight(0xf8fafc, 0x64748b, 0.18);
    this.scene.add(ambientLight, keyLight, fillLight, rimLight, hemiLight);

    // Bục tròn Studio dưới chân nhận bóng đổ mềm
    const pedestalGeo = new THREE.CylinderGeometry(0.56, 0.60, 0.032, 64);
    this.pedestalMat = new THREE.MeshStandardMaterial({
      color: 0xe2e8f0,
      roughness: 0.72,
      metalness: 0.06
    });
    const pedestal = new THREE.Mesh(pedestalGeo, this.pedestalMat);
    pedestal.position.y = -0.016;
    pedestal.receiveShadow = true;
    this.scene.add(pedestal);

    const ringGeo = new THREE.RingGeometry(0.51, 0.535, 64);
    ringGeo.rotateX(-Math.PI / 2);
    this.ringMat = new THREE.MeshBasicMaterial({ color: 0x94a3b8, transparent: true, opacity: 0.45 });
    const ring = new THREE.Mesh(ringGeo, this.ringMat);
    ring.position.y = 0.001;
    this.scene.add(ring);

    this.skinPoreNormalMap = createSkinMicroPoreNormalTexture();

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.target.set(0, 0.92, 0);
    this.controls.enablePan = false;
    this.controls.minDistance = 1.35;
    this.controls.maxDistance = 4.2;
    this.controls.update();

    this.gltfLoader = new GLTFLoader();
    this.texLoader = new THREE.TextureLoader();
    this.bumpTextures = new Map();
    this.avatarRoot = null;
    this.currentGender = null;
    this.mannequinMode = 'skin'; // 'skin' | 'porcelain'
    this.heatmapEnabled = false;
    this.autoRotate = false;
    this.originalStyles = new Map();
    this.customMeshes = new Map();
    this.lastBodyProfile = { heightCm: 170, morphTargets: {}, skinHex: '#E5B89B' };
    this.clock = new THREE.Clock();

    this.slotMeshes = {
      top: ['Top_TShirt', 'Top_Polo', 'Top_Shirt', 'Top_Hoodie'],
      bottom: ['Bottom_Jeans', 'Bottom_Trousers', 'Bottom_Shorts'],
      full_body: ['Full_Dress']
    };

    // Tự động co giãn Canvas ngay khi Bootstrap Modal mở ra (từ 0px -> kích thước thật)
    this.resizeObserver = new ResizeObserver((entries) => {
      for (const entry of entries) {
        const { width, height } = entry.contentRect;
        if (width > 20 && height > 20) {
          this.camera.aspect = width / height;
          this.camera.updateProjectionMatrix();
          this.renderer.setSize(width, height);
        }
      }
    });
    this.resizeObserver.observe(containerEl);
    this._disposed = false;
    this._tick();
  }

  _showWebGLError(title, detail = '') {
    if (!this.errorOverlay) return;
    this.errorOverlay.style.display = 'flex';
    this.errorOverlay.innerHTML = `
      <div style="max-width:340px;background:#fff;border:1px solid #e2e8f0;border-radius:14px;padding:18px;box-shadow:0 10px 25px rgba(15,23,42,0.08);">
        <div class="fw-bold text-dark mb-1" style="font-size:13.5px;"><i class="fas fa-exclamation-triangle text-warning me-1"></i>${title}</div>
        ${detail ? `<div class="text-muted mb-3" style="font-size:12px;">${detail}</div>` : ''}
        <button type="button" data-webgl-reload class="btn btn-dark btn-sm fw-bold px-3">
          <i class="fas fa-rotate-right me-1"></i>Tải lại khung 3D
        </button>
      </div>
    `;
    this.errorOverlay.querySelector('[data-webgl-reload]')?.addEventListener('click', () => {
      window.location.reload();
    });
  }

  _hideWebGLError() {
    if (this.errorOverlay) {
      this.errorOverlay.style.display = 'none';
    }
  }

  _getBumpTexture(fabricType) {
    const key = FABRIC_PBR[fabricType] ? fabricType : 'cotton';
    if (!this.bumpTextures.has(key)) {
      this.bumpTextures.set(key, createProceduralFabricBumpTexture(key));
    }
    return this.bumpTextures.get(key);
  }

  _forEachMesh(root, fn) {
    if (!root) return;
    if (root.isMesh) {
      fn(root);
      return;
    }
    root.traverse((obj) => {
      if (obj.isMesh) fn(obj);
    });
  }

  _isPermNode(obj) {
    let cur = obj;
    while (cur) {
      if (cur.name && cur.name.startsWith('Perm_')) return cur.name;
      cur = cur.parent;
    }
    return null;
  }

  _applyHumanBodyMaterial(skinHex) {
    if (!this.avatarRoot) return;
    const bodyNode = this.avatarRoot.getObjectByName('Human_Body');
    if (!bodyNode) return;

    const defaultSkin = this.currentGender === 'female' ? '#E8B89A' : '#DBA88A';
    const skinMeshes = [];
    this._forEachMesh(bodyNode, (obj) => {
      const matName = (obj.material?.name || '').toLowerCase();
      if (matName.includes('eye')) {
        return;
      }
      skinMeshes.push(obj);
    });

    for (const mesh of skinMeshes) {
      if (!mesh.material || !mesh.material.isMeshPhysicalMaterial) {
        const oldMat = mesh.material;
        const phys = new THREE.MeshPhysicalMaterial({
          name: oldMat?.name || 'Human_Skin_Mat',
          map: mesh.userData.intrinsicMap || oldMat?.map || null,
          normalMap: oldMat?.normalMap || null,
          roughnessMap: oldMat?.roughnessMap || null
        });
        mesh.material = phys;
      }
      const mat = mesh.material;
      const intrinsicMap = mesh.userData.intrinsicMap || null;
      if (this.mannequinMode === 'porcelain') {
        mat.map = null;
        mat.normalMap = null;
        mat.color.set('#F3F4F6');
        mat.roughness = 0.24;
        mat.metalness = 0.04;
        mat.clearcoat = 0.62;
        mat.clearcoatRoughness = 0.18;
        mat.sheen = 0.10;
        mat.sheenColor.set('#ffffff');
      } else {
        mat.map = intrinsicMap;
        if (mesh.userData.intrinsicNormalMap) {
          mat.normalMap = mesh.userData.intrinsicNormalMap;
          if (mesh.userData.intrinsicNormalScale && mat.normalScale) {
            mat.normalScale.copy(mesh.userData.intrinsicNormalScale);
          }
        } else {
          mat.normalMap = this.skinPoreNormalMap;
          mat.normalScale.set(0.12, 0.12);
        }
        if (mesh.userData.intrinsicRoughnessMap) {
          mat.roughnessMap = mesh.userData.intrinsicRoughnessMap;
        }
        if (intrinsicMap) {
          const targetCol = new THREE.Color(skinHex || defaultSkin);
          mat.color.set('#ffffff').lerp(targetCol, 0.18);
        } else {
          mat.color.set(skinHex || defaultSkin);
        }
        mat.roughness = 0.46;
        mat.metalness = 0.00;
        mat.clearcoat = 0.08;
        mat.clearcoatRoughness = 0.35;
        mat.sheen = 0.38;
        mat.sheenRoughness = 0.45;
        mat.sheenColor.set('#FF7F66');
      }
      mat.side = THREE.FrontSide;
      mat.needsUpdate = true;
    }
  }

  setStudioTheme(theme = 'light') {
    this.studioTheme = theme === 'dark' ? 'dark' : 'light';
    if (this.studioTheme === 'dark') {
      this.scene.background = this.darkBackdropTex;
      this.pedestalMat.color.set('#222B3A');
      this.ringMat.color.set('#60A5FA');
    } else {
      this.scene.background = this.lightBackdropTex;
      this.pedestalMat.color.set('#E2E8F0');
      this.ringMat.color.set('#94A3B8');
    }
  }

  setMannequinMode(mode = 'skin') {
    this.mannequinMode = mode === 'porcelain' ? 'porcelain' : 'skin';
    this._applyHumanBodyMaterial(this.lastBodyProfile?.skinHex);
  }

  _setLoadingProgress(visible, pct = 0, label = 'Đang tải Ma-nơ-canh 3D...') {
    if (!this.loadingOverlay) return;
    if (!visible) {
      this.loadingOverlay.style.display = 'none';
      return;
    }
    this.loadingOverlay.style.display = 'flex';
    const clampPct = Math.min(100, Math.max(0, Math.round(pct)));
    const lblEl = this.loadingOverlay.querySelector('[data-load-label]');
    const pctEl = this.loadingOverlay.querySelector('[data-load-pct]');
    const barEl = this.loadingOverlay.querySelector('[data-load-bar]');
    if (lblEl) lblEl.textContent = label;
    if (pctEl) pctEl.textContent = `${clampPct}%`;
    if (barEl) barEl.style.width = `${clampPct}%`;
  }

  _disposeObject3D(root) {
    if (!root) return;
    root.traverse((obj) => {
      if (obj.geometry) {
        obj.geometry.dispose();
      }
      if (obj.material) {
        const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
        for (const m of mats) {
          if (!m) continue;
          for (const key of ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'aoMap', 'emissiveMap']) {
            const t = m[key];
            if (t && t !== this.skinPoreNormalMap && !this._isSharedBumpTexture(t) && typeof t.dispose === 'function') {
              t.dispose();
            }
          }
          m.dispose();
        }
      }
    });
  }

  _isSharedBumpTexture(tex) {
    for (const bt of this.bumpTextures.values()) {
      if (bt === tex) return true;
    }
    return false;
  }

  async _fetchGlbBufferWithProgress(url, onProgress) {
    if (glbBufferCache.has(url)) {
      onProgress?.(100);
      return glbBufferCache.get(url);
    }
    const resp = await fetch(url);
    if (!resp.ok) throw new Error(`HTTP ${resp.status} loading ${url}`);
    const total = Number(resp.headers.get('content-length')) || 0;
    if (!resp.body || !total) {
      const buf = await resp.arrayBuffer();
      glbBufferCache.set(url, buf);
      onProgress?.(100);
      return buf;
    }
    const reader = resp.body.getReader();
    const chunks = [];
    let received = 0;
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      chunks.push(value);
      received += value.byteLength;
      onProgress?.(Math.min(96, (received / total) * 96));
    }
    const full = new Uint8Array(received);
    let offset = 0;
    for (const chunk of chunks) {
      full.set(chunk, offset);
      offset += chunk.byteLength;
    }
    const buf = full.buffer;
    glbBufferCache.set(url, buf);
    onProgress?.(98);
    return buf;
  }

  async loadAvatar(gender = 'male') {
    if (!this.webglSupported || !this.renderer) return;
    const normGender = (gender === 'female' || gender === 'Nữ' || gender === 'Nu') ? 'female' : 'male';
    if (this.currentGender === normGender && this.avatarRoot) return;
    if (this.avatarRoot) {
      this.scene.remove(this.avatarRoot);
      this._disposeObject3D(this.avatarRoot);
      this.avatarRoot = null;
    }
    this.customMeshes.forEach((cg) => this._disposeObject3D(cg));
    this.customMeshes.clear();
    this.originalStyles.clear();
    this.currentGender = normGender;

    const url = `/models/avatar_${normGender}.glb?v=release_v3`;
    const genderLabel = normGender === 'female' ? 'Nữ' : 'Nam';
    this._setLoadingProgress(true, glbBufferCache.has(url) ? 95 : 5, `Đang tải Ma-nơ-canh ${genderLabel}...`);
    let gltf;
    try {
      const buf = await this._fetchGlbBufferWithProgress(url, (pct) => {
        this._setLoadingProgress(true, pct, `Đang tải Ma-nơ-canh ${genderLabel}...`);
      });
      this._setLoadingProgress(true, 99, 'Đang dựng khung xương & vải 3D...');
      gltf = await this.gltfLoader.parseAsync(buf.slice(0), '/models/');
    } finally {
      this._setLoadingProgress(false);
    }
    this.avatarRoot = gltf.scene;
    this.avatarRoot.traverse((obj) => {
      if (obj.name && obj.name.startsWith('Perm_')) {
        obj.visible = true;
      }
      if (obj.isMesh) {
        obj.castShadow = true;
        obj.receiveShadow = true;
        if (obj.material) {
          obj.material = obj.material.clone();
          obj.userData.intrinsicMap = obj.material.map || null;
          obj.userData.intrinsicNormalMap = obj.material.normalMap || null;
          obj.userData.intrinsicNormalScale = obj.material.normalScale ? obj.material.normalScale.clone() : new THREE.Vector2(1, 1);
          obj.userData.intrinsicRoughnessMap = obj.material.roughnessMap || null;
          obj.userData.intrinsicColor = obj.material.color ? obj.material.color.clone() : new THREE.Color(0xffffff);
        } else {
          obj.userData.intrinsicMap = null;
          obj.userData.intrinsicNormalMap = null;
          obj.userData.intrinsicNormalScale = new THREE.Vector2(1, 1);
          obj.userData.intrinsicRoughnessMap = null;
          obj.userData.intrinsicColor = new THREE.Color(0xffffff);
        }
        const permName = this._isPermNode(obj);
        if (permName && obj.material) {
          obj.visible = true;
          const oldM = obj.material;
          if (permName === 'Perm_Eyes') {
            obj.material = new THREE.MeshPhysicalMaterial({
              name: oldM.name || 'Perm_Eyes_Mat',
              map: obj.userData.intrinsicMap,
              transparent: true,
              alphaTest: 0.02,
              depthWrite: true,
              roughness: 0.03,
              metalness: 0.0,
              clearcoat: 1.0,
              clearcoatRoughness: 0.02,
              ior: 1.45,
              envMapIntensity: 1.8
            });
          } else if (permName === 'Perm_Hair') {
            obj.material = new THREE.MeshPhysicalMaterial({
              name: oldM.name || 'Perm_Hair_Mat',
              map: obj.userData.intrinsicMap,
              normalMap: oldM.normalMap || null,
              transparent: true,
              alphaTest: 0.12,
              depthWrite: true,
              side: THREE.DoubleSide,
              roughness: 0.48,
              metalness: 0.0,
              anisotropy: 0.35,
              sheen: 0.22,
              sheenRoughness: 0.55,
              sheenColor: new THREE.Color('#8B5E3C')
            });
          } else if (permName === 'Perm_Eyebrows' || permName === 'Perm_Eyelashes') {
            if (obj.userData.intrinsicMap) {
              oldM.transparent = true;
              oldM.alphaTest = 0.12;
              oldM.depthWrite = true;
              oldM.side = THREE.DoubleSide;
              oldM.needsUpdate = true;
            }
          }
        }
      }
    });
    this._applyHumanBodyMaterial(this.lastBodyProfile?.skinHex);
    this.scene.add(this.avatarRoot);
    this.equipGarment({ slot: 'top', baseMeshCode: 'Top_TShirt', colorHex: '#F8FAFC', fabricType: 'cotton' });
    this.equipGarment({ slot: 'bottom', baseMeshCode: 'Bottom_Jeans', colorHex: '#2B4C7E', fabricType: 'denim' });
    this.applyBodyProfile(this.lastBodyProfile);
  }

  applyBodyProfile({ heightCm = 170, morphTargets = {}, skinHex = '#E5B89B' }) {
    this.lastBodyProfile = { heightCm, morphTargets, skinHex };
    if (!this.avatarRoot) return;
    const hScale = heightCm / 170;
    this.avatarRoot.scale.set(hScale * 0.985, hScale, hScale * 0.985);
    this.avatarRoot.position.y = 0;

    this._applyHumanBodyMaterial(skinHex);

    this.avatarRoot.traverse((obj) => {
      if (!obj.isMesh) return;
      if (obj.morphTargetDictionary && obj.morphTargetInfluences) {
        for (const [k, val] of Object.entries(morphTargets)) {
          const idx = obj.morphTargetDictionary[k];
          if (idx !== undefined) obj.morphTargetInfluences[idx] = Number(val) || 0;
        }
      }
    });
  }

  async equipGarment({
    slot = 'top',
    baseMeshCode = 'Top_TShirt',
    colorHex = '#F8FAFC',
    colorName = '',
    productName = '',
    productImageUrl = null,
    textureUrl = null,
    fabricType = 'cotton',
    customGlbUrl = null
  }) {
    if (!this.avatarRoot) return;
    if (textureUrl && textureUrl.includes('/textures/fabrics/')) {
      textureUrl = null;
    }

    const clearSlots = slot === 'full_body' ? ['top', 'bottom', 'full_body'] : [slot, 'full_body'];
    for (const s of clearSlots) {
      for (const name of (this.slotMeshes[s] || [])) {
        const m = this.avatarRoot.getObjectByName(name);
        if (m) m.visible = false;
      }
      const prevCustom = this.customMeshes.get(s);
      if (prevCustom) {
        this.avatarRoot.remove(prevCustom);
        this._disposeObject3D(prevCustom);
        this.customMeshes.delete(s);
      }
    }

    // Hút màu thật từ tên sản phẩm hoặc ảnh đại diện khi biến thể là "Mặc định" / màu placeholder #CBD5E1
    let resolvedColor = colorHex;
    const normColName = normalizeViText(colorName);
    const isGenericColor = !resolvedColor || resolvedColor.toUpperCase() === '#CBD5E1' || normColName === '' || normColName === 'mac dinh' || normColName === 'default' || normColName === 'tieu chuan';
    if (isGenericColor) {
      const byName = inferColorHexFromProductName(productName);
      if (byName) {
        resolvedColor = byName;
      } else if (productImageUrl) {
        const byImg = await sampleProductImageHex(productImageUrl);
        if (byImg) resolvedColor = byImg;
      }
    }
    const targetColor = resolvedColor || '#F8FAFC';

    const pbr = FABRIC_PBR[fabricType] || FABRIC_PBR.cotton;
    const bumpTex = this._getBumpTexture(fabricType);

    if (customGlbUrl) {
      try {
        const customGltf = await this.gltfLoader.loadAsync(customGlbUrl);
        const customGroup = customGltf.scene;
        customGroup.traverse((obj) => {
          if (obj.isMesh && obj.material) {
            obj.castShadow = true;
            obj.receiveShadow = true;
            obj.material = obj.material.clone();
            obj.material.roughness = pbr.roughness;
            obj.material.metalness = pbr.metalness;
            obj.material.bumpMap = obj.material.normalMap ? null : bumpTex;
            obj.material.bumpScale = pbr.bumpScale;
            obj.material.color.set(targetColor);
            this.originalStyles.set(obj.uuid, {
              colorHex: targetColor,
              map: obj.material.map || null,
              normalMap: obj.material.normalMap || null,
              roughnessMap: obj.material.roughnessMap || null,
              bumpMap: obj.material.bumpMap || null,
              bumpScale: pbr.bumpScale,
              vertexColors: Boolean(obj.material.vertexColors)
            });
          }
        });
        this.avatarRoot.add(customGroup);
        this.customMeshes.set(slot, customGroup);
        this.applyBodyProfile(this.lastBodyProfile);
        return;
      } catch (err) {
        console.warn('Custom GLB fallback to baseMeshCode:', err);
      }
    }

    const garmentNode = this.avatarRoot.getObjectByName(baseMeshCode);
    if (!garmentNode) return;
    garmentNode.visible = true;

    this._forEachMesh(garmentNode, (mesh) => {
      if (!mesh.material) return;
      const hasIntrinsicNormal = Boolean(mesh.userData.intrinsicNormalMap);
      mesh.material.roughness = pbr.roughness;
      mesh.material.metalness = pbr.metalness;
      if (hasIntrinsicNormal) {
        mesh.material.normalMap = mesh.userData.intrinsicNormalMap;
        if (mesh.userData.intrinsicNormalScale && mesh.material.normalScale) {
          mesh.material.normalScale.copy(mesh.userData.intrinsicNormalScale);
        }
        mesh.material.bumpMap = null;
      } else {
        mesh.material.bumpMap = bumpTex;
        mesh.material.bumpScale = pbr.bumpScale;
      }
      if (mesh.userData.intrinsicRoughnessMap) {
        mesh.material.roughnessMap = mesh.userData.intrinsicRoughnessMap;
      }
      mesh.material.vertexColors = false;
      mesh.material.color.set(targetColor);

      if (textureUrl) {
        this.texLoader.load(textureUrl, (tex) => {
          tex.flipY = false;
          tex.colorSpace = THREE.SRGBColorSpace;
          tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
          tex.repeat.set(3, 3);
          mesh.material.map = tex;
          mesh.material.needsUpdate = true;
          this.originalStyles.set(mesh.uuid, {
            colorHex: targetColor,
            map: tex,
            normalMap: mesh.material.normalMap || null,
            roughnessMap: mesh.material.roughnessMap || null,
            bumpMap: mesh.material.bumpMap || null,
            bumpScale: pbr.bumpScale,
            vertexColors: false
          });
          if (this.heatmapEnabled && this._lastHeatmapConfig) {
            this.setFitHeatmap(true, this._lastHeatmapConfig);
          }
        });
      } else {
        const intrinsicMap = mesh.userData.intrinsicMap || null;
        mesh.material.map = intrinsicMap;
        mesh.material.needsUpdate = true;
        this.originalStyles.set(mesh.uuid, {
          colorHex: targetColor,
          map: intrinsicMap,
          normalMap: mesh.material.normalMap || null,
          roughnessMap: mesh.material.roughnessMap || null,
          bumpMap: mesh.material.bumpMap || null,
          bumpScale: pbr.bumpScale,
          vertexColors: false
        });
      }
    });
  }

  _paintZoneHeatmapOnMesh(mesh, fitEval, fallbackHex = '#10B981') {
    const pos = mesh.geometry?.getAttribute('position');
    if (!pos) return;
    const zones = fitEval?.zoneDetails || [];
    const findColor = (k) => zones.find((z) => z.key === k)?.color;
    const overall = fitEval?.overallColor || fallbackHex;
    const cChest = new THREE.Color(findColor('chest') || overall);
    const cWaist = new THREE.Color(findColor('waist') || overall);
    const cHip = new THREE.Color(findColor('hip') || findColor('waist') || overall);

    const colors = new Float32Array(pos.count * 3);
    const tmp = new THREE.Color();
    for (let i = 0; i < pos.count; i++) {
      const y = pos.getY(i);
      if (y >= 1.15) {
        tmp.copy(cChest);
      } else if (y >= 1.05) {
        const t = (y - 1.05) / 0.10;
        tmp.copy(cWaist).lerp(cChest, t);
      } else if (y >= 0.92) {
        tmp.copy(cWaist);
      } else if (y >= 0.84) {
        const t = (y - 0.84) / 0.08;
        tmp.copy(cHip).lerp(cWaist, t);
      } else {
        tmp.copy(cHip);
      }
      colors[i * 3] = tmp.r;
      colors[i * 3 + 1] = tmp.g;
      colors[i * 3 + 2] = tmp.b;
    }
    mesh.geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  }

  setFitHeatmap(enabled, statusOrSlotMap = '#10B981') {
    this.heatmapEnabled = enabled;
    this._lastHeatmapConfig = statusOrSlotMap;
    if (!this.avatarRoot) return;

    const getSlotEval = (slotKey) => {
      if (typeof statusOrSlotMap === 'string') return { overallColor: statusOrSlotMap, zoneDetails: [] };
      if (statusOrSlotMap && statusOrSlotMap[slotKey]) return statusOrSlotMap[slotKey];
      if (statusOrSlotMap && statusOrSlotMap.overallColor) return statusOrSlotMap;
      return { overallColor: '#10B981', zoneDetails: [] };
    };

    const applyToMesh = (m, slotKey) => {
      if (this._isPermNode(m) || !m.material) return;
      if (enabled) {
        const evalObj = getSlotEval(slotKey);
        this._paintZoneHeatmapOnMesh(m, evalObj);
        m.material.map = null;
        m.material.normalMap = null;
        m.material.bumpMap = null;
        m.material.roughnessMap = null;
        m.material.vertexColors = true;
        m.material.color.set('#ffffff');
      } else {
        const orig = this.originalStyles.get(m.uuid);
        if (orig) {
          m.material.vertexColors = Boolean(orig.vertexColors);
          m.material.color.set(orig.colorHex);
          m.material.map = orig.map;
          m.material.normalMap = orig.normalMap || null;
          m.material.roughnessMap = orig.roughnessMap || null;
          m.material.bumpMap = orig.bumpMap;
          m.material.bumpScale = orig.bumpScale;
        } else {
          m.material.vertexColors = false;
        }
      }
      m.material.needsUpdate = true;
    };

    for (const slotKey of ['top', 'bottom', 'full_body']) {
      for (const name of (this.slotMeshes[slotKey] || [])) {
        const node = this.avatarRoot.getObjectByName(name);
        if (!node || !node.visible) continue;
        this._forEachMesh(node, (m) => applyToMesh(m, slotKey));
      }
      const custom = this.customMeshes.get(slotKey);
      if (custom) {
        this._forEachMesh(custom, (m) => applyToMesh(m, slotKey));
      }
    }
  }

  setAutoRotate(enabled) {
    this.autoRotate = Boolean(enabled);
  }

  setCameraPreset(preset = 'full') {
    if (!this.webglSupported || !this.controls) return;
    if (preset === 'upper') { this.camera.position.set(0, 1.22, 1.75); this.controls.target.set(0, 1.15, 0); }
    else if (preset === 'side') { this.camera.position.set(1.95, 1.05, 2.15); this.controls.target.set(0, 0.92, 0); }
    else { this.camera.position.set(0, 1.05, 3.05); this.controls.target.set(0, 0.92, 0); }
    this.controls.update();
  }

  downloadScreenshot(filename = 'outfit-3d.png', meta = null) {
    if (!this.webglSupported || !this.renderer || this._contextLost) {
      alert('Khung 3D chưa sẵn sàng để chụp ảnh.');
      return;
    }
    this.renderer.render(this.scene, this.camera);
    const srcCanvas = this.renderer.domElement;
    const outCanvas = document.createElement('canvas');
    outCanvas.width = srcCanvas.width;
    outCanvas.height = srcCanvas.height;
    const ctx = outCanvas.getContext('2d');
    ctx.drawImage(srcCanvas, 0, 0);

    // Watermark nhỏ chuyên nghiệp góc dưới phải
    const title = meta?.title || 'Phối Đồ 3D Studio';
    const priceText = meta?.priceText || '';
    const pad = Math.round(outCanvas.width * 0.025);
    const boxW = Math.min(outCanvas.width - pad * 2, Math.max(260, Math.round(outCanvas.width * 0.42)));
    const boxH = priceText ? 58 : 42;
    const bx = outCanvas.width - boxW - pad;
    const by = outCanvas.height - boxH - pad;

    ctx.save();
    ctx.fillStyle = 'rgba(15, 23, 42, 0.78)';
    ctx.beginPath();
    if (ctx.roundRect) ctx.roundRect(bx, by, boxW, boxH, 10);
    else ctx.rect(bx, by, boxW, boxH);
    ctx.fill();

    ctx.fillStyle = '#94a3b8';
    ctx.font = 'bold 10px Inter, Arial, sans-serif';
    ctx.fillText('FASHION 3D STUDIO', bx + 14, by + 16);

    ctx.fillStyle = '#ffffff';
    ctx.font = 'bold 12px Inter, Arial, sans-serif';
    const clippedTitle = title.length > 38 ? `${title.slice(0, 35)}...` : title;
    ctx.fillText(clippedTitle, bx + 14, by + 33);

    if (priceText) {
      ctx.fillStyle = '#fbbf24';
      ctx.font = 'bold 12px Inter, Arial, sans-serif';
      ctx.fillText(priceText, bx + 14, by + 49);
    }
    ctx.restore();

    const a = document.createElement('a');
    a.href = outCanvas.toDataURL('image/png');
    a.download = filename;
    a.click();
  }

  _tick() {
    if (this._disposed || !this.webglSupported || !this.renderer) return;
    requestAnimationFrame(() => this._tick());
    if (this._contextLost) return;
    const t = this.clock.getElapsedTime();
    if (this.avatarRoot) {
      this.avatarRoot.rotation.y += this.autoRotate ? 0.005 : 0;
      const breath = 1 + Math.sin(t * 2.1) * 0.003;
      this.avatarRoot.scale.x = (this.avatarRoot.scale.y * 0.985) * breath;
    }
    this.controls?.update();
    this.renderer.render(this.scene, this.camera);
  }

  dispose() {
    this._disposed = true;
    this.resizeObserver?.disconnect();
    if (this.avatarRoot) {
      this.scene.remove(this.avatarRoot);
      this._disposeObject3D(this.avatarRoot);
      this.avatarRoot = null;
    }
    this.customMeshes.forEach((cg) => this._disposeObject3D(cg));
    this.customMeshes.clear();
    this.originalStyles.clear();
    this.scene.traverse((obj) => {
      if (obj.geometry) obj.geometry.dispose();
      if (obj.material) {
        const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
        mats.forEach((m) => m?.dispose());
      }
    });
    this.lightBackdropTex?.dispose();
    this.darkBackdropTex?.dispose();
    this.skinPoreNormalMap?.dispose();
    this.scene.environment?.dispose();
    this.pmrem?.dispose();
    this.bumpTextures.forEach((tex) => tex.dispose());
    this.bumpTextures.clear();
    this.controls?.dispose();
    this.renderer?.dispose();
  }
}

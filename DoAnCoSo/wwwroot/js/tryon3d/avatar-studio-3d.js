import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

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

export class FittingRoom3D {
  constructor(containerEl) {
    this.container = containerEl;
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color('#E9EEF5');

    const initW = Math.max(300, containerEl.clientWidth || 480);
    const initH = Math.max(380, containerEl.clientHeight || 560);

    this.camera = new THREE.PerspectiveCamera(34, initW / initH, 0.1, 40);
    this.camera.position.set(0, 1.05, 3.05);

    this.renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
    this.renderer.setSize(initW, initH);
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 0.98;
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    containerEl.innerHTML = '';
    containerEl.appendChild(this.renderer.domElement);

    const pmrem = new THREE.PMREMGenerator(this.renderer);
    this.scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;

    // Đèn Studio 3 điểm: Key Light + Fill Light + Rim Light + Hemisphere
    const keyLight = new THREE.DirectionalLight(0xfffaf2, 1.35);
    keyLight.position.set(2.4, 3.6, 2.9);
    keyLight.castShadow = true;
    keyLight.shadow.mapSize.set(1024, 1024);
    keyLight.shadow.camera.near = 0.5;
    keyLight.shadow.camera.far = 12;
    keyLight.shadow.camera.left = -1.3;
    keyLight.shadow.camera.right = 1.3;
    keyLight.shadow.camera.top = 2.2;
    keyLight.shadow.camera.bottom = -0.5;
    keyLight.shadow.bias = -0.0005;

    const fillLight = new THREE.DirectionalLight(0xe2eeff, 0.55);
    fillLight.position.set(-2.5, 2.0, 2.2);

    const rimLight = new THREE.DirectionalLight(0xffffff, 1.05);
    rimLight.position.set(0.3, 2.6, -2.8);

    const hemiLight = new THREE.HemisphereLight(0xf8fafc, 0xcbd5e1, 0.45);
    this.scene.add(keyLight, fillLight, rimLight, hemiLight);

    // Bục tròn Studio dưới chân nhận bóng đổ mềm
    const pedestalGeo = new THREE.CylinderGeometry(0.56, 0.60, 0.032, 64);
    const pedestalMat = new THREE.MeshStandardMaterial({
      color: 0xe2e8f0,
      roughness: 0.72,
      metalness: 0.06
    });
    const pedestal = new THREE.Mesh(pedestalGeo, pedestalMat);
    pedestal.position.y = -0.016;
    pedestal.receiveShadow = true;
    this.scene.add(pedestal);

    const ringGeo = new THREE.RingGeometry(0.51, 0.535, 64);
    ringGeo.rotateX(-Math.PI / 2);
    const ringMat = new THREE.MeshBasicMaterial({ color: 0x94a3b8, transparent: true, opacity: 0.45 });
    const ring = new THREE.Mesh(ringGeo, ringMat);
    ring.position.y = 0.001;
    this.scene.add(ring);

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

  _getBumpTexture(fabricType) {
    const key = FABRIC_PBR[fabricType] ? fabricType : 'cotton';
    if (!this.bumpTextures.has(key)) {
      this.bumpTextures.set(key, createProceduralFabricBumpTexture(key));
    }
    return this.bumpTextures.get(key);
  }

  _applyHumanBodyMaterial(skinHex) {
    if (!this.avatarRoot) return;
    const bodyNode = this.avatarRoot.getObjectByName('Human_Body');
    if (!bodyNode) return;

    const defaultSkin = this.currentGender === 'female' ? '#E8B89A' : '#DBA88A';
    const skinMeshes = [];
    bodyNode.traverse((obj) => {
      if (!obj.isMesh) return;
      const matName = (obj.material?.name || '').toLowerCase();
      if (matName.includes('eye')) {
        // Preserve glossy dark eye material from MPFB2 GLB
        return;
      }
      skinMeshes.push(obj);
    });

    for (const mesh of skinMeshes) {
      if (!mesh.material || !mesh.material.isMeshPhysicalMaterial) {
        mesh.material = new THREE.MeshPhysicalMaterial({ name: 'Human_Skin_Mat' });
      }
      const mat = mesh.material;
      if (this.mannequinMode === 'porcelain') {
        mat.color.set('#F3F4F6');
        mat.roughness = 0.24;
        mat.metalness = 0.04;
        mat.clearcoat = 0.62;
        mat.clearcoatRoughness = 0.18;
        mat.sheen = 0.10;
        mat.sheenColor.set('#ffffff');
      } else {
        mat.color.set(skinHex || defaultSkin);
        mat.roughness = 0.52;
        mat.metalness = 0.00;
        mat.clearcoat = 0.04;
        mat.clearcoatRoughness = 0.65;
        mat.sheen = 0.22;
        mat.sheenRoughness = 0.65;
        mat.sheenColor.set('#ffd9c8');
      }
      mat.needsUpdate = true;
    }
  }

  setMannequinMode(mode = 'skin') {
    this.mannequinMode = mode === 'porcelain' ? 'porcelain' : 'skin';
    this._applyHumanBodyMaterial(this.lastBodyProfile?.skinHex);
  }

  async loadAvatar(gender = 'male') {
    const normGender = (gender === 'female' || gender === 'Nữ' || gender === 'Nu') ? 'female' : 'male';
    if (this.currentGender === normGender && this.avatarRoot) return;
    if (this.avatarRoot) this.scene.remove(this.avatarRoot);
    this.customMeshes.clear();
    this.currentGender = normGender;

    const gltf = await this.gltfLoader.loadAsync(`/models/avatar_${normGender}.glb?v=mpfb2`);
    this.avatarRoot = gltf.scene;
    this.avatarRoot.traverse((obj) => {
      if (obj.isMesh) {
        obj.castShadow = true;
        obj.receiveShadow = true;
        if (obj.material) obj.material = obj.material.clone();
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

  async equipGarment({ slot = 'top', baseMeshCode = 'Top_TShirt', colorHex = '#F8FAFC', textureUrl = null, fabricType = 'cotton', customGlbUrl = null }) {
    if (!this.avatarRoot) return;
    const clearSlots = slot === 'full_body' ? ['top', 'bottom', 'full_body'] : [slot, 'full_body'];
    for (const s of clearSlots) {
      for (const name of (this.slotMeshes[s] || [])) {
        const m = this.avatarRoot.getObjectByName(name);
        if (m) m.visible = false;
      }
      const prevCustom = this.customMeshes.get(s);
      if (prevCustom) {
        this.avatarRoot.remove(prevCustom);
        this.customMeshes.delete(s);
      }
    }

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
            obj.material.bumpMap = bumpTex;
            obj.material.bumpScale = pbr.bumpScale;
            if (colorHex) obj.material.color.set(colorHex);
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

    const mesh = this.avatarRoot.getObjectByName(baseMeshCode);
    if (!mesh) return;
    mesh.visible = true;

    mesh.material.roughness = pbr.roughness;
    mesh.material.metalness = pbr.metalness;
    mesh.material.bumpMap = bumpTex;
    mesh.material.bumpScale = pbr.bumpScale;
    mesh.material.color.set(colorHex || '#F8FAFC');

    if (textureUrl) {
      this.texLoader.load(textureUrl, (tex) => {
        tex.flipY = false;
        tex.colorSpace = THREE.SRGBColorSpace;
        tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
        tex.repeat.set(3, 3);
        mesh.material.map = tex;
        mesh.material.needsUpdate = true;
        this.originalStyles.set(mesh.name, { colorHex: colorHex || '#F8FAFC', map: tex, bumpMap: bumpTex, bumpScale: pbr.bumpScale });
        if (this.heatmapEnabled) {
          mesh.material.map = null;
          mesh.material.bumpMap = null;
          mesh.material.needsUpdate = true;
        }
      });
    } else {
      mesh.material.map = null;
      mesh.material.needsUpdate = true;
      this.originalStyles.set(mesh.name, { colorHex: colorHex || '#F8FAFC', map: null, bumpMap: bumpTex, bumpScale: pbr.bumpScale });
    }
  }

  setFitHeatmap(enabled, statusColorHex = '#10B981') {
    this.heatmapEnabled = enabled;
    if (!this.avatarRoot) return;
    const allGarments = [...this.slotMeshes.top, ...this.slotMeshes.bottom, ...this.slotMeshes.full_body];
    for (const name of allGarments) {
      const m = this.avatarRoot.getObjectByName(name);
      if (!m || !m.visible) continue;
      if (enabled) {
        m.material.map = null;
        m.material.bumpMap = null;
        m.material.color.set(statusColorHex);
      } else {
        const orig = this.originalStyles.get(name);
        if (orig) {
          m.material.color.set(orig.colorHex);
          m.material.map = orig.map;
          m.material.bumpMap = orig.bumpMap;
          m.material.bumpScale = orig.bumpScale;
        }
      }
      m.material.needsUpdate = true;
    }
  }

  setAutoRotate(enabled) {
    this.autoRotate = Boolean(enabled);
  }

  setCameraPreset(preset = 'full') {
    if (preset === 'upper') { this.camera.position.set(0, 1.22, 1.75); this.controls.target.set(0, 1.15, 0); }
    else if (preset === 'side') { this.camera.position.set(1.95, 1.05, 2.15); this.controls.target.set(0, 0.92, 0); }
    else { this.camera.position.set(0, 1.05, 3.05); this.controls.target.set(0, 0.92, 0); }
    this.controls.update();
  }

  downloadScreenshot(filename = 'outfit-3d.png') {
    this.renderer.render(this.scene, this.camera);
    const a = document.createElement('a');
    a.href = this.renderer.domElement.toDataURL('image/png');
    a.download = filename;
    a.click();
  }

  _tick() {
    if (this._disposed) return;
    requestAnimationFrame(() => this._tick());
    const t = this.clock.getElapsedTime();
    if (this.avatarRoot) {
      this.avatarRoot.rotation.y += this.autoRotate ? 0.005 : 0;
      const breath = 1 + Math.sin(t * 2.1) * 0.003;
      this.avatarRoot.scale.x = (this.avatarRoot.scale.y * 0.985) * breath;
    }
    this.controls.update();
    this.renderer.render(this.scene, this.camera);
  }

  dispose() {
    this._disposed = true;
    this.resizeObserver.disconnect();
    this.bumpTextures.forEach((tex) => tex.dispose());
    this.bumpTextures.clear();
    this.renderer.dispose();
  }
}

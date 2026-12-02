import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { Document, NodeIO } from '@gltf-transform/core';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const rootDir = path.resolve(__dirname, '..', '..');
const modelsDir = path.join(rootDir, 'DoAnCoSo', 'wwwroot', 'models');

const MORPH_NAMES = ['Fat', 'Thin', 'ShoulderWidth', 'ChestSize', 'WaistWidth', 'HipWidth'];

// Trường biến dạng không gian liên tục: Mọi đỉnh ở cùng vị trí (x,y,z) của cả Da và Quần áo
// đều dịch chuyển đồng bộ một vector (dx,dy,dz) -> Không bao giờ rách lưới hay xuyên thịt!
function evalSpatialMorph(x, y, z, morphName, isFemale) {
  const gauss = (v, c, s) => Math.exp(-Math.pow((v - c) / s, 2));
  const mask = y > 1.46 ? 0 : (y > 1.38 ? (1.46 - y) / 0.08 : (y < 0.08 ? y / 0.08 : 1.0));
  if (mask <= 0.001) return [0, 0, 0];

  let dx = 0, dy = 0, dz = 0;
  const bodyCore = gauss(y, 1.02, 0.28) + 0.55 * gauss(y, 0.68, 0.22);

  switch (morphName) {
    case 'Fat':
      dx = x * (0.24 * bodyCore);
      dz = z * (0.30 * bodyCore) + (z >= 0 ? 0.045 * gauss(y, 1.00, 0.16) : 0.02 * gauss(y, 1.00, 0.16));
      break;
    case 'Thin':
      dx = -x * (0.14 * bodyCore);
      dz = -z * (0.16 * bodyCore);
      break;
    case 'ShoulderWidth': {
      const w = gauss(y, 1.34, 0.11);
      dx = Math.sign(x) * Math.min(Math.abs(x) * 0.28, 0.055) * w;
      break;
    }
    case 'ChestSize': {
      const w = gauss(y, isFemale ? 1.19 : 1.22, 0.09);
      dx = x * 0.15 * w;
      dz = (z >= 0 ? (isFemale ? 0.055 : 0.035) : 0.012) * w;
      break;
    }
    case 'WaistWidth': {
      const w = gauss(y, 1.01, 0.12);
      dx = x * 0.26 * w;
      dz = (z >= 0 ? 0.042 : 0.022) * w;
      break;
    }
    case 'HipWidth': {
      const w = gauss(y, 0.86, 0.13);
      dx = x * 0.25 * w;
      dz = (z < 0 ? -0.040 : 0.020) * w;
      break;
    }
  }
  return [dx * mask, dy * mask, dz * mask];
}

// Dựng ống giải phẫu theo đường tâm 3D (cx, y, cz) cho phép tạo Thân, Đầu, Tay nghiêng chữ A, Chân & Quần áo
function buildLimbOrTorso(slices, segs = 28, outOffset = 0, capEnds = false) {
  const positions = [], normals = [], uvs = [], indices = [];
  const y0 = slices[0].y, y1 = slices[slices.length - 1].y;
  const span = Math.max(0.01, Math.abs(y1 - y0));

  for (let r = 0; r < slices.length; r++) {
    const { cx = 0, y, cz = 0, rx, rz } = slices[r];
    const v = 1.0 - Math.abs(y - y0) / span;
    for (let s = 0; s <= segs; s++) {
      const u = s / segs, th = u * Math.PI * 2;
      const ct = Math.cos(th), st = Math.sin(th);
      positions.push(cx + (rx + outOffset) * ct, y, cz + (rz + outOffset) * st);
      const nx = ct / Math.max(0.01, rx), nz = st / Math.max(0.01, rz), nl = Math.hypot(nx, nz) || 1;
      normals.push(nx / nl, 0.06, nz / nl);
      uvs.push(u, v);
    }
  }
  const stride = segs + 1;
  for (let r = 0; r < slices.length - 1; r++) {
    for (let s = 0; s < segs; s++) {
      const a = r * stride + s, b = a + stride, c = b + 1, d = a + 1;
      indices.push(a, b, d, b, c, d);
    }
  }
  if (capEnds) {
    const topCenterIdx = positions.length / 3;
    const last = slices[slices.length - 1];
    positions.push(last.cx || 0, last.y, last.cz || 0);
    normals.push(0, 1, 0); uvs.push(0.5, 0);
    const lastRingStart = (slices.length - 1) * stride;
    for (let s = 0; s < segs; s++) indices.push(lastRingStart + s, lastRingStart + s + 1, topCenterIdx);
  }
  return { positions, normals, uvs, indices };
}

function mergeParts(parts) {
  const positions = [], normals = [], uvs = [], indices = [];
  let ofs = 0;
  for (const p of parts) {
    positions.push(...p.positions); normals.push(...p.normals); uvs.push(...p.uvs);
    for (const i of p.indices) indices.push(i + ofs);
    ofs += p.positions.length / 3;
  }
  return { positions, normals, uvs, indices };
}

function appendMorphMesh(doc, buf, scene, name, geom, rgb, roughness, isFemale) {
  const mat = doc.createMaterial(`${name}_Mat`)
    .setBaseColorFactor([...rgb, 1.0])
    .setRoughnessFactor(roughness)
    .setMetallicFactor(0.0)
    .setDoubleSided(name !== 'Human_Body');

  const prim = doc.createPrimitive()
    .setAttribute('POSITION', doc.createAccessor().setType('VEC3').setArray(new Float32Array(geom.positions)).setBuffer(buf))
    .setAttribute('NORMAL', doc.createAccessor().setType('VEC3').setArray(new Float32Array(geom.normals)).setBuffer(buf))
    .setAttribute('TEXCOORD_0', doc.createAccessor().setType('VEC2').setArray(new Float32Array(geom.uvs)).setBuffer(buf))
    .setIndices(doc.createAccessor().setType('SCALAR').setArray(new Uint32Array(geom.indices)).setBuffer(buf))
    .setMaterial(mat);

  for (const mName of MORPH_NAMES) {
    const delta = new Float32Array(geom.positions.length);
    for (let i = 0; i < geom.positions.length; i += 3) {
      const [dx, dy, dz] = evalSpatialMorph(geom.positions[i], geom.positions[i + 1], geom.positions[i + 2], mName, isFemale);
      delta[i] = dx; delta[i + 1] = dy; delta[i + 2] = dz;
    }
    prim.addTarget(doc.createPrimitiveTarget(mName).setAttribute('POSITION', doc.createAccessor().setType('VEC3').setArray(delta).setBuffer(buf)));
  }

  // BẮT BUỘC gán targetNames trong extras để THREE.GLTFLoader ánh xạ đúng morphTargetDictionary
  const mesh = doc.createMesh(name).addPrimitive(prim).setWeights([0, 0, 0, 0, 0, 0]).setExtras({ targetNames: MORPH_NAMES });
  scene.addChild(doc.createNode(name).setMesh(mesh));
}

function getAnatomicalProfile(isFemale) {
  // Thân chính từ đáy chậu (0.82) -> ngực -> cổ -> đỉnh đầu (1.70)
  const torsoAndHead = isFemale ? [
    { y: 0.80, rx: 0.140, rz: 0.095, cz: -0.005 },
    { y: 0.86, rx: 0.168, rz: 0.112, cz: -0.008 }, // hông nữ
    { y: 0.94, rx: 0.145, rz: 0.096, cz: 0.000 },
    { y: 1.01, rx: 0.122, rz: 0.086, cz: 0.004 },  // eo thắt
    { y: 1.11, rx: 0.140, rz: 0.100, cz: 0.008 },
    { y: 1.19, rx: 0.156, rz: 0.118, cz: 0.015 },  // ngực nữ
    { y: 1.28, rx: 0.158, rz: 0.102, cz: 0.006 },
    { y: 1.35, rx: 0.168, rz: 0.092, cz: 0.000 },  // vai
    { y: 1.39, rx: 0.095, rz: 0.070, cz: 0.000 },
    { y: 1.42, rx: 0.048, rz: 0.048, cz: 0.004 },  // cổ
    { y: 1.47, rx: 0.046, rz: 0.048, cz: 0.006 },
    { y: 1.50, rx: 0.068, rz: 0.078, cz: 0.010 },  // cằm/hàm
    { y: 1.56, rx: 0.082, rz: 0.094, cz: 0.012 },  // đầu
    { y: 1.63, rx: 0.078, rz: 0.088, cz: 0.006 },
    { y: 1.68, rx: 0.052, rz: 0.058, cz: 0.002 },
    { y: 1.70, rx: 0.010, rz: 0.010, cz: 0.000 }
  ] : [
    { y: 0.80, rx: 0.138, rz: 0.096, cz: 0.000 },
    { y: 0.86, rx: 0.152, rz: 0.105, cz: -0.002 }, // hông nam
    { y: 0.94, rx: 0.145, rz: 0.100, cz: 0.002 },
    { y: 1.01, rx: 0.140, rz: 0.098, cz: 0.006 },  // eo nam
    { y: 1.12, rx: 0.154, rz: 0.108, cz: 0.010 },
    { y: 1.22, rx: 0.172, rz: 0.118, cz: 0.012 },  // ngực nam
    { y: 1.31, rx: 0.184, rz: 0.110, cz: 0.006 },
    { y: 1.36, rx: 0.194, rz: 0.102, cz: 0.000 },  // vai rộng nam
    { y: 1.40, rx: 0.112, rz: 0.078, cz: 0.000 },
    { y: 1.43, rx: 0.056, rz: 0.056, cz: 0.004 },  // cổ
    { y: 1.48, rx: 0.054, rz: 0.056, cz: 0.006 },
    { y: 1.51, rx: 0.074, rz: 0.084, cz: 0.010 },
    { y: 1.57, rx: 0.086, rz: 0.098, cz: 0.012 },
    { y: 1.64, rx: 0.080, rz: 0.090, cz: 0.006 },
    { y: 1.685, rx: 0.052, rz: 0.058, cz: 0.002 },
    { y: 1.70, rx: 0.010, rz: 0.010, cz: 0.000 }
  ];

  // Thân áo tách từ eo (0.88) lên cổ (1.41) để không biến dạng đầu
  const torsoGarment = torsoAndHead.filter((s) => s.y >= 0.86 && s.y <= 1.42);

  // Tay trái & Tay phải nghiêng chữ A thanh thoát
  const makeArm = (side) => {
    const shX = isFemale ? 0.168 : 0.192;
    const armR = isFemale ? 0.042 : 0.049;
    return [
      { y: 1.36, cx: side * (shX - 0.02), cz: 0.000, rx: armR * 1.15, rz: armR * 1.10 },
      { y: 1.30, cx: side * (shX + 0.025), cz: 0.002, rx: armR, rz: armR },
      { y: 1.18, cx: side * (shX + 0.068), cz: 0.005, rx: armR * 0.90, rz: armR * 0.90 }, // bắp tay
      { y: 1.07, cx: side * (shX + 0.100), cz: 0.010, rx: armR * 0.80, rz: armR * 0.80 }, // khuỷu tay
      { y: 0.95, cx: side * (shX + 0.128), cz: 0.018, rx: armR * 0.72, rz: armR * 0.72 }, // cẳng tay
      { y: 0.84, cx: side * (shX + 0.150), cz: 0.026, rx: armR * 0.56, rz: armR * 0.54 }, // cổ tay
      { y: 0.76, cx: side * (shX + 0.162), cz: 0.032, rx: armR * 0.62, rz: armR * 0.36 }, // bàn tay
      { y: 0.71, cx: side * (shX + 0.168), cz: 0.034, rx: armR * 0.35, rz: armR * 0.22 }
    ];
  };

  // Chân trái & Chân phải chạm đất y = 0.00
  const makeLeg = (side) => {
    const hipX = isFemale ? 0.095 : 0.094;
    const thighR = isFemale ? 0.076 : 0.078;
    return [
      { y: 0.84, cx: side * (hipX - 0.005), cz: 0.000, rx: thighR, rz: thighR * 1.02 },
      { y: 0.72, cx: side * hipX, cz: 0.004, rx: thighR * 0.92, rz: thighR * 0.95 },
      { y: 0.56, cx: side * (hipX + 0.004), cz: 0.006, rx: thighR * 0.76, rz: thighR * 0.78 },
      { y: 0.45, cx: side * (hipX + 0.006), cz: 0.006, rx: thighR * 0.68, rz: thighR * 0.70 }, // đầu gối
      { y: 0.31, cx: side * (hipX + 0.008), cz: -0.004, rx: thighR * 0.66, rz: thighR * 0.68 }, // bắp chân
      { y: 0.14, cx: side * (hipX + 0.010), cz: 0.000, rx: thighR * 0.46, rz: thighR * 0.48 },
      { y: 0.06, cx: side * (hipX + 0.010), cz: 0.004, rx: thighR * 0.45, rz: thighR * 0.48 }, // cổ chân
      { y: 0.03, cx: side * (hipX + 0.012), cz: 0.042, rx: 0.046, rz: 0.092 }, // bàn chân
      { y: 0.00, cx: side * (hipX + 0.012), cz: 0.046, rx: 0.046, rz: 0.096 }  // đế chạm sàn y=0
    ];
  };

  return {
    torsoAndHead,
    torsoGarment,
    armL: makeArm(-1),
    armR: makeArm(1),
    legL: makeLeg(-1),
    legR: makeLeg(1)
  };
}

function buildHumanBody(prof) {
  return mergeParts([
    buildLimbOrTorso(prof.torsoAndHead, 32, 0, true),
    buildLimbOrTorso(prof.armL, 20, 0, true),
    buildLimbOrTorso(prof.armR, 20, 0, true),
    buildLimbOrTorso(prof.legL, 22, 0, false),
    buildLimbOrTorso(prof.legR, 22, 0, false)
  ]);
}

function buildGarments(prof, isFemale) {
  const shortSleeveSlices = (arm) => arm.slice(0, 3); // vai -> bắp tay (y=1.36..1.18)
  const longSleeveSlices = (arm) => arm.slice(0, 6);  // vai -> cổ tay (y=1.36..0.84)
  const upperTorso = prof.torsoGarment.filter((s) => s.y >= 0.90 && s.y <= 1.40);

  // 1. Top_TShirt
  const tShirt = mergeParts([
    buildLimbOrTorso(upperTorso, 32, 0.011, false),
    buildLimbOrTorso(shortSleeveSlices(prof.armL), 20, 0.011, false),
    buildLimbOrTorso(shortSleeveSlices(prof.armR), 20, 0.011, false)
  ]);

  // 2. Top_Polo (áo + cổ bẻ)
  const poloCollar = [
    { y: 1.39, cx: 0, cz: 0.002, rx: isFemale ? 0.070 : 0.078, rz: isFemale ? 0.068 : 0.074 },
    { y: 1.425, cx: 0, cz: 0.004, rx: isFemale ? 0.058 : 0.066, rz: isFemale ? 0.058 : 0.064 },
    { y: 1.445, cx: 0, cz: 0.004, rx: isFemale ? 0.068 : 0.074, rz: isFemale ? 0.068 : 0.072 }
  ];
  const polo = mergeParts([
    buildLimbOrTorso(upperTorso, 32, 0.012, false),
    buildLimbOrTorso(shortSleeveSlices(prof.armL), 20, 0.011, false),
    buildLimbOrTorso(shortSleeveSlices(prof.armR), 20, 0.011, false),
    buildLimbOrTorso(poloCollar, 24, 0.003, false)
  ]);

  // 3. Top_Shirt (sơ mi tay dài + cổ cồn)
  const shirtCollar = [
    { y: 1.39, cx: 0, cz: 0.002, rx: isFemale ? 0.066 : 0.075, rz: isFemale ? 0.066 : 0.072 },
    { y: 1.45, cx: 0, cz: 0.004, rx: isFemale ? 0.056 : 0.064, rz: isFemale ? 0.058 : 0.064 }
  ];
  const shirt = mergeParts([
    buildLimbOrTorso(prof.torsoGarment.filter((s) => s.y >= 0.89 && s.y <= 1.40), 32, 0.012, false),
    buildLimbOrTorso(longSleeveSlices(prof.armL), 20, 0.011, false),
    buildLimbOrTorso(longSleeveSlices(prof.armR), 20, 0.011, false),
    buildLimbOrTorso(shirtCollar, 24, 0.003, false)
  ]);

  // 4. Top_Hoodie (form rộng tay dài + mũ sau gáy)
  const hoodSlices = [
    { y: 1.38, cx: 0, cz: -0.025, rx: 0.115, rz: 0.105 },
    { y: 1.48, cx: 0, cz: -0.055, rx: 0.110, rz: 0.105 },
    { y: 1.56, cx: 0, cz: -0.065, rx: 0.088, rz: 0.092 },
    { y: 1.61, cx: 0, cz: -0.045, rx: 0.045, rz: 0.050 }
  ];
  const hoodie = mergeParts([
    buildLimbOrTorso(prof.torsoGarment.filter((s) => s.y >= 0.88 && s.y <= 1.41), 32, 0.022, false),
    buildLimbOrTorso(longSleeveSlices(prof.armL), 20, 0.019, false),
    buildLimbOrTorso(longSleeveSlices(prof.armR), 20, 0.019, false),
    buildLimbOrTorso(hoodSlices, 22, 0.004, true)
  ]);

  // 5. Bottom_Jeans (eo 0.99 -> đáy chậu 0.82 -> ống quần ôm đến cổ chân 0.07)
  const pelvisBand = prof.torsoGarment.filter((s) => s.y >= 0.82 && s.y <= 1.00);
  const fullLegPant = (leg) => leg.slice(0, 7); // 0.84 -> 0.06
  const jeans = mergeParts([
    buildLimbOrTorso(pelvisBand, 32, 0.010, false),
    buildLimbOrTorso(fullLegPant(prof.legL), 22, 0.010, false),
    buildLimbOrTorso(fullLegPant(prof.legR), 22, 0.010, false)
  ]);

  // 6. Bottom_Trousers (quần tây ống suông rộng hơn)
  const trousers = mergeParts([
    buildLimbOrTorso(pelvisBand, 32, 0.013, false),
    buildLimbOrTorso(fullLegPant(prof.legL), 22, 0.017, false),
    buildLimbOrTorso(fullLegPant(prof.legR), 22, 0.017, false)
  ]);

  // 7. Bottom_Shorts (quần short ngang gối)
  const shortLeg = (leg) => leg.slice(0, 4); // 0.84 -> 0.45
  const shorts = mergeParts([
    buildLimbOrTorso(pelvisBand, 32, 0.012, false),
    buildLimbOrTorso(shortLeg(prof.legL), 22, 0.015, false),
    buildLimbOrTorso(shortLeg(prof.legR), 22, 0.015, false)
  ]);

  // 8. Full_Dress (đầm liền thân trên + tà váy xòe qua gối, bao trùm 2 đùi không xuyên)
  const dressSlices = [
    { y: 0.44, cx: 0, cz: 0.000, rx: 0.275, rz: 0.200 },
    { y: 0.60, cx: 0, cz: 0.000, rx: 0.230, rz: 0.165 },
    { y: 0.76, cx: 0, cz: -0.004, rx: 0.190, rz: 0.135 },
    ...prof.torsoGarment.filter((s) => s.y >= 0.86 && s.y <= 1.40)
  ];
  const dress = mergeParts([
    buildLimbOrTorso(dressSlices, 34, 0.013, false),
    buildLimbOrTorso(shortSleeveSlices(prof.armL), 20, 0.011, false),
    buildLimbOrTorso(shortSleeveSlices(prof.armR), 20, 0.011, false)
  ]);

  return {
    Top_TShirt: tShirt,
    Top_Polo: polo,
    Top_Shirt: shirt,
    Top_Hoodie: hoodie,
    Bottom_Jeans: jeans,
    Bottom_Trousers: trousers,
    Bottom_Shorts: shorts,
    Full_Dress: dress
  };
}

async function generateAvatarGlb(gender) {
  const isFemale = gender === 'female';
  const doc = new Document();
  const buf = doc.createBuffer('main');
  const scene = doc.createScene('Scene');
  const prof = getAnatomicalProfile(isFemale);

  // Da người mẫu
  const skinColor = isFemale ? [0.91, 0.74, 0.63] : [0.89, 0.71, 0.60];
  appendMorphMesh(doc, buf, scene, 'Human_Body', buildHumanBody(prof), skinColor, 0.68, isFemale);

  // 8 phôi trang phục
  const garments = buildGarments(prof, isFemale);
  const defaults = {
    Top_TShirt: [[0.97, 0.98, 0.99], 0.85],
    Top_Polo: [[0.12, 0.23, 0.37], 0.86],
    Top_Shirt: [[0.95, 0.96, 0.98], 0.80],
    Top_Hoodie: [[0.44, 0.45, 0.49], 0.94],
    Bottom_Jeans: [[0.17, 0.30, 0.49], 0.92],
    Bottom_Trousers: [[0.10, 0.10, 0.12], 0.85],
    Bottom_Shorts: [[0.25, 0.38, 0.18], 0.88],
    Full_Dress: [[0.78, 0.24, 0.34], 0.34]
  };
  for (const [name, geom] of Object.entries(garments)) {
    const [rgb, rough] = defaults[name];
    appendMorphMesh(doc, buf, scene, name, geom, rgb, rough, isFemale);
  }

  const io = new NodeIO();
  const outPath = path.join(modelsDir, `avatar_${gender}.glb`);
  await io.write(outPath, doc);
  const stat = await fs.stat(outPath);
  console.log(`Generated ${outPath} (${(stat.size / 1024).toFixed(1)} KB) with Human_Body + 8 garments x 6 morph targets`);
}

async function main() {
  await fs.mkdir(modelsDir, { recursive: true });
  await generateAvatarGlb('male');
  await generateAvatarGlb('female');
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});

import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import sharp from 'sharp';
import { NodeIO } from '@gltf-transform/core';
import { KHRONOS_EXTENSIONS, KHRTextureWebP } from '@gltf-transform/extensions';
import { dedup, prune } from '@gltf-transform/functions';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const rootDir = path.resolve(__dirname, '..', '..');
const modelsDir = path.join(rootDir, 'DoAnCoSo', 'wwwroot', 'models');

const GARMENT_NAMES = new Set([
  'Top_TShirt', 'Top_Polo', 'Top_Shirt', 'Top_Hoodie',
  'Bottom_Jeans', 'Bottom_Trousers', 'Bottom_Shorts', 'Full_Dress'
]);
const EXPECTED_MORPHS = ['Fat', 'Thin', 'ShoulderWidth', 'ChestSize', 'WaistWidth', 'HipWidth'];

async function normalizeNeutralClothTexture(imgBuffer) {
  const { data, info } = await sharp(imgBuffer)
    .ensureAlpha()
    .raw()
    .toBuffer({ resolveWithObject: true });

  const n = info.width * info.height;
  const lum = new Float32Array(n);
  let sum = 0;
  let count = 0;
  for (let i = 0; i < n; i++) {
    const o = i * 4;
    const a = data[o + 3];
    const y = 0.299 * data[o] + 0.587 * data[o + 1] + 0.114 * data[o + 2];
    lum[i] = y;
    if (a > 16) {
      sum += y;
      count++;
    }
  }

  const mean = count > 0 ? sum / count : 128;
  // Compute std dev to stretch/preserve subtle seam & fold contrast around target mean ~222
  let sq = 0;
  for (let i = 0; i < n; i++) {
    if (data[i * 4 + 3] > 16) {
      const d = lum[i] - mean;
      sq += d * d;
    }
  }
  const std = count > 0 ? Math.sqrt(sq / count) : 10;
  const targetMean = 224;
  const targetStd = 16;
  const gain = std > 1.5 ? Math.min(2.2, Math.max(0.45, targetStd / std)) : 1.0;

  const out = Buffer.allocUnsafe(data.length);
  for (let i = 0; i < n; i++) {
    const o = i * 4;
    let v = Math.round(targetMean + (lum[i] - mean) * gain);
    if (v < 145) v = 145;
    if (v > 250) v = 250;
    out[o] = v;
    out[o + 1] = v;
    out[o + 2] = v;
    out[o + 3] = data[o + 3];
  }

  return sharp(out, {
    raw: { width: info.width, height: info.height, channels: 4 }
  }).png().toBuffer();
}

async function optimizeGlb(fileName) {
  const fullPath = path.join(modelsDir, fileName);
  const beforeStat = await fs.stat(fullPath);

  const io = new NodeIO().registerExtensions([...KHRONOS_EXTENSIONS, KHRTextureWebP]);
  const doc = await io.read(fullPath);
  doc.createExtension(KHRTextureWebP).setRequired(false);

  // Deduplicate textures/accessors first so we transform each unique texture once
  await doc.transform(dedup(), prune());

  const garmentTexSet = new Set();
  const bodySkinTexSet = new Set();
  const normalOrMrTexSet = new Set();

  for (const node of doc.getRoot().listNodes()) {
    const mesh = node.getMesh();
    if (!mesh) continue;
    const mName = node.getName() || mesh.getName() || '';
    const isGarment = GARMENT_NAMES.has(mName);
    const isBody = mName === 'Human_Body';

    for (const prim of mesh.listPrimitives()) {
      const mat = prim.getMaterial();
      if (!mat) continue;

      const bc = mat.getBaseColorTexture();
      if (isGarment) {
        // Ensure scalar factor doesn't darken Three.js material.color tinting
        const f = mat.getBaseColorFactor();
        if (f[0] < 0.9 || f[1] < 0.9 || f[2] < 0.9) {
          mat.setBaseColorFactor([1, 1, 1, f[3] ?? 1]);
        }
        if (bc) garmentTexSet.add(bc);
      } else if (isBody && bc) {
        bodySkinTexSet.add(bc);
      }

      const nm = mat.getNormalTexture();
      if (nm) normalOrMrTexSet.add(nm);
      const mr = mat.getMetallicRoughnessTexture();
      if (mr) normalOrMrTexSet.add(mr);
      const oc = mat.getOcclusionTexture();
      if (oc) normalOrMrTexSet.add(oc);
    }
  }

  // Normalize garment baseColor textures -> bright neutral grayscale fabric base
  for (const tex of garmentTexSet) {
    const raw = tex.getImage();
    if (!raw) continue;
    const normBuf = await normalizeNeutralClothTexture(raw);
    tex.setImage(normBuf);
    tex.setMimeType('image/png');
  }

  // Resize + encode every texture to WebP (preserves alpha & compresses 5-10x safely)
  for (const tex of doc.getRoot().listTextures()) {
    const img = tex.getImage();
    if (!img || img.length === 0) continue;

    const meta = await sharp(img).metadata();
    const isNormalOrMR = normalOrMrTexSet.has(tex);
    const isBodySkin = bodySkinTexSet.has(tex);

    let maxDim = 512;
    if (isBodySkin) maxDim = 1024;
    else if (garmentTexSet.has(tex)) maxDim = 768;
    else if (!isNormalOrMR) maxDim = 768;

    const w = meta.width || 1024;
    const h = meta.height || 1024;
    let pipeline = sharp(img);
    if (w > maxDim || h > maxDim) {
      pipeline = pipeline.resize(maxDim, maxDim, { fit: 'inside', withoutEnlargement: true });
    }

    const quality = isNormalOrMR ? 80 : (isBodySkin ? 84 : 82);
    const webpBuf = await pipeline.webp({ quality, alphaQuality: 90 }).toBuffer();
    tex.setImage(webpBuf);
    tex.setMimeType('image/webp');
  }

  // Ensure extras.targetNames on every mesh with morph targets
  for (const node of doc.getRoot().listNodes()) {
    const mesh = node.getMesh();
    if (!mesh) continue;
    const prims = mesh.listPrimitives();
    const hasTargets = prims.some((p) => p.listTargets().length > 0);
    if (hasTargets) {
      const ex = mesh.getExtras() || {};
      mesh.setExtras({ ...ex, targetNames: EXPECTED_MORPHS });
      for (const p of prims) {
        if (p.listTargets().length > 0) {
          const pex = p.getExtras() || {};
          p.setExtras({ ...pex, targetNames: EXPECTED_MORPHS });
        }
      }
    }
  }

  await doc.transform(dedup(), prune());

  const tmpPath = fullPath + '.opt.tmp';
  await io.write(tmpPath, doc);

  // Patch primitive.extras.targetNames cleanly in GLB JSON if writer stripped primitive extras
  const glbBuf = await fs.readFile(tmpPath);
  const magic = glbBuf.readUInt32LE(0);
  const version = glbBuf.readUInt32LE(4);
  const jsonLen = glbBuf.readUInt32LE(12);
  const jsonType = glbBuf.readUInt32LE(16);
  const gltfJson = JSON.parse(glbBuf.subarray(20, 20 + jsonLen).toString('utf8'));
  const binChunk = glbBuf.subarray(20 + jsonLen);

  let morphMeshesCount = 0;
  for (const m of (gltfJson.meshes || [])) {
    const prims = m.primitives || [];
    if (prims.some((p) => Array.isArray(p.targets) && p.targets.length > 0)) {
      m.extras = { ...(m.extras || {}), targetNames: EXPECTED_MORPHS };
      for (const p of prims) {
        if (Array.isArray(p.targets) && p.targets.length > 0) {
          p.extras = { ...(p.extras || {}), targetNames: EXPECTED_MORPHS };
        }
      }
      morphMeshesCount++;
    }
  }

  let newJsonBuf = Buffer.from(JSON.stringify(gltfJson), 'utf8');
  const pad = (4 - (newJsonBuf.length % 4)) % 4;
  if (pad > 0) newJsonBuf = Buffer.concat([newJsonBuf, Buffer.alloc(pad, 0x20)]);

  const header = Buffer.alloc(20);
  header.writeUInt32LE(magic, 0);
  header.writeUInt32LE(version, 4);
  header.writeUInt32LE(20 + newJsonBuf.length + binChunk.length, 8);
  header.writeUInt32LE(newJsonBuf.length, 12);
  header.writeUInt32LE(jsonType, 16);

  await fs.writeFile(fullPath, Buffer.concat([header, newJsonBuf, binChunk]));
  await fs.unlink(tmpPath);

  const afterStat = await fs.stat(fullPath);
  const beforeMb = (beforeStat.size / 1024 / 1024).toFixed(2);
  const afterMb = (afterStat.size / 1024 / 1024).toFixed(2);
  console.log(`[DONE] ${fileName}: ${beforeMb} MB -> ${afterMb} MB | morphMeshes=${morphMeshesCount} | uniqueTextures=${doc.getRoot().listTextures().length}`);
}

await optimizeGlb('avatar_male.glb');
await optimizeGlb('avatar_female.glb');

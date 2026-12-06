import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS, EXTTextureWebP } from '@gltf-transform/extensions';
import { dedup, prune, quantize, simplify } from '@gltf-transform/functions';
import { MeshoptSimplifier } from 'meshoptimizer';
import sharp from 'sharp';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const modelsDir = path.resolve(__dirname, '..', '..', 'DoAnCoSo', 'wwwroot', 'models');

const GARMENT_NAMES = new Set([
  'Top_TShirt', 'Top_Polo', 'Top_Shirt', 'Top_Hoodie',
  'Bottom_Jeans', 'Bottom_Trousers', 'Bottom_Shorts', 'Full_Dress'
]);
const EXPECTED_MORPHS = ['Fat', 'Thin', 'ShoulderWidth', 'ChestSize', 'WaistWidth', 'HipWidth'];

async function normalizeNeutralAlbedo(imgBuffer, maxDim = 1024, quality = 84) {
  const { data, info } = await sharp(imgBuffer)
    .resize(maxDim, maxDim, { fit: 'inside', withoutEnlargement: true })
    .ensureAlpha()
    .raw()
    .toBuffer({ resolveWithObject: true });

  const pxCount = info.width * info.height;
  const lums = [];
  for (let i = 0; i < pxCount; i++) {
    const idx = i * 4;
    if (data[idx + 3] > 20) {
      const L = 0.299 * data[idx] + 0.587 * data[idx + 1] + 0.114 * data[idx + 2];
      lums.push(L);
    }
  }
  lums.sort((a, b) => a - b);
  const p05 = lums.length ? lums[Math.floor(lums.length * 0.05)] : 0;
  const p95 = lums.length ? lums[Math.floor(lums.length * 0.95)] : 255;
  const span = Math.max(18, p95 - p05);

  const out = Buffer.alloc(data.length);
  for (let i = 0; i < pxCount; i++) {
    const idx = i * 4;
    const L = 0.299 * data[idx] + 0.587 * data[idx + 1] + 0.114 * data[idx + 2];
    const norm = Math.max(0, Math.min(1, (L - p05) / span));
    // Bright neutral white-grey base (mean ~215, fold shadows ~148, highlights ~245)
    // so Three.js material.color multiplies true-to-hue for light grey, white, black, blue, pink, etc.
    const val = Math.round(148 + Math.pow(norm, 0.72) * 97);
    out[idx] = val;
    out[idx + 1] = val;
    out[idx + 2] = val;
    out[idx + 3] = data[idx + 3];
  }

  return sharp(out, { raw: { width: info.width, height: info.height, channels: 4 } })
    .webp({ quality })
    .toBuffer();
}

async function compressWebP(imgBuffer, maxDim, quality) {
  return sharp(imgBuffer)
    .resize(maxDim, maxDim, { fit: 'inside', withoutEnlargement: true })
    .webp({ quality })
    .toBuffer();
}

async function processFile(fileName) {
  const fullPath = path.join(modelsDir, fileName);
  const origStat = await fs.stat(fullPath);

  const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
  const doc = await io.read(fullPath);
  doc.createExtension(EXTTextureWebP).setRequired(true);

  const garmentAlbedoTextures = new Set();
  const bodyAlbedoTextures = new Set();
  const secondaryTextures = new Set();

  for (const mesh of doc.getRoot().listMeshes()) {
    const mName = mesh.getName();
    const isGarment = GARMENT_NAMES.has(mName);

    for (const prim of mesh.listPrimitives()) {
      const mat = prim.getMaterial();
      const usedTexCoords = new Set([0]);
      if (mat) {
        if (isGarment) {
          // Ensure no dark baked scalar multiplier or specular tex overrides Three.js tint
          mat.setBaseColorFactor([1, 1, 1, 1]);
        }
        if (mName !== 'Perm_Eyes') {
          mat.setExtension('KHR_materials_specular', null);
          mat.setExtension('KHR_materials_ior', null);
        }
        for (const info of [
          mat.getBaseColorTextureInfo(),
          mat.getNormalTextureInfo(),
          mat.getMetallicRoughnessTextureInfo(),
          mat.getOcclusionTextureInfo(),
          mat.getEmissiveTextureInfo()
        ]) {
          if (info) usedTexCoords.add(info.getTexCoord());
        }

        const bc = mat.getBaseColorTexture();
        if (bc) {
          if (isGarment) garmentAlbedoTextures.add(bc);
          else bodyAlbedoTextures.add({ tex: bc, mesh: mName });
        }
        for (const secondary of [
          mat.getNormalTexture(),
          mat.getMetallicRoughnessTexture(),
          mat.getOcclusionTexture(),
          mat.getEmissiveTexture()
        ]) {
          if (secondary) secondaryTextures.add(secondary);
        }
      }

      // Drop unused secondary UV channels & vertex colors to slim geometry buffers
      for (const sem of prim.listSemantics()) {
        if (sem.startsWith('TEXCOORD_')) {
          const idx = Number(sem.split('_')[1] || 0);
          if (!usedTexCoords.has(idx)) prim.setAttribute(sem, null);
        } else if (sem.startsWith('COLOR_') || sem === 'TANGENT') {
          prim.setAttribute(sem, null);
        }
      }
    }
  }

  // Run dedup + prune BEFORE encoding so shared PNGs aren't encoded 15 times
  await doc.transform(
    dedup(),
    prune({ keepAttributes: true, keepLeaves: true })
  );

  // Re-collect live textures after dedup/prune
  const liveTextures = new Set(doc.getRoot().listTextures());

  for (const tex of garmentAlbedoTextures) {
    if (!liveTextures.has(tex)) continue;
    const raw = tex.getImage();
    if (!raw) continue;
    const webp = await normalizeNeutralAlbedo(raw, 1024, 84);
    tex.setImage(webp);
    tex.setMimeType('image/webp');
  }

  const doneBody = new Set();
  for (const item of bodyAlbedoTextures) {
    if (!liveTextures.has(item.tex) || doneBody.has(item.tex) || garmentAlbedoTextures.has(item.tex)) continue;
    doneBody.add(item.tex);
    const raw = item.tex.getImage();
    if (!raw) continue;
    const maxDim = (item.mesh === 'Human_Body' || item.mesh === 'Perm_Eyes') ? 1024 : 512;
    const quality = (item.mesh === 'Human_Body' || item.mesh === 'Perm_Eyes') ? 82 : 76;
    const webp = await compressWebP(raw, maxDim, quality);
    item.tex.setImage(webp);
    item.tex.setMimeType('image/webp');
  }

  for (const tex of secondaryTextures) {
    if (!liveTextures.has(tex) || garmentAlbedoTextures.has(tex) || doneBody.has(tex)) continue;
    const raw = tex.getImage();
    if (!raw) continue;
    const webp = await compressWebP(raw, 384, 76);
    tex.setImage(webp);
    tex.setMimeType('image/webp');
  }

  // Catch any remaining orphan/unreferenced PNG/JPEG texture still in root
  for (const tex of doc.getRoot().listTextures()) {
    if (tex.getMimeType() !== 'image/webp' && tex.getImage()) {
      const webp = await compressWebP(tex.getImage(), 512, 80);
      tex.setImage(webp);
      tex.setMimeType('image/webp');
    }
  }

  // Gently simplify only ultra-dense meshes/clothes (preserving borders & all 6 morph targets) + quantize + prune
  await doc.transform(
    dedup(),
    simplify({ simplifier: MeshoptSimplifier, ratio: 0.52, error: 0.0012, lockBorder: true }),
    quantize({ quantizePosition: 14, quantizeNormal: 8, quantizeTexcoord: 12, quantizeGeneric: 12 }),
    prune({ keepAttributes: true, keepLeaves: true })
  );

  let morphMeshCount = 0;
  for (const mesh of doc.getRoot().listMeshes()) {
    const prims = mesh.listPrimitives();
    const morphCount = prims.reduce((mx, p) => Math.max(mx, p.listTargets().length), 0);
    if (morphCount > 0) {
      if (morphCount !== EXPECTED_MORPHS.length) {
        throw new Error(`${fileName} mesh ${mesh.getName()} has ${morphCount} morph targets (expected ${EXPECTED_MORPHS.length})`);
      }
      mesh.setExtras({ ...(mesh.getExtras() || {}), targetNames: EXPECTED_MORPHS });
      for (const p of prims) {
        if (p.listTargets().length > 0) {
          p.setExtras({ ...(p.getExtras() || {}), targetNames: EXPECTED_MORPHS });
        }
      }
      morphMeshCount++;
    }
  }

  for (const req of GARMENT_NAMES) {
    const found = doc.getRoot().listMeshes().some((m) => m.getName() === req);
    if (!found) throw new Error(`${fileName} missing garment mesh ${req}`);
  }

  await io.write(fullPath, doc);
  const newStat = await fs.stat(fullPath);
  const beforeMB = (origStat.size / (1024 * 1024)).toFixed(2);
  const afterMB = (newStat.size / (1024 * 1024)).toFixed(2);
  console.log(`[DONE] ${fileName}: ${beforeMB} MB -> ${afterMB} MB | textures=${doc.getRoot().listTextures().length} | morphMeshes=${morphMeshCount}`);
}

async function main() {
  await processFile('avatar_male.glb');
  await processFile('avatar_female.glb');
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});

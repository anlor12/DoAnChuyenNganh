import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const rootDir = path.resolve(__dirname, '..', '..');
const modelsDir = path.join(rootDir, 'DoAnCoSo', 'wwwroot', 'models');

const EXPECTED_MESHES = [
  'Human_Body',
  'Top_TShirt', 'Top_Polo', 'Top_Shirt', 'Top_Hoodie',
  'Bottom_Jeans', 'Bottom_Trousers', 'Bottom_Shorts', 'Full_Dress'
];
const EXPECTED_MORPHS = ['Fat', 'Thin', 'ShoulderWidth', 'ChestSize', 'WaistWidth', 'HipWidth'];

async function verifyAndFix(fileName) {
  const fullPath = path.join(modelsDir, fileName);
  const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
  const doc = await io.read(fullPath);

  const root = doc.getRoot();
  const nodes = root.listNodes();
  const meshes = root.listMeshes();
  const meshNames = [];
  let updated = false;

  for (const node of nodes) {
    const mesh = node.getMesh();
    if (!mesh) continue;
    const mName = node.getName() || mesh.getName();
    meshNames.push(mName);
    if (!mesh.getName()) mesh.setName(mName);

    const extras = mesh.getExtras() || {};
    const prim = mesh.listPrimitives()[0];
    const targetCount = prim ? prim.listTargets().length : 0;
    const posAttr = prim ? prim.getAttribute('POSITION') : null;
    const vCount = posAttr ? posAttr.getCount() : 0;

    if (targetCount > 0 && (!Array.isArray(extras.targetNames) || extras.targetNames.length !== EXPECTED_MORPHS.length)) {
      mesh.setExtras({ ...extras, targetNames: EXPECTED_MORPHS });
      updated = true;
    }
    console.log(`  - ${mName}: ${vCount} verts, ${targetCount} morph targets, targetNames=${JSON.stringify((mesh.getExtras() || {}).targetNames || [])}`);
  }

  for (const req of EXPECTED_MESHES) {
    if (!meshNames.includes(req)) {
      throw new Error(`${fileName} missing expected mesh '${req}'. Found: ${meshNames.join(', ')}`);
    }
  }

  if (updated) {
    await io.write(fullPath, doc);
    console.log(`  [PATCHED] Added extras.targetNames to ${fileName}`);
  }
  const stat = await fs.stat(fullPath);
  console.log(`[VERIFIED] ${fileName}: ${meshes.length} meshes, ${(stat.size / 1024).toFixed(1)} KB`);
}

async function main() {
  await verifyAndFix('avatar_male.glb');
  await verifyAndFix('avatar_female.glb');
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});

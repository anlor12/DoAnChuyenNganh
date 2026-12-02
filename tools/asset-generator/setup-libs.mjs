import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const rootDir = path.resolve(__dirname, '..', '..');
const wwwrootLib = path.join(rootDir, 'DoAnCoSo', 'wwwroot', 'lib');

async function copyDir(src, dest) {
  await fs.mkdir(dest, { recursive: true });
  const entries = await fs.readdir(src, { withFileTypes: true });
  for (const entry of entries) {
    const s = path.join(src, entry.name);
    const d = path.join(dest, entry.name);
    if (entry.isDirectory()) {
      await copyDir(s, d);
    } else {
      await fs.copyFile(s, d);
    }
  }
}

async function main() {
  // 1. Copy Three.js build & examples/jsm
  const threeBuildSrc = path.join(__dirname, 'node_modules', 'three', 'build');
  const threeBuildDest = path.join(wwwrootLib, 'three', 'build');
  await copyDir(threeBuildSrc, threeBuildDest);
  console.log('Copied Three.js build ->', threeBuildDest);

  const threeJsmSrc = path.join(__dirname, 'node_modules', 'three', 'examples', 'jsm');
  const threeJsmDest = path.join(wwwrootLib, 'three', 'examples', 'jsm');
  await copyDir(threeJsmSrc, threeJsmDest);
  console.log('Copied Three.js jsm ->', threeJsmDest);

  // 2. Copy MediaPipe tasks-vision bundle & wasm
  const mpSrc = path.join(__dirname, 'node_modules', '@mediapipe', 'tasks-vision');
  const mpDest = path.join(wwwrootLib, 'mediapipe');
  await fs.mkdir(mpDest, { recursive: true });
  await fs.copyFile(path.join(mpSrc, 'vision_bundle.mjs'), path.join(mpDest, 'vision_bundle.mjs'));
  if (await fs.stat(path.join(mpSrc, 'wasm')).catch(() => null)) {
    await copyDir(path.join(mpSrc, 'wasm'), path.join(mpDest, 'wasm'));
  }
  console.log('Copied MediaPipe vision_bundle & wasm ->', mpDest);

  // 3. Download pose_landmarker_lite.task safely
  const modelUrl = 'https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task';
  const modelDest = path.join(mpDest, 'pose_landmarker_lite.task');
  try {
    const resp = await fetch(modelUrl);
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const arr = new Uint8Array(await resp.arrayBuffer());
    await fs.writeFile(modelDest, arr);
    console.log(`Downloaded pose_landmarker_lite.task (${(arr.byteLength / 1024 / 1024).toFixed(2)} MB)`);
  } catch (err) {
    console.warn('Warning: Could not download pose_landmarker_lite.task offline (runtime CDN fallback remains active):', err.message);
  }
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});

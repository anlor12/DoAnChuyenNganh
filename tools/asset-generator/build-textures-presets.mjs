import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const rootDir = path.resolve(__dirname, '..', '..');
const fabricsDir = path.join(rootDir, 'DoAnCoSo', 'wwwroot', 'textures', 'fabrics');
const samplesDir = path.join(rootDir, 'DoAnCoSo', 'wwwroot', 'samples', 'tryon');

const FABRICS = {
  'cotton_weave.svg': `<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
    <rect width="128" height="128" fill="#ffffff"/>
    <g stroke="#e2e8f0" stroke-width="1" opacity="0.65">
      <path d="M0 8h128M0 24h128M0 40h128M0 56h128M0 72h128M0 88h128M0 104h128M0 120h128"/>
      <path d="M8 0v128M24 0v128M40 0v128M56 0v128M72 0v128M88 0v128M104 0v128M120 0v128"/>
    </g>
    <g stroke="#f1f5f9" stroke-width="1" opacity="0.8">
      <path d="M0 16h128M0 48h128M0 80h128M0 112h128"/>
      <path d="M16 0v128M48 0v128M80 0v128M112 0v128"/>
    </g>
  </svg>`,

  'denim_blue.svg': `<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
    <defs>
      <pattern id="twill" width="16" height="16" patternUnits="userSpaceOnUse">
        <rect width="16" height="16" fill="#d8e4f0"/>
        <path d="M-4,4 l8,-8 M0,16 l16,-16 M12,20 l8,-8" stroke="#9bb7d4" stroke-width="2"/>
        <path d="M0,8 l8,-8 M8,16 l8,-8" stroke="#eef4fa" stroke-width="1" opacity="0.7"/>
      </pattern>
    </defs>
    <rect width="128" height="128" fill="url(#twill)"/>
  </svg>`,

  'denim_dark.svg': `<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
    <defs>
      <pattern id="twillDark" width="16" height="16" patternUnits="userSpaceOnUse">
        <rect width="16" height="16" fill="#c7d2de"/>
        <path d="M-4,4 l8,-8 M0,16 l16,-16 M12,20 l8,-8" stroke="#64748b" stroke-width="2.2" opacity="0.55"/>
        <path d="M0,12 l12,-12" stroke="#f8fafc" stroke-width="0.9" opacity="0.45"/>
      </pattern>
    </defs>
    <rect width="128" height="128" fill="url(#twillDark)"/>
  </svg>`,

  'plaid_check.svg': `<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
    <rect width="128" height="128" fill="#f8fafc"/>
    <rect x="0" y="0" width="64" height="128" fill="#cbd5e1" opacity="0.35"/>
    <rect x="0" y="0" width="128" height="64" fill="#cbd5e1" opacity="0.35"/>
    <path d="M0 32h128M0 96h128M32 0v128M96 0v128" stroke="#475569" stroke-width="3" opacity="0.55"/>
    <path d="M0 64h128M64 0v128" stroke="#94a3b8" stroke-width="1.5" stroke-dasharray="4 4"/>
  </svg>`,

  'polo_pique.svg': `<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
    <defs>
      <pattern id="pique" width="16" height="16" patternUnits="userSpaceOnUse">
        <rect width="16" height="16" fill="#f8fafc"/>
        <polygon points="8,1 14,8 8,15 2,8" fill="#e2e8f0" opacity="0.7"/>
        <circle cx="8" cy="8" r="1.5" fill="#cbd5e1"/>
      </pattern>
    </defs>
    <rect width="128" height="128" fill="url(#pique)"/>
  </svg>`,

  'silk_floral.svg': `<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
    <defs>
      <linearGradient id="sheen" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0%" stop-color="#ffffff"/>
        <stop offset="50%" stop-color="#f1f5f9"/>
        <stop offset="100%" stop-color="#ffffff"/>
      </linearGradient>
    </defs>
    <rect width="128" height="128" fill="url(#sheen)"/>
    <g fill="#cbd5e1" opacity="0.55">
      <circle cx="32" cy="32" r="10"/>
      <circle cx="96" cy="96" r="10"/>
      <circle cx="96" cy="32" r="6"/>
      <circle cx="32" cy="96" r="6"/>
    </g>
    <g fill="#f8fafc">
      <circle cx="32" cy="32" r="4"/>
      <circle cx="96" cy="96" r="4"/>
    </g>
  </svg>`,

  'wool_knit.svg': `<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
    <defs>
      <pattern id="knit" width="16" height="16" patternUnits="userSpaceOnUse">
        <rect width="16" height="16" fill="#f1f5f9"/>
        <path d="M2 2 L8 12 L14 2" fill="none" stroke="#94a3b8" stroke-width="2" stroke-linecap="round"/>
        <path d="M2 10 L8 20 L14 10" fill="none" stroke="#cbd5e1" stroke-width="2" stroke-linecap="round"/>
      </pattern>
    </defs>
    <rect width="128" height="128" fill="url(#knit)"/>
  </svg>`,

  'streetwear_graphic.svg': `<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
    <rect width="128" height="128" fill="#f8fafc"/>
    <path d="M0 0L128 128M128 0L0 128" stroke="#e2e8f0" stroke-width="2"/>
    <rect x="24" y="24" width="80" height="80" fill="none" stroke="#94a3b8" stroke-width="2.5"/>
    <text x="64" y="69" font-family="sans-serif" font-weight="800" font-size="14" text-anchor="middle" fill="#64748b" letter-spacing="2">STUDIO</text>
  </svg>`
};

function makePresetSvg(label, sub, shoulderW, waistW, hipW, accent) {
  const cx = 120;
  return `<svg xmlns="http://www.w3.org/2000/svg" width="240" height="320" viewBox="0 0 240 320">
    <rect width="240" height="320" rx="14" fill="#f8fafc"/>
    <circle cx="${cx}" cy="44" r="18" fill="#e5b89b"/>
    <rect x="${cx - 7}" y="60" width="14" height="14" rx="4" fill="#e5b89b"/>
    <path d="M ${cx - shoulderW} 76 Q ${cx} 70 ${cx + shoulderW} 76 L ${cx + waistW} 152 L ${cx + hipW} 185 L ${cx - hipW} 185 L ${cx - waistW} 152 Z" fill="${accent}" opacity="0.9"/>
    <path d="M ${cx - shoulderW} 78 L ${cx - shoulderW - 18} 158 M ${cx + shoulderW} 78 L ${cx + shoulderW + 18} 158" stroke="#e5b89b" stroke-width="12" stroke-linecap="round"/>
    <path d="M ${cx - hipW + 12} 185 L ${cx - hipW + 10} 284 M ${cx + hipW - 12} 185 L ${cx + hipW - 10} 284" stroke="#1e293b" stroke-width="18" stroke-linecap="round"/>
    <text x="${cx}" y="304" font-family="sans-serif" font-size="11" font-weight="700" text-anchor="middle" fill="#334155">${label} • ${sub}</text>
  </svg>`;
}

const PRESETS = [
  {
    id: 'slim',
    name: 'Dáng Thanh Mảnh',
    subtitle: '165 cm • 52 kg',
    gender: 'male',
    heightCm: 165,
    weightKg: 52,
    shoulderCm: 40.5,
    chestCm: 84.0,
    waistCm: 69.0,
    hipCm: 87.5,
    skinHex: '#ECC8B0',
    imageUrl: '/samples/tryon/preset_slim.svg',
    morphTargets: { Fat: 0, Thin: 0.436, ShoulderWidth: 0.18, ChestSize: 0.05, WaistWidth: 0.06, HipWidth: 0.08 }
  },
  {
    id: 'athletic',
    name: 'Dáng Cân Đối (Fit)',
    subtitle: '175 cm • 70 kg',
    gender: 'male',
    heightCm: 175,
    weightKg: 70,
    shoulderCm: 44.5,
    chestCm: 97.5,
    waistCm: 79.0,
    hipCm: 95.5,
    skinHex: '#E5B89B',
    imageUrl: '/samples/tryon/preset_fit.svg',
    morphTargets: { Fat: 0.12, Thin: 0, ShoulderWidth: 0.48, ChestSize: 0.45, WaistWidth: 0.34, HipWidth: 0.34 }
  },
  {
    id: 'plus',
    name: 'Dáng Đầy Đặn (Big)',
    subtitle: '178 cm • 88 kg',
    gender: 'male',
    heightCm: 178,
    weightKg: 88,
    shoulderCm: 47.0,
    chestCm: 109.0,
    waistCm: 94.0,
    hipCm: 106.0,
    skinHex: '#D9A789',
    imageUrl: '/samples/tryon/preset_plus.svg',
    morphTargets: { Fat: 0.548, Thin: 0, ShoulderWidth: 0.62, ChestSize: 0.83, WaistWidth: 0.81, HipWidth: 0.71 }
  }
];

async function main() {
  await fs.mkdir(fabricsDir, { recursive: true });
  for (const [name, svg] of Object.entries(FABRICS)) {
    await fs.writeFile(path.join(fabricsDir, name), svg, 'utf8');
  }
  console.log(`Generated ${Object.keys(FABRICS).length} SVG fabric textures ->`, fabricsDir);

  await fs.mkdir(samplesDir, { recursive: true });
  await fs.writeFile(path.join(samplesDir, 'presets.json'), JSON.stringify(PRESETS, null, 2), 'utf8');
  await fs.writeFile(path.join(samplesDir, 'preset_slim.svg'), makePresetSvg('Thanh Mảnh', '165cm / 52kg', 32, 22, 26, '#3b82f6'), 'utf8');
  await fs.writeFile(path.join(samplesDir, 'preset_fit.svg'), makePresetSvg('Cân Đối', '175cm / 70kg', 38, 28, 30, '#10b981'), 'utf8');
  await fs.writeFile(path.join(samplesDir, 'preset_plus.svg'), makePresetSvg('Đầy Đặn', '178cm / 88kg', 44, 42, 42, '#f59e0b'), 'utf8');
  console.log('Generated 3 TryOn presets & illustrations ->', samplesDir);
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});

export function evaluateGarmentSizes(userMetrics, sizeRows = [], slot = 'top', stretchPct = 5.0) {
  if (!sizeRows || sizeRows.length === 0) return { recommendedSize: 'M', evaluations: {} };
  const stretchFactor = 1 + (Number(stretchPct) || 5) / 100;
  const evaluations = {};
  let bestSize = sizeRows[0].kichCo;
  let bestScore = -999;

  for (const row of sizeRows) {
    const zones = [];
    if (slot !== 'bottom' && row.vongNgucCm > 0)
      zones.push({ key: 'chest', label: 'Vòng ngực', user: userMetrics.chestCm, garment: row.vongNgucCm });
    if (row.vongEoCm > 0)
      zones.push({ key: 'waist', label: 'Vòng eo', user: userMetrics.waistCm, garment: row.vongEoCm });
    if (slot !== 'top' && row.vongHongCm > 0)
      zones.push({ key: 'hip', label: 'Vòng hông', user: userMetrics.hipCm, garment: row.vongHongCm });

    let score = 100;
    const zoneDetails = zones.map((z) => {
      const maxAllow = z.garment * stretchFactor;
      const ease = z.garment - z.user;
      if (z.user > maxAllow) { score -= 55; return { ...z, status: 'TOO_TIGHT', badge: 'Chật căng', color: '#EF4444' }; }
      if (ease < 2.5)        { score -= 12; return { ...z, status: 'SLIM', badge: 'Ôm sát', color: '#F59E0B' }; }
      if (ease <= 13)        { score += 10; return { ...z, status: 'PERFECT', badge: 'Vừa đẹp', color: '#10B981' }; }
      score -= Math.min(35, (ease - 13) * 2.5);
      return { ...z, status: 'LOOSE', badge: 'Rộng rãi', color: '#3B82F6' };
    });

    const hasTight = zoneDetails.some((d) => d.status === 'TOO_TIGHT');
    const overallColor = hasTight ? '#EF4444'
      : zoneDetails.some((d) => d.status === 'SLIM') ? '#F59E0B'
      : zoneDetails.every((d) => d.status === 'PERFECT') ? '#10B981' : '#3B82F6';

    evaluations[row.kichCo] = { size: row.kichCo, score, overallColor, zoneDetails };
    if (score > bestScore) { bestScore = score; bestSize = row.kichCo; }
  }
  return { recommendedSize: bestSize, evaluations };
}

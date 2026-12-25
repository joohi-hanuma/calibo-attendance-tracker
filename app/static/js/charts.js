/* Pure SVG Colourful Charts: Area Trend, Donut Ring & Vertical Bar Chart (Zero CDN Deps) */
window.CaliboCharts = (() => {
  const { esc } = window.CaliboAPI;
  let gradSeq = 0;

  function tintHex(hex, ratio = 0.24) {
    const clean = String(hex || '#70d69a').replace('#', '').trim();
    if (clean.length !== 6) return hex;
    const r = parseInt(clean.slice(0, 2), 16);
    const g = parseInt(clean.slice(2, 4), 16);
    const b = parseInt(clean.slice(4, 6), 16);
    const mix = (c) => Math.round(c + (255 - c) * ratio).toString(16).padStart(2, '0');
    return `#${mix(r)}${mix(g)}${mix(b)}`;
  }

  function renderTrendChart(container, points) {
    if (!container) return;
    if (!points || !points.length) {
      container.innerHTML = '<div class="empty-state">No attendance data available yet.</div>';
      return;
    }

    const width = 560;
    const height = 220;
    const padL = 44;
    const padR = 24;
    const padT = 32;
    const padB = 34;
    const plotW = width - padL - padR;
    const plotH = height - padT - padB;

    const minY = Math.max(0, Math.min(60, Math.floor((Math.min(...points.map(p => p.percentage)) - 10) / 10) * 10));
    const maxY = 100;
    const ySpan = Math.max(10, maxY - minY);

    const coords = points.map((p, i) => {
      const x = padL + (points.length === 1 ? plotW / 2 : (i / (points.length - 1)) * plotW);
      const y = padT + (1 - (p.percentage - minY) / ySpan) * plotH;
      return { x, y, ...p };
    });

    const linePath = coords.map((c, i) => `${i === 0 ? 'M' : 'L'} ${c.x.toFixed(1)} ${c.y.toFixed(1)}`).join(' ');
    const areaPath = `${linePath} L ${coords[coords.length - 1].x.toFixed(1)} ${(padT + plotH).toFixed(1)} L ${coords[0].x.toFixed(1)} ${(padT + plotH).toFixed(1)} Z`;

    const gridSteps = 4;
    let gridLines = '';
    for (let s = 0; s <= gridSteps; s++) {
      const val = Math.round(minY + (ySpan * s) / gridSteps);
      const y = padT + (1 - s / gridSteps) * plotH;
      gridLines += `
        <line x1="${padL}" y1="${y.toFixed(1)}" x2="${width - padR}" y2="${y.toFixed(1)}" stroke="#e2e8f4" stroke-dasharray="3 3"/>
        <text x="${padL - 8}" y="${(y + 4).toFixed(1)}" text-anchor="end" fill="#64748b" font-size="11" font-weight="600">${val}%</text>
      `;
    }

    const last = coords[coords.length - 1];
    const calloutW = 56;
    const calloutX = Math.min(width - calloutW - 4, Math.max(padL, last.x - calloutW / 2));
    const calloutY = Math.max(4, last.y - 31);

    const dots = coords.map((c, i) => `
      <circle class="trend-dot" data-idx="${i}" cx="${c.x.toFixed(1)}" cy="${c.y.toFixed(1)}" r="5.5" fill="#ffffff" stroke="#7c3aed" stroke-width="2.8" style="cursor:pointer"/>
      <text x="${c.x.toFixed(1)}" y="${height - 10}" text-anchor="middle" fill="#475569" font-size="11.5" font-weight="700">${esc(c.label)}</text>
    `).join('');

    container.innerHTML = `
      <div class="chart-wrap">
        <svg viewBox="0 0 ${width} ${height}" width="100%" style="display:block;overflow:visible">
          <defs>
            <linearGradient id="caliboTrendStroke" x1="0" y1="0" x2="1" y2="0">
              <stop offset="0%" stop-color="#2563eb"/>
              <stop offset="100%" stop-color="#7c3aed"/>
            </linearGradient>
            <linearGradient id="caliboTrendFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#2563eb" stop-opacity="0.28"/>
              <stop offset="100%" stop-color="#7c3aed" stop-opacity="0.03"/>
            </linearGradient>
          </defs>
          ${gridLines}
          <path d="${areaPath}" fill="url(#caliboTrendFill)"/>
          <path d="${linePath}" fill="none" stroke="url(#caliboTrendStroke)" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>
          <rect x="${calloutX.toFixed(1)}" y="${calloutY.toFixed(1)}" width="${calloutW}" height="23" rx="7" fill="#4338ca"/>
          <text x="${(calloutX + calloutW / 2).toFixed(1)}" y="${(calloutY + 15.5).toFixed(1)}" text-anchor="middle" fill="#ffffff" font-size="11" font-weight="800">${last.percentage.toFixed(1)}%</text>
          ${dots}
        </svg>
        <div class="chart-tooltip"></div>
      </div>
    `;

    const tooltip = container.querySelector('.chart-tooltip');
    const wrap = container.querySelector('.chart-wrap');
    container.querySelectorAll('.trend-dot').forEach(dot => {
      dot.addEventListener('mouseenter', () => {
        const idx = parseInt(dot.dataset.idx, 10);
        const c = coords[idx];
        tooltip.textContent = `${c.label} ${c.year}: ${c.percentage.toFixed(1)}% (${c.total_records} records)`;
        tooltip.style.display = 'block';
        tooltip.style.left = `${(c.x / width) * wrap.clientWidth}px`;
        tooltip.style.top = `${(c.y / height) * wrap.clientHeight}px`;
      });
      dot.addEventListener('mouseleave', () => { tooltip.style.display = 'none'; });
    });
  }

  function renderDonut(container, percentage, { size = 132, stroke = 14, color = '#70d69a', caption = '' } = {}) {
    if (!container) return;
    const pct = Math.max(0, Math.min(100, Number(percentage) || 0));
    const r = (size - stroke) / 2;
    const c = 2 * Math.PI * r;
    const offset = c * (1 - pct / 100);
    const gid = `caliboDonutGrad_${++gradSeq}`;
    const light = tintHex(color, 0.28);
    container.innerHTML = `
      <div style="position:relative;width:${size}px;height:${size}px;margin:0 auto">
        <svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" style="transform:rotate(-90deg);filter:drop-shadow(0 3px 8px rgba(15,30,70,0.08))">
          <defs>
            <linearGradient id="${gid}" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stop-color="${light}"/>
              <stop offset="100%" stop-color="${color}"/>
            </linearGradient>
          </defs>
          <circle cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none" stroke="#e8ecf5" stroke-width="${stroke}"/>
          <circle cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none" stroke="url(#${gid})" stroke-width="${stroke}"
                  stroke-dasharray="${c.toFixed(1)}" stroke-dashoffset="${offset.toFixed(1)}" stroke-linecap="round"/>
        </svg>
        <div style="position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center">
          <span style="font-size:${size < 115 ? 19 : 24}px;font-weight:900;color:var(--navy);line-height:1">${pct.toFixed(1)}%</span>
          ${caption ? `<span style="font-size:11px;font-weight:600;color:var(--text-secondary);margin-top:3px">${esc(caption)}</span>` : ''}
        </div>
      </div>
    `;
  }

  function renderBarChart(container, bars, { height = 200, unit = '', maxVal = null, onClick = null } = {}) {
    if (!container) return;
    if (!bars || !bars.length) {
      container.innerHTML = '<div class="empty-state">No chart data available yet.</div>';
      return;
    }

    const width = 460;
    const padL = 36;
    const padR = 16;
    const padT = 24;
    const padB = 34;
    const plotW = width - padL - padR;
    const plotH = height - padT - padB;
    const peak = maxVal !== null ? maxVal : Math.max(1, ...bars.map(b => Number(b.value) || 0));

    const slotW = plotW / bars.length;
    const barW = Math.min(54, Math.max(18, slotW * 0.56));

    let grid = '';
    for (let s = 0; s <= 4; s++) {
      const y = padT + (1 - s / 4) * plotH;
      const v = Math.round((peak * s) / 4);
      grid += `
        <line x1="${padL}" y1="${y.toFixed(1)}" x2="${width - padR}" y2="${y.toFixed(1)}" stroke="#e2e8f4" stroke-dasharray="3 3"/>
        <text x="${padL - 6}" y="${(y + 4).toFixed(1)}" text-anchor="end" fill="#64748b" font-size="10.5" font-weight="600">${v}${esc(unit)}</text>
      `;
    }

    const gradPrefix = `caliboBarGrad_${++gradSeq}`;
    let barDefs = '';
    const rects = bars.map((b, i) => {
      const val = Math.max(0, Number(b.value) || 0);
      const bh = peak > 0 ? (val / peak) * plotH : 0;
      const x = padL + i * slotW + (slotW - barW) / 2;
      const y = padT + plotH - bh;
      const shortLbl = b.label.length > 10 ? b.label.slice(0, 9) + '…' : b.label;
      const baseColor = b.color || '#75aef5';
      const lightColor = tintHex(baseColor, 0.28);
      const gid = `${gradPrefix}_${i}`;
      barDefs += `
        <linearGradient id="${gid}" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="${lightColor}"/>
          <stop offset="100%" stop-color="${baseColor}"/>
        </linearGradient>`;
      return `
        <g class="bar-item" data-idx="${i}" style="cursor:${onClick ? 'pointer' : 'default'}">
          <rect x="${x.toFixed(1)}" y="${padT}" width="${barW.toFixed(1)}" height="${plotH}" rx="7" fill="#f1f3f6"/>
          <rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW.toFixed(1)}" height="${Math.max(0, bh).toFixed(1)}" rx="7" fill="url(#${gid})" stroke="rgba(255,255,255,0.55)" stroke-width="1"/>
          <text x="${(x + barW / 2).toFixed(1)}" y="${Math.max(13, y - 6).toFixed(1)}" text-anchor="middle" fill="#0f1e46" font-size="11" font-weight="800">${val}${esc(unit)}</text>
          <text x="${(x + barW / 2).toFixed(1)}" y="${height - 10}" text-anchor="middle" fill="#475569" font-size="10.2" font-weight="700">${esc(shortLbl)}</text>
        </g>
      `;
    }).join('');

    container.innerHTML = `
      <div class="chart-wrap">
        <svg viewBox="0 0 ${width} ${height}" width="100%" style="display:block;filter:drop-shadow(0 2px 5px rgba(15,30,70,0.06))"><defs>${barDefs}</defs>${grid}${rects}</svg>
        <div class="chart-tooltip"></div>
      </div>
    `;

    const tooltip = container.querySelector('.chart-tooltip');
    const wrap = container.querySelector('.chart-wrap');
    container.querySelectorAll('.bar-item').forEach(el => {
      const idx = parseInt(el.dataset.idx, 10);
      const b = bars[idx];
      el.addEventListener('mouseenter', () => {
        tooltip.textContent = `${b.tooltip || b.label}: ${b.value}${unit}`;
        tooltip.style.display = 'block';
        const cx = padL + idx * slotW + slotW / 2;
        tooltip.style.left = `${(cx / width) * wrap.clientWidth}px`;
        tooltip.style.top = `18px`;
      });
      el.addEventListener('mouseleave', () => { tooltip.style.display = 'none'; });
      if (onClick) el.addEventListener('click', () => onClick(b));
    });
  }

  return { renderTrendChart, renderDonut, renderBarChart };
})();

/* Interactive High-Visibility Monthly Attendance Calendar Widget */
window.CaliboCalendar = (() => {
  const { esc, formatDate, statusBadge, openModal, closeModal } = window.CaliboAPI;
  const DOW = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

  function openDayModal(day, onApplyLeave) {
    const statusText = day.status === 'on_leave' ? 'Approved Leave'
      : day.status === 'unmarked' ? 'Not Marked'
      : day.status.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase());

    const m = openModal({
      title: `Attendance Details — ${formatDate(day.date)}`,
      bodyHtml: `
        <div class="form-grid">
          <div class="form-group">
            <label>Date</label>
            <div style="font-weight:700;color:var(--navy)">${esc(formatDate(day.date))}</div>
          </div>
          <div class="form-group">
            <label>Status</label>
            <div>${statusBadge(day.status)} ${day.is_today ? '<span class="badge badge-purple">Today</span>' : ''}</div>
          </div>
          <div class="form-group full">
            <label>Label / Holiday</label>
            <div>${esc(day.label || statusText)}</div>
          </div>
          <div class="form-group full">
            <label>Remarks</label>
            <div>${esc(day.remarks || 'No remarks recorded for this date.')}</div>
          </div>
          ${day.has_pending_leave ? '<div class="form-group full"><div class="banner warning" style="margin:0">There is a <strong>pending leave application</strong> covering this date.</div></div>' : ''}
        </div>
      `,
      footerHtml: `
        ${onApplyLeave ? '<button type="button" class="btn btn-primary btn-sm" id="dayApplyLeaveBtn">Apply Leave for This Date</button>' : ''}
        <button type="button" class="btn btn-secondary btn-sm" id="dayCloseBtn">Close</button>
      `,
    });
    m.querySelector('#dayCloseBtn').onclick = closeModal;
    const applyBtn = m.querySelector('#dayApplyLeaveBtn');
    if (applyBtn && onApplyLeave) {
      applyBtn.onclick = () => {
        closeModal();
        onApplyLeave(day.date);
      };
    }
  }

  function render(container, data, { large = false, onPrev, onNext, onDayClick, onApplyLeave } = {}) {
    if (!container || !data) return;
    let cells = DOW.map(d => `<div class="cal-dow">${d}</div>`).join('');
    for (let i = 0; i < data.first_weekday_sun0; i++) {
      cells += '<div class="cal-day empty"></div>';
    }
    data.days.forEach((day, idx) => {
      const classes = ['cal-day', day.status, 'interactive'];
      if (large) classes.push('large');
      if (day.is_today) classes.push('today');
      const tip = [day.date, day.label || day.status, day.remarks, day.has_pending_leave ? '(Pending leave)' : '']
        .filter(Boolean).join(' • ');
      const shortTag = day.status === 'present' ? 'Present'
        : day.status === 'absent' ? 'Absent'
        : day.status === 'late' ? 'Late'
        : day.status === 'on_leave' ? 'Leave'
        : day.status === 'holiday' ? (day.label || 'Holiday')
        : day.status === 'weekend' ? 'Off'
        : '';
      cells += `
        <button type="button" class="${classes.join(' ')}" data-day-idx="${idx}" title="${esc(tip)}" aria-label="${esc(tip)}">
          ${day.has_pending_leave ? '<span class="cal-pending-dot" title="Pending leave request"></span>' : ''}
          <span class="cal-num">${day.day}</span>
          ${large && shortTag ? `<span class="cal-tag">${esc(shortTag)}</span>` : ''}
        </button>
      `;
    });

    container.innerHTML = `
      <div class="cal-header">
        <button type="button" class="btn btn-secondary btn-sm" data-cal="prev" aria-label="Previous month">&larr; Prev</button>
        <div class="cal-month">${esc(data.month_name)}</div>
        <button type="button" class="btn btn-secondary btn-sm" data-cal="next" aria-label="Next month">Next &rarr;</button>
      </div>
      <div class="cal-grid">${cells}</div>
      <div class="cal-legend">
        <span class="legend-item"><span class="legend-swatch" style="background:linear-gradient(180deg,#86E1AC,#70D69A);border:1px solid #4DC07E"></span>Present</span>
        <span class="legend-item"><span class="legend-swatch" style="background:linear-gradient(180deg,#F59D9D,#EF8585);border:1px solid #DF6464"></span>Absent</span>
        <span class="legend-item"><span class="legend-swatch" style="background:linear-gradient(180deg,#FFCF7D,#FFC15C);border:1px solid #E5A33B"></span>Late</span>
        <span class="legend-item"><span class="legend-swatch" style="background:linear-gradient(180deg,#8EC2FB,#75AEF5);border:1px solid #4F90E6"></span>Approved Leave</span>
        <span class="legend-item"><span class="legend-swatch" style="background:linear-gradient(180deg,#CA9AF4,#BA80ED);border:1px solid #9D5ED8"></span>Holiday</span>
        <span class="legend-item"><span class="legend-swatch" style="background:#D9DDE4;border:1px solid #C4CAD4"></span>Weekend</span>
        <span class="legend-item"><span class="legend-swatch" style="background:#F1F3F6;border:1px solid #D8DEE8"></span>Not Marked</span>
        <span class="legend-item"><span class="legend-swatch" style="background:#FFFFFF;border:2px solid #7C3AED;border-radius:50%"></span>Pending Leave</span>
      </div>
    `;

    const prevBtn = container.querySelector('[data-cal="prev"]');
    const nextBtn = container.querySelector('[data-cal="next"]');
    if (prevBtn && onPrev) prevBtn.addEventListener('click', onPrev);
    if (nextBtn && onNext) nextBtn.addEventListener('click', onNext);

    container.querySelectorAll('.cal-day[data-day-idx]').forEach(btn => {
      btn.addEventListener('click', () => {
        container.querySelectorAll('.cal-day.selected').forEach(el => el.classList.remove('selected'));
        btn.classList.add('selected');
        const day = data.days[Number(btn.dataset.dayIdx)];
        if (onDayClick) onDayClick(day);
        else openDayModal(day, onApplyLeave);
      });
    });
  }

  return { render, openDayModal };
})();

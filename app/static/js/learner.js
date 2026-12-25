/* Learner Portal Controller – Colourful, High-Contrast Calendar & Interactive Views */
document.addEventListener('DOMContentLoaded', () => {
  const { get, post, esc, initials, formatDate, statusBadge, toast, openModal, confirmDialog, todayIso } = window.CaliboAPI;
  const { renderBarChart, renderDonut } = window.CaliboCharts;
  const calendar = window.CaliboCalendar;
  const shell = window.CaliboShell;

  let calYear = new Date().getFullYear();
  let calMonth = new Date().getMonth() + 1;
  let prefillLeaveDate = null;

  shell.init({
    onSectionChange: (sec) => {
      if (sec === 'dashboard') loadDashboard();
      else if (sec === 'attendance') loadAttendance();
      else if (sec === 'apply-leave') loadApplyLeave();
      else if (sec === 'leaves') loadMyLeaves();
      else if (sec === 'reports') loadReports();
      else if (sec === 'profile') shell.renderProfileSection('sec-profile');
    },
  });

  function shiftMonth(delta) {
    calMonth += delta;
    if (calMonth > 12) { calMonth = 1; calYear++; }
    if (calMonth < 1) { calMonth = 12; calYear--; }
  }

  function jumpToApplyLeave(dateIso) {
    prefillLeaveDate = dateIso || null;
    shell.activateSection('apply-leave');
  }

  async function loadDashboard() {
    const el = document.getElementById('sec-dashboard');
    try {
      const [dash, cal] = await Promise.all([
        get('/api/learner/dashboard'),
        get(`/api/learner/calendar?year=${calYear}&month=${calMonth}`),
      ]);
      const sm = dash.summary;
      const ms = cal.summary;
      const lrn = dash.learner;

      el.innerHTML = `
        <div class="welcome-banner learner">
          <div class="welcome-left">
            <span class="avatar lg">${esc(initials(lrn.full_name))}</span>
            <div>
              <div class="welcome-eyebrow">Learner Dashboard</div>
              <h2 class="welcome-title">Welcome back, ${esc(lrn.full_name)}!</h2>
              <div class="welcome-meta">
                <span class="welcome-chip">${esc(lrn.learner_code)}</span>
                <span class="welcome-chip">${esc(lrn.current_batch_name || 'Unassigned')}</span>
                <span class="welcome-chip">${esc(lrn.course_name || 'Course N/A')}</span>
              </div>
            </div>
          </div>
          <div class="welcome-right">
            <div class="welcome-ring-pill">
              <div class="pct">${sm.attendance_percentage.toFixed(1)}%</div>
              <div class="lbl">Overall Attendance</div>
            </div>
            <button type="button" class="welcome-btn" id="heroApplyLeaveBtn">+ Apply for Leave</button>
          </div>
        </div>

        <div class="stats-grid">
          <div class="stat-card accent-purple clickable" data-go="attendance"><div class="stat-icon purple"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="20 6 9 17 4 12"/></svg></div><div><div class="stat-value">${sm.attendance_percentage.toFixed(1)}%</div><div class="stat-label">Overall Attendance</div><div class="stat-hint">View details &rarr;</div></div></div>
          <div class="stat-card accent-green clickable" data-go-att-filter="present"><div class="stat-icon green"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="18" rx="2"/><path d="M9 16l2 2 4-4"/></svg></div><div><div class="stat-value">${sm.present_days}</div><div class="stat-label">Present Days</div><div class="stat-hint">Filter present &rarr;</div></div></div>
          <div class="stat-card accent-orange clickable" data-go-att-filter="late"><div class="stat-icon amber"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg></div><div><div class="stat-value">${sm.late_days}</div><div class="stat-label">Late Days</div><div class="stat-hint">Filter late &rarr;</div></div></div>
          <div class="stat-card accent-red clickable" data-go-att-filter="absent"><div class="stat-icon red"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg></div><div><div class="stat-value">${sm.absent_days}</div><div class="stat-label">Absent Days</div><div class="stat-hint">Filter absent &rarr;</div></div></div>
          <div class="stat-card accent-blue clickable" data-go="leaves"><div class="stat-icon blue"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="18" rx="2"/><line x1="3" y1="10" x2="21" y2="10"/></svg></div><div><div class="stat-value">${sm.approved_leave_days}</div><div class="stat-label">Approved Leaves</div><div class="stat-hint">${dash.pending_leaves} pending &rarr;</div></div></div>
        </div>

        <div class="dash-grid-2">
          <div class="card">
            <div class="card-header">
              <div><h3 class="card-title"><span class="card-title-dot" style="background:#70d69a"></span>Attendance Calendar</h3><p class="card-subtitle">Click any date to inspect attendance details &amp; remarks</p></div>
              <button type="button" class="btn-link" onclick="window.CaliboShell.activateSection('attendance')">Expand &rarr;</button>
            </div>
            <div id="dashCalMount"></div>
          </div>

          <div class="card">
            <div class="card-header"><h3 class="card-title"><span class="card-title-dot" style="background:var(--accent)"></span>Monthly Breakdown (${esc(cal.month_name)})</h3></div>
            <div style="display:flex;align-items:center;justify-content:center;gap:22px;margin-bottom:10px">
              <div id="learnerMonthDonut"></div>
              <div style="display:flex;flex-direction:column;gap:7px;font-size:12.5px;min-width:128px">
                <div style="display:flex;justify-content:space-between;gap:12px"><span><span class="legend-swatch" style="background:#70d69a;border:1px solid #4dc07e;margin-right:6px;width:10px;height:10px"></span>Present</span><strong>${ms.present_days}</strong></div>
                <div style="display:flex;justify-content:space-between;gap:12px"><span><span class="legend-swatch" style="background:#ffc15c;border:1px solid #e5a33b;margin-right:6px;width:10px;height:10px"></span>Late</span><strong>${ms.late_days}</strong></div>
                <div style="display:flex;justify-content:space-between;gap:12px"><span><span class="legend-swatch" style="background:#ef8585;border:1px solid #df6464;margin-right:6px;width:10px;height:10px"></span>Absent</span><strong>${ms.absent_days}</strong></div>
                <div style="display:flex;justify-content:space-between;gap:12px"><span><span class="legend-swatch" style="background:#75aef5;border:1px solid #4f90e6;margin-right:6px;width:10px;height:10px"></span>Leave</span><strong>${ms.approved_leave_days}</strong></div>
              </div>
            </div>
            <div id="learnerMonthBars"></div>
            <div class="qa-stack" style="margin-top:12px">
              <button class="qa-list-btn primary" id="qaApplyLeave"><span>Apply for Leave</span><span>&rarr;</span></button>
              <button class="qa-list-btn" onclick="window.CaliboShell.activateSection('leaves')"><span>My Leave History ${dash.pending_leaves ? `(${dash.pending_leaves} pending)` : ''}</span><span>&rarr;</span></button>
              <button class="qa-list-btn" onclick="window.CaliboShell.activateSection('reports')"><span>Download Personal Report</span><span>&rarr;</span></button>
            </div>
          </div>
        </div>

        <div class="card" style="margin-top:20px">
          <div class="card-header">
            <h3 class="card-title"><span class="card-title-dot" style="background:var(--royal)"></span>Recent Attendance Records</h3>
            <button type="button" class="btn-link" onclick="window.CaliboShell.activateSection('attendance')">View All &rarr;</button>
          </div>
          <div class="table-wrap">
            <table class="data-table">
              <thead><tr><th>Date</th><th>Batch</th><th>Status</th><th>Remarks</th><th>Marked By</th></tr></thead>
              <tbody>
                ${dash.recent_attendance.slice(0, 6).map(r => `
                  <tr class="clickable" data-open-rec="${r.id}">
                    <td><strong>${esc(formatDate(r.attendance_date))}</strong></td>
                    <td>${esc(r.batch_name)}</td>
                    <td>${statusBadge(r.status)}</td>
                    <td>${esc(r.remarks || '—')}</td>
                    <td>${esc(r.marked_by_name)}</td>
                  </tr>
                `).join('') || '<tr><td colspan="5" class="empty-state">No attendance marked yet.</td></tr>'}
              </tbody>
            </table>
          </div>
        </div>
      `;

      calendar.render(document.getElementById('dashCalMount'), cal, {
        large: false,
        onPrev: () => { shiftMonth(-1); loadDashboard(); },
        onNext: () => { shiftMonth(1); loadDashboard(); },
        onApplyLeave: jumpToApplyLeave,
      });

      const pctColor = ms.attendance_percentage >= 85 ? '#70d69a' : ms.attendance_percentage >= 70 ? '#ffc15c' : '#ef8585';
      renderDonut(document.getElementById('learnerMonthDonut'), ms.attendance_percentage, { size: 112, stroke: 12, color: pctColor, caption: 'This Month' });
      renderBarChart(
        document.getElementById('learnerMonthBars'),
        [
          { label: 'Present', value: ms.present_days, color: '#70d69a', tooltip: 'Present days' },
          { label: 'Late', value: ms.late_days, color: '#ffc15c', tooltip: 'Late days' },
          { label: 'Absent', value: ms.absent_days, color: '#ef8585', tooltip: 'Absent days' },
          { label: 'Leave', value: ms.approved_leave_days, color: '#75aef5', tooltip: 'Approved leave days' },
        ],
        { height: 155, unit: '' },
      );

      el.querySelector('#heroApplyLeaveBtn').onclick = () => jumpToApplyLeave();
      el.querySelector('#qaApplyLeave').onclick = () => jumpToApplyLeave();
      el.querySelectorAll('.stat-card.clickable[data-go]').forEach(c => {
        c.onclick = () => shell.activateSection(c.dataset.go);
      });
      el.querySelectorAll('[data-go-att-filter]').forEach(c => {
        c.onclick = () => {
          sessionStorage.setItem('learner_att_filter', c.dataset.goAttFilter);
          shell.activateSection('attendance');
        };
      });
      el.querySelectorAll('[data-open-rec]').forEach(tr => {
        tr.onclick = () => {
          const rec = dash.recent_attendance.find(x => x.id === Number(tr.dataset.openRec));
          if (!rec) return;
          calendar.openDayModal({
            date: rec.attendance_date,
            status: rec.status,
            label: rec.batch_name,
            remarks: rec.remarks,
            has_pending_leave: false,
            is_today: rec.attendance_date === todayIso(),
          }, jumpToApplyLeave);
        };
      });
    } catch (err) {
      el.innerHTML = `<div class="banner danger">${esc(err.message)}</div>`;
    }
  }

  async function loadAttendance() {
    const el = document.getElementById('sec-attendance');
    const preFilter = sessionStorage.getItem('learner_att_filter') || '';
    sessionStorage.removeItem('learner_att_filter');

    const [cal, att] = await Promise.all([
      get(`/api/learner/calendar?year=${calYear}&month=${calMonth}`),
      get(`/api/learner/attendance?year=${calYear}&month=${calMonth}`),
    ]);
    const sm = att.summary;
    el.innerHTML = `
      <div class="card">
        <div class="kpi-strip">
          <div class="kpi-mini"><div class="num">${sm.total_working_days}</div><div class="lbl">Working Days</div></div>
          <div class="kpi-mini green"><div class="num" style="color:#1b7a46">${sm.present_days}</div><div class="lbl">Present</div></div>
          <div class="kpi-mini orange"><div class="num" style="color:#b56b00">${sm.late_days}</div><div class="lbl">Late</div></div>
          <div class="kpi-mini red"><div class="num" style="color:#b42b2b">${sm.absent_days}</div><div class="lbl">Absent</div></div>
          <div class="kpi-mini blue"><div class="num" style="color:#1d5bb8">${sm.approved_leave_days}</div><div class="lbl">Approved Leave</div></div>
          <div class="kpi-mini purple"><div class="num" style="color:#6d31a8">${sm.attendance_percentage}%</div><div class="lbl">Percentage</div></div>
        </div>
        <div id="fullCalMount"></div>
      </div>

      <div class="card">
        <div class="toolbar">
          <h3 class="card-title" style="margin:0">Daily Records — ${esc(cal.month_name)}</h3>
          <div class="toolbar-group">
            <select id="lrnAttStatusFilter" class="filter-input">
              <option value="" ${preFilter === '' ? 'selected' : ''}>All Statuses</option>
              <option value="present" ${preFilter === 'present' ? 'selected' : ''}>Present</option>
              <option value="late" ${preFilter === 'late' ? 'selected' : ''}>Late</option>
              <option value="absent" ${preFilter === 'absent' ? 'selected' : ''}>Absent</option>
              <option value="on_leave" ${preFilter === 'on_leave' ? 'selected' : ''}>Approved Leave</option>
            </select>
          </div>
        </div>
        <div id="lrnAttTableWrap" class="table-wrap"></div>
      </div>
    `;

    calendar.render(document.getElementById('fullCalMount'), cal, {
      large: true,
      onPrev: () => { shiftMonth(-1); loadAttendance(); },
      onNext: () => { shiftMonth(1); loadAttendance(); },
      onApplyLeave: jumpToApplyLeave,
    });

    function renderRows() {
      const st = el.querySelector('#lrnAttStatusFilter').value;
      const rows = st ? att.records.filter(r => r.status === st) : att.records;
      const wrap = el.querySelector('#lrnAttTableWrap');
      wrap.innerHTML = rows.length ? `
        <table class="data-table">
          <thead><tr><th>Date</th><th>Batch</th><th>Status</th><th>Remarks</th><th>Marked By</th></tr></thead>
          <tbody>${rows.map(r => `<tr><td><strong>${esc(formatDate(r.attendance_date))}</strong></td><td>${esc(r.batch_name)}</td><td>${statusBadge(r.status)}</td><td>${esc(r.remarks || '—')}</td><td>${esc(r.marked_by_name)}</td></tr>`).join('')}</tbody>
        </table>
      ` : '<div class="empty-state">No records match the selected filter for this month.</div>';
    }
    el.querySelector('#lrnAttStatusFilter').onchange = renderRows;
    renderRows();
  }

  async function loadApplyLeave() {
    const el = document.getElementById('sec-apply-leave');
    const pub = await get('/api/settings/public');
    const startVal = prefillLeaveDate || todayIso();
    prefillLeaveDate = null;

    el.innerHTML = `
      <div class="card" style="max-width:700px">
        <div class="card-header"><div><h3 class="card-title"><span class="card-title-dot" style="background:var(--accent)"></span>Apply for Leave</h3><p class="card-subtitle">Submitted requests stay Pending until reviewed by an authorized Trainer or Admin.</p></div></div>
        <div class="banner info">Past-date leave policy: <strong>${pub.allow_past_date_leave ? `Allowed (up to ${pub.max_past_leave_days} days back)` : 'Disabled by Admin'}</strong>.</div>
        <form id="applyLeaveForm" class="form-grid" enctype="multipart/form-data">
          <div class="form-group">
            <label>Leave Type *</label>
            <select id="lvDurType" name="duration_type" class="form-control">
              <option value="full_day">Full Day</option>
              <option value="half_day">Half Day</option>
            </select>
          </div>
          <div class="form-group" id="halfDayGroup" style="display:none">
            <label>Half-Day Session</label>
            <select name="half_day_session" class="form-control">
              <option value="morning">Morning</option>
              <option value="afternoon">Afternoon</option>
            </select>
          </div>
          <div class="form-group">
            <label>From Date *</label>
            <input id="lvFrom" type="date" name="from_date" class="form-control" value="${esc(startVal)}" required>
          </div>
          <div class="form-group">
            <label>To Date *</label>
            <input id="lvTo" type="date" name="to_date" class="form-control" value="${esc(startVal)}" required>
          </div>
          <div class="form-group full">
            <label>Reason for Leave *</label>
            <textarea name="reason" class="form-control" rows="3" minlength="5" required placeholder="Briefly explain your reason for leave..."></textarea>
          </div>
          <div class="form-group full">
            <label>Supporting Document (Optional — PDF, JPG, PNG, max 5 MB)</label>
            <input type="file" name="document" class="form-control" accept=".pdf,.jpg,.jpeg,.png">
          </div>
          <div class="form-group full" style="margin-top:6px">
            <button type="submit" class="btn btn-primary btn-block">Submit Leave Application</button>
          </div>
        </form>
      </div>
    `;
    const durSel = el.querySelector('#lvDurType');
    const hdGroup = el.querySelector('#halfDayGroup');
    const fromInp = el.querySelector('#lvFrom');
    const toInp = el.querySelector('#lvTo');

    durSel.onchange = () => {
      const isHalf = durSel.value === 'half_day';
      hdGroup.style.display = isHalf ? '' : 'none';
      if (isHalf) toInp.value = fromInp.value;
    };
    fromInp.onchange = () => {
      if (durSel.value === 'half_day' || toInp.value < fromInp.value) toInp.value = fromInp.value;
    };

    el.querySelector('#applyLeaveForm').onsubmit = async (e) => {
      e.preventDefault();
      const formData = new FormData(e.target);
      try {
        await post('/api/learner/leaves', formData);
        toast('Leave application submitted (Pending review).');
        shell.activateSection('leaves');
      } catch (err) { toast(err.message, 'error'); }
    };
  }

  async function loadMyLeaves() {
    const el = document.getElementById('sec-leaves');
    el.innerHTML = `
      <div class="card">
        <div class="toolbar">
          <div class="toolbar-group">
            <h3 class="card-title" style="margin:0;margin-right:8px">My Leave Applications</h3>
            <select id="lrnLeaveFilter" class="filter-input">
              <option value="">All Statuses</option>
              <option value="pending">Pending</option>
              <option value="approved">Approved</option>
              <option value="rejected">Rejected</option>
              <option value="cancelled">Cancelled</option>
            </select>
          </div>
          <button class="btn btn-primary btn-sm" id="lrnNewLeaveBtn">+ Apply for Leave</button>
        </div>
        <div id="lrnLeavesWrap" class="table-wrap"></div>
      </div>
    `;

    el.querySelector('#lrnNewLeaveBtn').onclick = () => jumpToApplyLeave();

    async function render() {
      const st = el.querySelector('#lrnLeaveFilter').value;
      const { leaves } = await get(`/api/learner/leaves${st ? '?status=' + encodeURIComponent(st) : ''}`);
      const wrap = el.querySelector('#lrnLeavesWrap');
      wrap.innerHTML = leaves.length ? `
        <table class="data-table">
          <thead><tr><th>Submitted</th><th>Type</th><th>Dates</th><th>Days</th><th>Reason</th><th>Status</th><th>Remarks</th><th>Actions</th></tr></thead>
          <tbody>
            ${leaves.map(lv => `
              <tr class="clickable" data-row-detail="${lv.id}">
                <td>${esc(formatDate(lv.submitted_at))}</td>
                <td>${esc(lv.duration_type.replace('_', ' '))}${lv.half_day_session ? ` (${esc(lv.half_day_session)})` : ''}</td>
                <td>${esc(formatDate(lv.from_date))}${lv.to_date !== lv.from_date ? '<br>' + esc(formatDate(lv.to_date)) : ''}</td>
                <td><strong>${lv.total_days}</strong></td>
                <td style="max-width:200px">${esc(lv.reason)}</td>
                <td>${statusBadge(lv.status)}</td>
                <td>${esc(lv.reviewer_remarks || '—')}</td>
                <td>
                  <div class="toolbar-group">
                    <button class="btn btn-secondary btn-sm" data-lv-detail="${lv.id}">Details</button>
                    ${lv.status === 'pending' ? `<button class="btn btn-danger-soft btn-sm" data-lv-cancel="${lv.id}">Cancel</button>` : ''}
                  </div>
                </td>
              </tr>
            `).join('')}
          </tbody>
        </table>
      ` : '<div class="empty-state">No leave applications match your filter.</div>';

      function showDetail(lv) {
        openModal({
          title: `Leave Application #${lv.id}`,
          bodyHtml: `
            <div class="form-grid">
              <div class="form-group"><label>Status</label><div>${statusBadge(lv.status)}</div></div>
              <div class="form-group"><label>Batch</label><div>${esc(lv.batch_name)}</div></div>
              <div class="form-group"><label>Duration</label><div>${esc(lv.duration_type.replace('_', ' '))} (${lv.total_days} day(s))</div></div>
              <div class="form-group"><label>Dates</label><div>${esc(formatDate(lv.from_date))} – ${esc(formatDate(lv.to_date))}</div></div>
              <div class="form-group full"><label>Reason</label><div>${esc(lv.reason)}</div></div>
              <div class="form-group full"><label>Supporting Document</label><div>${lv.has_document ? `<a href="${esc(lv.document_url)}" target="_blank" rel="noopener">${esc(lv.document_name)}</a>` : 'None uploaded'}</div></div>
              <div class="form-group full"><label>Reviewer &amp; Remarks</label><div>${esc(lv.reviewer_name || 'Pending')} — ${esc(lv.reviewer_remarks || 'No remarks')}</div></div>
            </div>
          `,
        });
      }

      wrap.querySelectorAll('[data-row-detail]').forEach(tr => {
        tr.onclick = (e) => {
          if (e.target.closest('button')) return;
          const lv = leaves.find(x => x.id === Number(tr.dataset.rowDetail));
          if (lv) showDetail(lv);
        };
      });
      wrap.querySelectorAll('[data-lv-detail]').forEach(btn => {
        btn.onclick = () => showDetail(leaves.find(x => x.id === Number(btn.dataset.lvDetail)));
      });
      wrap.querySelectorAll('[data-lv-cancel]').forEach(btn => {
        btn.onclick = async () => {
          if (!await confirmDialog({ title: 'Cancel Leave Request', message: 'Cancel this pending leave application?', confirmText: 'Yes, Cancel', danger: true })) return;
          try {
            await post(`/api/learner/leaves/${btn.dataset.lvCancel}/cancel`);
            toast('Leave request cancelled.');
            render();
          } catch (err) { toast(err.message, 'error'); }
        };
      });
    }

    el.querySelector('#lrnLeaveFilter').onchange = render;
    render();
  }

  async function loadReports() {
    const el = document.getElementById('sec-reports');
    el.innerHTML = `
      <div class="card">
        <div class="toolbar">
          <div class="toolbar-group">
            <input id="lrnRepMonth" type="month" class="filter-input" value="">
            <button id="lrnRepRun" class="btn btn-primary btn-sm">Load Report</button>
          </div>
          <div class="toolbar-group">
            <button id="lrnRepCsv" class="btn btn-secondary btn-sm">Export CSV</button>
            <button id="lrnRepXlsx" class="btn btn-secondary btn-sm">Export Excel</button>
          </div>
        </div>
        <div id="lrnRepOut"></div>
      </div>
    `;
    const qs = () => {
      const mv = el.querySelector('#lrnRepMonth').value;
      if (!mv) return '';
      const [y, m] = mv.split('-');
      return `year=${y}&month=${Number(m)}`;
    };
    async function run() {
      const q = qs();
      const r = await get(`/api/reports/individual${q ? '?' + q : ''}`);
      const sm = r.summary;
      el.querySelector('#lrnRepOut').innerHTML = `
        <div class="kpi-strip">
          <div class="kpi-mini"><div class="num">${sm.total_working_days}</div><div class="lbl">Working Days</div></div>
          <div class="kpi-mini green"><div class="num" style="color:#1b7a46">${sm.present_days}</div><div class="lbl">Present</div></div>
          <div class="kpi-mini orange"><div class="num" style="color:#b56b00">${sm.late_days}</div><div class="lbl">Late</div></div>
          <div class="kpi-mini red"><div class="num" style="color:#b42b2b">${sm.absent_days}</div><div class="lbl">Absent</div></div>
          <div class="kpi-mini blue"><div class="num" style="color:#1d5bb8">${sm.approved_leave_days}</div><div class="lbl">Approved Leave</div></div>
          <div class="kpi-mini purple"><div class="num" style="color:#6d31a8">${sm.attendance_percentage}%</div><div class="lbl">Attendance %</div></div>
        </div>
        <div class="table-wrap"><table class="data-table"><thead><tr><th>Date</th><th>Batch</th><th>Status</th><th>Remarks</th></tr></thead><tbody>${r.attendance_history.map(x => `<tr><td><strong>${esc(formatDate(x.attendance_date))}</strong></td><td>${esc(x.batch_name)}</td><td>${statusBadge(x.status)}</td><td>${esc(x.remarks || '—')}</td></tr>`).join('') || '<tr><td colspan="4" class="empty-state">No records.</td></tr>'}</tbody></table></div>
      `;
    }
    el.querySelector('#lrnRepRun').onclick = run;
    el.querySelector('#lrnRepCsv').onclick = () => window.location.href = `/api/reports/individual?${qs()}&export=csv`;
    el.querySelector('#lrnRepXlsx').onclick = () => window.location.href = `/api/reports/individual?${qs()}&export=xlsx`;
    run();
  }
});

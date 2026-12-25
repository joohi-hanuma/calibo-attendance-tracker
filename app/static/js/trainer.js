/* Trainer Portal Controller – Assigned Batches Only, Fully Connected */
document.addEventListener('DOMContentLoaded', () => {
  const { get, post, esc, initials, formatDate, statusBadge, toast, openModal, closeModal, todayIso } = window.CaliboAPI;
  const { renderDonut, renderBarChart } = window.CaliboCharts;
  const shell = window.CaliboShell;

  let myBatches = [];

  async function ensureBatches() {
    const res = await get('/api/trainer/batches');
    myBatches = res.batches;
  }

  shell.init({
    onSectionChange: (sec) => {
      if (sec === 'dashboard') loadDashboard();
      else if (sec === 'batches') loadBatches();
      else if (sec === 'attendance') loadAttendance();
      else if (sec === 'leaves') loadLeaves();
      else if (sec === 'reports') loadReports();
      else if (sec === 'profile') shell.renderProfileSection('sec-profile');
    },
  });

  async function openLearnerDetailsModal(learnerId) {
    try {
      const r = await get(`/api/reports/individual?learner_id=${learnerId}`);
      const lrn = r.learner;
      const sm = r.summary;
      openModal({
        title: `${lrn.full_name} (${lrn.learner_code})`,
        size: 'lg',
        bodyHtml: `
          <div class="kpi-strip">
            <div class="kpi-mini purple"><div class="num">${sm.attendance_percentage}%</div><div class="lbl">Attendance</div></div>
            <div class="kpi-mini green"><div class="num">${sm.present_days}</div><div class="lbl">Present</div></div>
            <div class="kpi-mini orange"><div class="num">${sm.late_days}</div><div class="lbl">Late</div></div>
            <div class="kpi-mini red"><div class="num">${sm.absent_days}</div><div class="lbl">Absent</div></div>
            <div class="kpi-mini blue"><div class="num">${sm.approved_leave_days}</div><div class="lbl">Leave</div></div>
          </div>
          <div class="form-grid" style="margin-bottom:14px">
            <div class="form-group"><label>Email</label><div>${esc(lrn.email)}</div></div>
            <div class="form-group"><label>Batch</label><div>${esc(lrn.current_batch_name || '—')}</div></div>
          </div>
          <h4 style="margin:0 0 8px;color:var(--navy)">Recent Attendance Records</h4>
          <div class="table-wrap"><table class="data-table"><thead><tr><th>Date</th><th>Batch</th><th>Status</th><th>Remarks</th></tr></thead><tbody>${r.attendance_history.slice(0, 10).map(x => `<tr><td>${esc(formatDate(x.attendance_date))}</td><td>${esc(x.batch_name)}</td><td>${statusBadge(x.status)}</td><td>${esc(x.remarks || '—')}</td></tr>`).join('') || '<tr><td colspan="4" class="empty-state">No records yet.</td></tr>'}</tbody></table></div>
        `,
      });
    } catch (err) { toast(err.message, 'error'); }
  }

  async function openBatchLearnersModal(batchId) {
    const { batch, learners } = await get(`/api/trainer/batches/${batchId}/learners`);
    const m = openModal({
      title: `Learners — ${batch.batch_name} (${batch.course_name})`,
      size: 'lg',
      bodyHtml: learners.length
        ? `<p class="form-hint" style="margin:0 0 10px">Click any learner name to view their attendance summary.</p><table class="data-table"><thead><tr><th>ID</th><th>Name</th><th>Email</th><th>Mobile</th><th>Status</th></tr></thead><tbody>${learners.map(l => `<tr class="clickable" data-open-lrn-id="${l.id}"><td>${esc(l.learner_code)}</td><td><strong style="color:var(--royal)">${esc(l.full_name)}</strong></td><td>${esc(l.email)}</td><td>${esc(l.phone || '—')}</td><td>${statusBadge(l.status)}</td></tr>`).join('')}</tbody></table>`
        : '<div class="empty-state">No active learners assigned yet.</div>',
    });
    m.querySelectorAll('[data-open-lrn-id]').forEach(row => {
      row.onclick = () => openLearnerDetailsModal(row.dataset.openLrnId);
    });
  }

  async function loadDashboard() {
    const el = document.getElementById('sec-dashboard');
    try {
      const [data, lvRes, histRes] = await Promise.all([
        get('/api/trainer/dashboard'),
        get('/api/trainer/leaves?status=pending'),
        get('/api/trainer/attendance/history'),
      ]);
      const s = data.stats;
      const pendingLeaves = (lvRes.leaves || []).slice(0, 5);
      const recentRecs = (histRes.records || []).slice(0, 6);
      const me = shell.getUser();
      myBatches = data.batches;

      el.innerHTML = `
        <div class="welcome-banner trainer">
          <div class="welcome-left">
            <span class="avatar lg">${esc(initials(me?.full_name || 'Trainer'))}</span>
            <div>
              <div class="welcome-eyebrow">Trainer Workspace &bull; ${esc(formatDate(data.today))}</div>
              <h2 class="welcome-title">Welcome back, ${esc(me?.full_name || 'Trainer')}</h2>
              <div class="welcome-meta">
                <span class="welcome-chip">${s.assigned_batches} Assigned Batches</span>
                <span class="welcome-chip">${s.total_learners} Learners</span>
                <span class="welcome-chip">Edit Window: ${data.correction_window_days} days</span>
              </div>
            </div>
          </div>
          <div class="welcome-right">
            <div class="welcome-ring-pill">
              <div class="pct">${s.average_attendance_percentage.toFixed(1)}%</div>
              <div class="lbl">Avg. Attendance</div>
            </div>
            <button type="button" class="welcome-btn" onclick="window.CaliboShell.activateSection('attendance')">Mark Attendance &rarr;</button>
          </div>
        </div>

        <div class="stats-grid">
          <div class="stat-card accent-teal clickable" data-go="batches"><div class="stat-icon teal"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/></svg></div><div><div class="stat-value">${s.assigned_batches}</div><div class="stat-label">Assigned Batches</div><div class="stat-hint">View batches &rarr;</div></div></div>
          <div class="stat-card accent-blue clickable" data-go="batches"><div class="stat-icon blue"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/></svg></div><div><div class="stat-value">${s.total_learners}</div><div class="stat-label">Total Learners</div><div class="stat-hint">Open rosters &rarr;</div></div></div>
          <div class="stat-card accent-green clickable" data-go="reports"><div class="stat-icon green"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="20 6 9 17 4 12"/></svg></div><div><div class="stat-value">${s.average_attendance_percentage.toFixed(1)}%</div><div class="stat-label">Avg. Attendance</div><div class="stat-hint">Batch reports &rarr;</div></div></div>
          <div class="stat-card accent-orange clickable" data-go="leaves"><div class="stat-icon amber"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg></div><div><div class="stat-value">${s.pending_leaves}</div><div class="stat-label">Pending Leaves</div><div class="stat-hint">Review requests &rarr;</div></div></div>
        </div>

        <div class="card">
          <div class="card-header">
            <div><h3 class="card-title"><span class="card-title-dot" style="background:var(--royal)"></span>My Assigned Batches</h3><p class="card-subtitle">Click a batch card to inspect learners, or jump directly to marking attendance</p></div>
            <button class="btn-link" onclick="window.CaliboShell.activateSection('batches')">All Batches &rarr;</button>
          </div>
          ${data.batches.length ? `
            <div class="batch-cards-grid">
              ${data.batches.map(b => {
                const barCol = b.attendance_percentage >= 85 ? '#70d69a' : b.attendance_percentage >= 70 ? '#ffc15c' : '#ef8585';
                return `
                  <div class="batch-card" data-card-batch="${b.id}">
                    <div class="batch-card-top">
                      <div>
                        <div class="batch-card-name">${esc(b.batch_name)}</div>
                        <div class="batch-card-course">${esc(b.course_name)} &bull; ${b.learner_count} learners</div>
                      </div>
                      <strong style="color:${barCol};font-size:15px">${b.attendance_percentage.toFixed(1)}%</strong>
                    </div>
                    <div class="progress-track"><div class="progress-fill" style="width:${Math.min(100, b.attendance_percentage)}%;background:${barCol}"></div></div>
                    <div class="toolbar-group" style="justify-content:space-between">
                      <button class="btn btn-secondary btn-sm" data-view-card-lrn="${b.id}">Learners</button>
                      <button class="btn btn-primary btn-sm" data-open-batch="${b.id}">Mark Attendance &rarr;</button>
                    </div>
                  </div>`;
              }).join('')}
            </div>` : '<div class="empty-state">No batches assigned yet. Contact Admin.</div>'}
        </div>

        <div class="dash-grid-equal">
          <div class="card">
            <div class="card-header"><h3 class="card-title"><span class="card-title-dot" style="background:#70d69a"></span>Today's Attendance</h3><span class="form-hint">${esc(formatDate(data.today))}</span></div>
            <div style="display:flex;align-items:center;gap:24px;flex-wrap:wrap;justify-content:center;padding:8px 0">
              <div id="trainerTodayDonut"></div>
              <div style="display:flex;flex-direction:column;gap:11px;min-width:165px">
                <div style="display:flex;justify-content:space-between;gap:18px;align-items:center"><span><span class="legend-swatch" style="background:#70d69a;border:1px solid #4dc07e;border-radius:4px;margin-right:7px"></span>Present / Late</span><strong>${s.present_today}</strong></div>
                <div style="display:flex;justify-content:space-between;gap:18px;align-items:center"><span><span class="legend-swatch" style="background:#ef8585;border:1px solid #df6464;border-radius:4px;margin-right:7px"></span>Absent</span><strong>${s.absent_today}</strong></div>
                <div style="display:flex;justify-content:space-between;gap:18px;align-items:center"><span><span class="legend-swatch" style="background:#75aef5;border:1px solid #4f90e6;border-radius:4px;margin-right:7px"></span>Approved Leave</span><strong>${s.on_leave_today}</strong></div>
              </div>
            </div>
            <div style="margin-top:14px">
              <button class="btn btn-primary btn-block" onclick="window.CaliboShell.activateSection('attendance')">Open Attendance Marking Sheet</button>
            </div>
          </div>

          <div class="card">
            <div class="card-header"><h3 class="card-title"><span class="card-title-dot" style="background:var(--accent)"></span>Batch Attendance Comparison</h3></div>
            <div id="trainerBatchBars"></div>
          </div>
        </div>

        <div class="dash-grid-equal" style="margin-top:20px">
          <div class="card">
            <div class="card-header">
              <h3 class="card-title"><span class="card-title-dot" style="background:#ffc15c"></span>Pending Leave Requests</h3>
              <button class="btn-link" onclick="window.CaliboShell.activateSection('leaves')">Review All &rarr;</button>
            </div>
            ${pendingLeaves.length ? pendingLeaves.map(lv => `
              <div class="leave-mini-item clickable" data-go-lv="1">
                <span class="avatar sm purple">${esc(initials(lv.learner_name))}</span>
                <div class="leave-mini-info">
                  <div class="leave-mini-name">${esc(lv.learner_name)}</div>
                  <div class="leave-mini-meta">${esc(lv.batch_name)} &bull; ${esc(formatDate(lv.from_date))}${lv.to_date !== lv.from_date ? ' – ' + esc(formatDate(lv.to_date)) : ''}</div>
                </div>
                ${statusBadge('pending')}
              </div>
            `).join('') : '<div class="empty-state">No pending leave requests in your batches.</div>'}
          </div>

          <div class="card">
            <div class="card-header">
              <h3 class="card-title"><span class="card-title-dot" style="background:var(--royal)"></span>Recent Attendance Activity</h3>
              <button class="btn-link" onclick="window.CaliboShell.activateSection('attendance')">History &rarr;</button>
            </div>
            ${recentRecs.length ? recentRecs.map(r => {
              const col = r.status === 'present' ? '#70d69a' : r.status === 'absent' ? '#ef8585' : r.status === 'late' ? '#ffc15c' : '#75aef5';
              return `
                <div class="activity-item">
                  <span class="activity-dot" style="background:${col}"></span>
                  <div class="activity-main">
                    <div class="activity-title">${esc(r.learner_name)} — ${statusBadge(r.status)}</div>
                    <div class="activity-meta">${esc(r.batch_name)} &bull; ${esc(formatDate(r.attendance_date))}</div>
                  </div>
                </div>`;
            }).join('') : '<div class="empty-state">No recent attendance records yet.</div>'}
          </div>
        </div>
      `;

      renderDonut(document.getElementById('trainerTodayDonut'), s.today_percentage, { size: 132, stroke: 15, color: '#70d69a', caption: 'Present' });
      const bCols = ['#75aef5', '#ba80ed', '#70d69a', '#ffc15c'];
      renderBarChart(
        document.getElementById('trainerBatchBars'),
        data.batches.map((b, i) => ({
          label: b.batch_name.replace(/^DIET\s+/i, ''),
          tooltip: b.batch_name,
          value: Number(b.attendance_percentage.toFixed(1)),
          color: bCols[i % bCols.length],
          batchId: b.id,
        })),
        { height: 205, unit: '%', maxVal: 100, onClick: (bar) => openBatchLearnersModal(bar.batchId) },
      );

      el.querySelectorAll('.stat-card.clickable[data-go]').forEach(c => { c.onclick = () => shell.activateSection(c.dataset.go); });
      el.querySelectorAll('[data-go-lv]').forEach(r => { r.onclick = () => shell.activateSection('leaves'); });
      el.querySelectorAll('[data-view-card-lrn]').forEach(btn => {
        btn.onclick = (e) => { e.stopPropagation(); openBatchLearnersModal(btn.dataset.viewCardLrn); };
      });
      el.querySelectorAll('[data-card-batch]').forEach(card => {
        card.onclick = (e) => { if (!e.target.closest('button')) openBatchLearnersModal(card.dataset.cardBatch); };
      });
      el.querySelectorAll('[data-open-batch]').forEach(btn => {
        btn.onclick = (e) => {
          e.stopPropagation();
          sessionStorage.setItem('trainer_selected_batch', btn.dataset.openBatch);
          shell.activateSection('attendance');
        };
      });
    } catch (err) {
      el.innerHTML = `<div class="banner danger">${esc(err.message)}</div>`;
    }
  }

  async function loadBatches() {
    await ensureBatches();
    const el = document.getElementById('sec-batches');
    el.innerHTML = `
      <div class="card">
        <div class="card-header"><h3 class="card-title">My Assigned Batches</h3></div>
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>Code</th><th>Batch Name</th><th>Course</th><th>Schedule</th><th>Learners</th><th>Status</th><th>Action</th></tr></thead>
            <tbody>
              ${myBatches.map(b => `
                <tr>
                  <td><span class="badge badge-grey">${esc(b.batch_code)}</span></td>
                  <td><strong>${esc(b.batch_name)}</strong></td>
                  <td>${esc(b.course_name)}</td>
                  <td>${esc(formatDate(b.start_date))} – ${esc(formatDate(b.end_date))}</td>
                  <td>${b.learner_count}</td>
                  <td>${statusBadge(b.status)}</td>
                  <td><button class="btn btn-secondary btn-sm" data-view-tr-lrn="${b.id}">View Learners</button></td>
                </tr>
              `).join('') || '<tr><td colspan="7" class="empty-state">No assigned batches.</td></tr>'}
            </tbody>
          </table>
        </div>
      </div>
    `;
    el.querySelectorAll('[data-view-tr-lrn]').forEach(btn => {
      btn.onclick = () => openBatchLearnersModal(btn.dataset.viewTrLrn);
    });
  }

  async function loadAttendance() {
    await ensureBatches();
    const el = document.getElementById('sec-attendance');
    if (!myBatches.length) {
      el.innerHTML = '<div class="card"><div class="empty-state">You have no assigned batches yet.</div></div>';
      return;
    }
    el.innerHTML = `
      <div class="card">
        <div class="tabs">
          <button class="tab-btn active" data-tab="mark">Mark Daily Attendance</button>
          <button class="tab-btn" data-tab="history">Attendance History</button>
        </div>
        <div id="trAttBody"></div>
      </div>
    `;
    const body = el.querySelector('#trAttBody');
    el.querySelectorAll('.tab-btn').forEach(btn => {
      btn.onclick = () => {
        el.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        if (btn.dataset.tab === 'mark') renderSheet(body);
        else renderHistory(body);
      };
    });
    renderSheet(body);
  }

  function renderSheet(container) {
    const preselected = sessionStorage.getItem('trainer_selected_batch');
    const preselectedDate = sessionStorage.getItem('trainer_selected_date');
    sessionStorage.removeItem('trainer_selected_batch');
    sessionStorage.removeItem('trainer_selected_date');
    container.innerHTML = `
      <div class="toolbar">
        <div class="toolbar-group">
          <select id="trBatchSel" class="filter-input">${myBatches.map(b => `<option value="${b.id}" ${preselected == b.id ? 'selected' : ''}>${esc(b.batch_name)}</option>`).join('')}</select>
          <input id="trDateSel" type="date" class="filter-input" value="${esc(preselectedDate || todayIso())}" max="${todayIso()}">
          <button id="trLoadBtn" class="btn btn-secondary btn-sm">Load</button>
        </div>
        <div class="toolbar-group">
          <button id="trAllPresent" class="btn btn-success-soft btn-sm">Mark All Present</button>
          <button id="trSaveBtn" class="btn btn-primary btn-sm">Submit Attendance</button>
        </div>
      </div>
      <div id="trSheetNotice"></div>
      <div id="trSheetWrap" class="table-wrap"></div>
    `;
    let rows = [];
    async function load() {
      const bid = container.querySelector('#trBatchSel').value;
      const dt = container.querySelector('#trDateSel').value;
      const sheet = await get(`/api/trainer/attendance/sheet?batch_id=${bid}&date=${dt}`);
      rows = sheet.learners.map(r => ({ ...r, status: r.status || 'present' }));
      const notice = container.querySelector('#trSheetNotice');
      let noticeHtml = `<div class="banner info">Correction window: last <strong>${sheet.correction_window_days}</strong> days. Learners with approved leave are locked as <strong>On Leave</strong>.</div>`;
      if (sheet.is_holiday) noticeHtml += `<div class="banner warning">Holiday: <strong>${esc(sheet.holiday_name)}</strong></div>`;
      notice.innerHTML = noticeHtml;

      const wrap = container.querySelector('#trSheetWrap');
      wrap.innerHTML = rows.length ? `
        <table class="data-table">
          <thead><tr><th>Learner</th><th>Attendance Status</th><th>Remarks</th><th>Flags</th></tr></thead>
          <tbody>
            ${rows.map((r, i) => `
              <tr>
                <td><strong>${esc(r.full_name)}</strong><div class="form-hint">${esc(r.learner_code)}</div></td>
                <td>
                  <div class="status-pills" data-row="${i}">
                    ${['present', 'absent', 'late'].map(st => `<button type="button" class="status-pill-btn ${st} ${r.status === st ? 'active' : ''}" data-st="${st}" ${r.locked_by_leave ? 'disabled' : ''}>${st.replace(/\b\w/g, c => c.toUpperCase())}</button>`).join('')}
                    ${r.locked_by_leave ? `<span class="badge badge-info">On Leave${r.approved_leave_duration === 'half_day' ? ' (Half Day)' : ' (Approved)'}</span>` : ''}
                    ${r.approved_leave_duration === 'half_day' ? `<select class="filter-input" style="min-width:130px" data-tr-half="${i}"><option value="present" ${(r.half_day_other_status || 'present') === 'present' ? 'selected' : ''}>Other half: Present</option><option value="absent" ${r.half_day_other_status === 'absent' ? 'selected' : ''}>Other half: Absent</option></select>` : ''}
                  </div>
                </td>
                <td><input class="form-control" style="min-width:150px;padding:6px 10px" data-rem="${i}" value="${esc(r.remarks)}" ${r.locked_by_leave && r.approved_leave_duration !== 'half_day' ? 'disabled' : ''} placeholder="Optional remark"></td>
                <td>${r.has_pending_leave ? '<span class="badge badge-warning">Pending Leave</span>' : r.is_marked ? '<span class="badge badge-grey">Saved</span>' : ''}</td>
              </tr>
            `).join('')}
          </tbody>
        </table>
      ` : '<div class="empty-state">No active learners assigned to this batch on that date.</div>';

      wrap.querySelectorAll('.status-pills').forEach(g => {
        const idx = Number(g.dataset.row);
        g.querySelectorAll('.status-pill-btn').forEach(b => {
          b.onclick = () => {
            g.querySelectorAll('.status-pill-btn').forEach(x => x.classList.remove('active'));
            b.classList.add('active');
            rows[idx].status = b.dataset.st;
          };
        });
      });
      wrap.querySelectorAll('[data-rem]').forEach(inp => {
        inp.oninput = () => { rows[Number(inp.dataset.rem)].remarks = inp.value; };
      });
      wrap.querySelectorAll('[data-tr-half]').forEach(sel => {
        sel.onchange = () => { rows[Number(sel.dataset.trHalf)].half_day_other_status = sel.value; };
      });
    }

    container.querySelector('#trLoadBtn').onclick = load;
    container.querySelector('#trBatchSel').onchange = load;
    container.querySelector('#trDateSel').onchange = load;
    container.querySelector('#trAllPresent').onclick = () => {
      rows.forEach((r, i) => {
        if (!r.locked_by_leave) {
          r.status = 'present';
          const g = container.querySelector(`.status-pills[data-row="${i}"]`);
          if (g) g.querySelectorAll('.status-pill-btn').forEach(b => b.classList.toggle('active', b.dataset.st === 'present'));
        }
      });
    };
    container.querySelector('#trSaveBtn').onclick = async () => {
      const editable = rows.filter(r => !r.locked_by_leave || r.approved_leave_duration === 'half_day');
      if (!editable.length) return;
      try {
        const res = await post('/api/trainer/attendance/mark', {
          batch_id: Number(container.querySelector('#trBatchSel').value),
          date: container.querySelector('#trDateSel').value,
          entries: editable.map(r => ({
            learner_id: r.learner_id,
            status: r.locked_by_leave ? 'on_leave' : r.status,
            remarks: r.remarks,
            half_day_other_status: r.approved_leave_duration === 'half_day' ? (r.half_day_other_status || 'present') : undefined,
          })),
        });
        const rr = res.results;
        toast(`Attendance saved: ${rr.created} created, ${rr.updated} updated, ${rr.unchanged} unchanged.`);
        if (rr.errors.length) toast(rr.errors[0].error, 'error');
        load();
      } catch (err) { toast(err.message, 'error'); }
    };
    load();
  }

  async function renderHistory(container) {
    const now = new Date();
    const ym = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
    container.innerHTML = `
      <div class="toolbar">
        <div class="toolbar-group">
          <select id="histBatch" class="filter-input"><option value="">All My Batches</option>${myBatches.map(b => `<option value="${b.id}">${esc(b.batch_name)}</option>`).join('')}</select>
          <select id="histStatus" class="filter-input"><option value="">All Status</option><option value="present">Present</option><option value="absent">Absent</option><option value="late">Late</option><option value="on_leave">Approved Leave</option></select>
          <input id="histMonth" type="month" class="filter-input" value="${ym}">
          <button id="histLoad" class="btn btn-secondary btn-sm">Apply</button>
        </div>
      </div>
      <div id="histWrap" class="table-wrap"></div>
    `;
    async function load() {
      const bid = container.querySelector('#histBatch').value;
      const stFilter = container.querySelector('#histStatus').value;
      const mv = container.querySelector('#histMonth').value;
      const p = new URLSearchParams();
      if (bid) p.set('batch_id', bid);
      if (mv) { const [y, m] = mv.split('-'); p.set('year', y); p.set('month', Number(m)); }
      const res = await get(`/api/trainer/attendance/history?${p.toString()}`);
      const records = stFilter ? res.records.filter(r => r.status === stFilter) : res.records;
      const histWrap = container.querySelector('#histWrap');
      histWrap.innerHTML = records.length ? `
        <table class="data-table">
          <thead><tr><th>Date</th><th>Batch</th><th>Learner</th><th>Status</th><th>Remarks</th><th>Action</th></tr></thead>
          <tbody>${records.map(r => `<tr><td>${esc(formatDate(r.attendance_date))}</td><td>${esc(r.batch_name)}</td><td><button type="button" class="btn-link" style="padding:0" data-tr-lrn="${r.learner_id}">${esc(r.learner_name)}</button></td><td>${statusBadge(r.status)}${r.is_half_day_leave ? `<div class="form-hint">Other half: ${esc(r.half_day_other_status || 'present')}</div>` : ''}</td><td>${esc(r.remarks || '—')}</td><td><button class="btn btn-secondary btn-sm" data-tr-edit-dt="${esc(r.attendance_date)}" data-tr-edit-bid="${r.batch_id}">Edit</button></td></tr>`).join('')}</tbody>
        </table>
      ` : '<div class="empty-state">No records found for this selection.</div>';
      histWrap.querySelectorAll('[data-tr-lrn]').forEach(btn => {
        btn.onclick = () => openLearnerDetailsModal(btn.dataset.trLrn);
      });
      histWrap.querySelectorAll('[data-tr-edit-dt]').forEach(btn => {
        btn.onclick = () => {
          sessionStorage.setItem('trainer_selected_batch', btn.dataset.trEditBid);
          sessionStorage.setItem('trainer_selected_date', btn.dataset.trEditDt);
          const markTab = document.querySelector('#sec-attendance .tab-btn[data-tab="mark"]');
          if (markTab) markTab.click();
        };
      });
    }
    container.querySelector('#histLoad').onclick = load;
    container.querySelector('#histStatus').onchange = load;
    container.querySelector('#histBatch').onchange = load;
    load();
  }

  async function loadLeaves() {
    const el = document.getElementById('sec-leaves');
    const { leaves, can_approve_leaves } = await get('/api/trainer/leaves');
    el.innerHTML = `
      <div class="card">
        <div class="card-header">
          <div><h3 class="card-title">Leave Requests (Assigned Batches)</h3><p class="card-subtitle">${can_approve_leaves ? 'You are authorized by Admin to approve or reject requests.' : 'View-only mode: Admin holds final leave approval authority.'}</p></div>
        </div>
        ${!can_approve_leaves ? '<div class="banner warning">Admin has configured leave approval authority to <strong>Admin Only</strong>. You can review requests and documents here.</div>' : ''}
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>Learner</th><th>Batch</th><th>Type</th><th>Dates</th><th>Reason</th><th>Doc</th><th>Status</th><th>Action</th></tr></thead>
            <tbody>
              ${leaves.map(lv => `
                <tr>
                  <td><strong>${esc(lv.learner_name)}</strong><div class="form-hint">${esc(lv.learner_code)}</div></td>
                  <td>${esc(lv.batch_name)}</td>
                  <td>${esc(lv.duration_type.replace('_', ' '))}</td>
                  <td>${esc(formatDate(lv.from_date))}${lv.to_date !== lv.from_date ? '<br>' + esc(formatDate(lv.to_date)) : ''}</td>
                  <td style="max-width:220px">${esc(lv.reason)}${lv.reviewer_remarks ? `<div class="form-hint"><strong>Note:</strong> ${esc(lv.reviewer_remarks)}</div>` : ''}</td>
                  <td>${lv.has_document ? `<a href="${esc(lv.document_url)}" target="_blank" rel="noopener">View</a>` : '—'}</td>
                  <td>${statusBadge(lv.status)}</td>
                  <td>${lv.status === 'pending' && can_approve_leaves ? `
                    <div class="toolbar-group">
                      <button class="btn btn-success-soft btn-sm" data-trev="${lv.id}" data-dec="approved">Approve</button>
                      <button class="btn btn-danger-soft btn-sm" data-trev="${lv.id}" data-dec="rejected">Reject</button>
                    </div>` : `<span class="form-hint">${esc(lv.reviewer_name || '—')}</span>`}
                  </td>
                </tr>
              `).join('') || '<tr><td colspan="8" class="empty-state">No leave applications found.</td></tr>'}
            </tbody>
          </table>
        </div>
      </div>
    `;
    el.querySelectorAll('[data-trev]').forEach(btn => {
      btn.onclick = () => {
        const dec = btn.dataset.dec;
        const m = openModal({
          title: dec === 'approved' ? 'Approve Leave' : 'Reject Leave',
          bodyHtml: `<div class="form-group"><label>Remarks</label><textarea id="trRevRem" class="form-control" rows="3" placeholder="Add optional remarks..."></textarea></div>`,
          footerHtml: `<button class="btn btn-secondary" id="mCancel">Cancel</button><button class="btn ${dec === 'approved' ? 'btn-primary' : 'btn-danger'}" id="mOk">Confirm</button>`,
        });
        m.querySelector('#mCancel').onclick = closeModal;
        m.querySelector('#mOk').onclick = async () => {
          try {
            await post(`/api/trainer/leaves/${btn.dataset.trev}/review`, { decision: dec, remarks: m.querySelector('#trRevRem').value.trim() });
            toast(`Leave request ${dec}.`);
            closeModal();
            loadLeaves();
            shell.loadNotifications();
          } catch (err) { toast(err.message, 'error'); }
        };
      };
    });
  }

  async function loadReports() {
    await ensureBatches();
    const el = document.getElementById('sec-reports');
    if (!myBatches.length) {
      el.innerHTML = '<div class="card"><div class="empty-state">No assigned batches available for reporting.</div></div>';
      return;
    }
    const now = new Date();
    const ym = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
    el.innerHTML = `
      <div class="card">
        <div class="toolbar">
          <div class="toolbar-group">
            <select id="trRepType" class="filter-input"><option value="daily">Daily Report</option><option value="monthly" selected>Monthly Report</option><option value="batch_wise">Batch Summary</option></select>
            <select id="trRepBatch" class="filter-input">${myBatches.map(b => `<option value="${b.id}">${esc(b.batch_name)}</option>`).join('')}</select>
            <input id="trRepDate" type="date" class="filter-input" value="${todayIso()}" style="display:none">
            <input id="trRepMonth" type="month" class="filter-input" value="${ym}">
            <button id="trRepRun" class="btn btn-primary btn-sm">Generate</button>
          </div>
          <div class="toolbar-group">
            <button id="trRepCsv" class="btn btn-secondary btn-sm">CSV</button>
            <button id="trRepXlsx" class="btn btn-secondary btn-sm">Excel</button>
          </div>
        </div>
        <div id="trRepOut" class="table-wrap"></div>
      </div>
    `;
    const typeEl = el.querySelector('#trRepType');
    function syncCtrls() {
      const t = typeEl.value;
      el.querySelector('#trRepBatch').style.display = t === 'batch_wise' ? 'none' : '';
      el.querySelector('#trRepDate').style.display = t === 'daily' ? '' : 'none';
      el.querySelector('#trRepMonth').style.display = t === 'daily' ? 'none' : '';
    }
    function buildUrl(fmt = '') {
      const t = typeEl.value;
      const bid = el.querySelector('#trRepBatch').value;
      const dt = el.querySelector('#trRepDate').value;
      const [y, m] = el.querySelector('#trRepMonth').value.split('-');
      const exp = fmt ? `&export=${fmt}` : '';
      if (t === 'daily') return `/api/reports/daily?batch_id=${bid}&date=${dt}${exp}`;
      if (t === 'monthly') return `/api/reports/monthly?batch_id=${bid}&year=${y}&month=${Number(m)}${exp}`;
      return `/api/reports/batch-wise?year=${y}&month=${Number(m)}${exp}`;
    }
    async function run() {
      const t = typeEl.value;
      const r = await get(buildUrl());
      const out = el.querySelector('#trRepOut');
      if (t === 'daily') {
        out.innerHTML = `<table class="data-table"><thead><tr><th>ID</th><th>Learner</th><th>Status</th><th>Remarks</th></tr></thead><tbody>${r.rows.map(x => `<tr><td>${esc(x.learner_code)}</td><td><strong>${esc(x.learner_name)}</strong></td><td>${statusBadge(x.status)}</td><td>${esc(x.remarks || '—')}</td></tr>`).join('')}</tbody></table>`;
      } else if (t === 'monthly') {
        out.innerHTML = `<table class="data-table"><thead><tr><th>ID</th><th>Learner</th><th>Working</th><th>Present</th><th>Late</th><th>Absent</th><th>Leave</th><th>Countable</th><th>%</th></tr></thead><tbody>${r.rows.map(x => `<tr><td>${esc(x.learner_code)}</td><td><strong>${esc(x.learner_name)}</strong></td><td>${x.total_working_days}</td><td>${x.present_days}</td><td>${x.late_days}</td><td>${x.absent_days}</td><td>${x.approved_leave_days}</td><td>${x.countable_working_days}</td><td><strong>${x.attendance_percentage}%</strong></td></tr>`).join('')}</tbody></table>`;
      } else {
        out.innerHTML = `<table class="data-table"><thead><tr><th>Batch</th><th>Course</th><th>Learners</th><th>Present</th><th>Late</th><th>Absent</th><th>Leave</th><th>Avg %</th></tr></thead><tbody>${r.rows.map(x => `<tr><td><strong>${esc(x.batch_name)}</strong></td><td>${esc(x.course_name)}</td><td>${x.total_learners}</td><td>${x.total_present}</td><td>${x.total_late}</td><td>${x.total_absent}</td><td>${x.total_approved_leave}</td><td><strong>${x.average_attendance_percentage}%</strong></td></tr>`).join('')}</tbody></table>`;
      }
    }
    typeEl.onchange = () => { syncCtrls(); run(); };
    el.querySelector('#trRepRun').onclick = run;
    el.querySelector('#trRepCsv').onclick = () => window.location.href = buildUrl('csv');
    el.querySelector('#trRepXlsx').onclick = () => window.location.href = buildUrl('xlsx');
    syncCtrls();
    run();
  }
});

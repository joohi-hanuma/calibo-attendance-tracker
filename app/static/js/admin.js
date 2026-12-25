/* Admin Portal Controller – Every Button & Screen Fully Connected to Flask/MySQL APIs */
document.addEventListener('DOMContentLoaded', () => {
  const {
    get, post, put, patch, del, esc, initials, formatDate, formatDateTime,
    statusBadge, toast, openModal, closeModal, confirmDialog, todayIso,
  } = window.CaliboAPI;
  const { renderTrendChart, renderDonut } = window.CaliboCharts;
  const shell = window.CaliboShell;

  let cachedBatches = [];
  let cachedTrainers = [];
  let cachedLearners = [];

  async function ensureLookups() {
    const [bRes, tRes, lRes] = await Promise.all([
      get('/api/admin/batches'),
      get('/api/admin/trainers'),
      get('/api/admin/learners/options'),
    ]);
    cachedBatches = bRes.batches;
    cachedTrainers = tRes.trainers;
    cachedLearners = lRes.learners;
  }

  shell.init({
    onSectionChange: (sec) => {
      if (sec === 'dashboard') loadDashboard();
      else if (sec === 'batches') loadBatches();
      else if (sec === 'trainers') loadTrainers();
      else if (sec === 'learners') loadLearners();
      else if (sec === 'assignments') loadAssignments();
      else if (sec === 'attendance') loadAttendance();
      else if (sec === 'leaves') loadLeaves();
      else if (sec === 'reports') loadReports();
      else if (sec === 'holidays') loadHolidays();
      else if (sec === 'settings') loadSettings();
      else if (sec === 'profile') shell.renderProfileSection('sec-profile');
    },
  });

  // ==================== DASHBOARD ====================
  async function loadDashboard(months = 6) {
    const el = document.getElementById('sec-dashboard');
    try {
      const [data, auditRes] = await Promise.all([
        get(`/api/admin/dashboard?months=${months}`),
        get('/api/admin/attendance/audit-logs?limit=10'),
      ]);
      const s = data.stats;
      const logs = (auditRes.logs || []).slice(0, 6);
      const me = shell.getUser();
      const pendingHtml = data.pending_leaves.length
        ? data.pending_leaves.map(lv => `
          <div class="leave-mini-item clickable" data-open-lv="${lv.id}">
            <span class="avatar sm purple">${esc(initials(lv.learner_name))}</span>
            <div class="leave-mini-info">
              <div class="leave-mini-name">${esc(lv.learner_name)}</div>
              <div class="leave-mini-meta">${esc(lv.batch_name)} &bull; ${esc(formatDate(lv.from_date))}${lv.to_date !== lv.from_date ? ' – ' + esc(formatDate(lv.to_date)) : ''}</div>
              <div class="leave-mini-meta">${esc(lv.reason)}</div>
            </div>
            <div class="leave-mini-actions">
              <button class="btn btn-success-soft btn-sm" data-quick-review="${lv.id}" data-decision="approved">&#10003; Approve</button>
              <button class="btn btn-danger-soft btn-sm" data-quick-review="${lv.id}" data-decision="rejected">&times; Reject</button>
            </div>
          </div>
        `).join('')
        : '<div class="empty-state">All caught up! No pending leave requests right now.</div>';

      const batchesRows = data.batches_overview.length
        ? data.batches_overview.map(b => `
          <tr class="clickable" data-open-batch-id="${b.id}" title="Click to view batch learners">
            <td><strong>${esc(b.batch_name)}</strong></td>
            <td>${esc(b.course_name)}</td>
            <td>${b.learner_count}</td>
            <td>${b.trainers.length ? esc(b.trainers.map(t => t.full_name).join(', ')) : '<span class="form-hint">Unassigned</span>'}</td>
            <td><strong>${b.attendance_percentage.toFixed(1)}%</strong></td>
            <td>${statusBadge(b.status)}</td>
          </tr>
        `).join('')
        : '<tr><td colspan="6" class="empty-state">No batches found.</td></tr>';

      const activityHtml = logs.length
        ? logs.map(l => {
          const dotColor = l.new_status === 'present' ? '#70d69a' : l.new_status === 'absent' ? '#ef8585' : l.new_status === 'late' ? '#ffc15c' : '#75aef5';
          return `
            <div class="activity-item">
              <span class="activity-dot" style="background:${dotColor}"></span>
              <div class="activity-main">
                <div class="activity-title">${esc(l.learner_name)} — ${esc((l.previous_status || 'none').replace('_', ' '))} &rarr; ${esc(l.new_status.replace('_', ' '))}</div>
                <div class="activity-meta">${esc(l.batch_name)} &bull; By ${esc(l.changed_by_name)} &bull; ${esc(formatDateTime(l.changed_at))}</div>
              </div>
            </div>`;
        }).join('')
        : '<div class="empty-state">No recent attendance adjustments logged.</div>';

      el.innerHTML = `
        <div class="welcome-banner">
          <div class="welcome-left">
            <span class="avatar lg">${esc(initials(me?.full_name || 'Admin'))}</span>
            <div>
              <div class="welcome-eyebrow">Admin Control Center &bull; ${esc(formatDate(data.today))}</div>
              <h2 class="welcome-title">Welcome back, ${esc(me?.full_name || 'Admin')}</h2>
              <div class="welcome-meta">
                <span class="welcome-chip">${s.active_batches} Active Batches</span>
                <span class="welcome-chip">${s.total_learners} Active Learners</span>
                <span class="welcome-chip">${s.pending_leaves} Pending Leaves</span>
              </div>
            </div>
          </div>
          <div class="welcome-right">
            <div class="welcome-ring-pill">
              <div class="pct">${s.overall_attendance_percentage.toFixed(1)}%</div>
              <div class="lbl">Overall Attendance</div>
            </div>
            <button type="button" class="welcome-btn" id="heroMarkAttBtn">Mark Attendance &rarr;</button>
          </div>
        </div>

        <div class="stats-grid seven">
          <div class="stat-card accent-blue clickable" data-go="learners"><div class="stat-icon blue"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/></svg></div><div><div class="stat-value">${s.total_learners}</div><div class="stat-label">Total Learners</div><div class="stat-hint">Manage learners &rarr;</div></div></div>
          <div class="stat-card accent-purple clickable" data-go="trainers"><div class="stat-icon purple"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 10v6M2 10l10-5 10 5-10 5z"/><path d="M6 12v5c3 3 9 3 12 0v-5"/></svg></div><div><div class="stat-value">${s.total_trainers}</div><div class="stat-label">Trainers</div><div class="stat-hint">Manage trainers &rarr;</div></div></div>
          <div class="stat-card accent-teal clickable" data-go="batches"><div class="stat-icon teal"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/></svg></div><div><div class="stat-value">${s.active_batches}</div><div class="stat-label">Active Batches</div><div class="stat-hint">View batches &rarr;</div></div></div>
          <div class="stat-card accent-green clickable" data-go="attendance"><div class="stat-icon green"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="20 6 9 17 4 12"/></svg></div><div><div class="stat-value">${s.present_today}</div><div class="stat-label">Present Today</div><div class="stat-hint">Open attendance &rarr;</div></div></div>
          <div class="stat-card accent-red clickable" data-go="attendance"><div class="stat-icon red"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg></div><div><div class="stat-value">${s.absent_today}</div><div class="stat-label">Absent Today</div><div class="stat-hint">Inspect marks &rarr;</div></div></div>
          <div class="stat-card accent-blue clickable" data-go="leaves"><div class="stat-icon blue"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="18" rx="2"/><line x1="3" y1="10" x2="21" y2="10"/></svg></div><div><div class="stat-value">${s.on_leave_today}</div><div class="stat-label">On Leave Today</div><div class="stat-hint">Approved leave &rarr;</div></div></div>
          <div class="stat-card accent-orange clickable" data-go="leaves"><div class="stat-icon amber"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg></div><div><div class="stat-value">${s.pending_leaves}</div><div class="stat-label">Pending Leaves</div><div class="stat-hint">Review queue &rarr;</div></div></div>
        </div>

        <div class="dash-grid-2">
          <div class="card">
            <div class="card-header">
              <div><h3 class="card-title"><span class="card-title-dot" style="background:var(--royal)"></span>Academy Attendance Trend</h3><p class="card-subtitle">Hover points to inspect monthly record counts</p></div>
              <select id="trendRangeSel" class="filter-input">
                <option value="6" ${months === 6 ? 'selected' : ''}>Last 6 Months</option>
                <option value="12" ${months === 12 ? 'selected' : ''}>Last 12 Months</option>
              </select>
            </div>
            <div class="trend-split">
              <div id="adminTrendChart"></div>
              <div class="donut-box">
                <div class="donut-label">Overall Attendance</div>
                <div id="adminOverallDonut"></div>
              </div>
            </div>
          </div>

          <div class="card">
            <div class="card-header">
              <h3 class="card-title"><span class="card-title-dot" style="background:#ffc15c"></span>Pending Leave Requests</h3>
              <button type="button" class="btn-link" onclick="window.CaliboShell.activateSection('leaves')">View All &rarr;</button>
            </div>
            ${pendingHtml}
          </div>
        </div>

        <div class="dash-grid-2">
          <div class="card">
            <div class="card-header">
              <div><h3 class="card-title"><span class="card-title-dot" style="background:var(--accent)"></span>Batch Performance Chart</h3><p class="card-subtitle">Click a bar to open batch learner details</p></div>
              <button type="button" class="btn-link" onclick="window.CaliboShell.activateSection('reports')">Reports &rarr;</button>
            </div>
            <div id="adminBatchBarChart"></div>
          </div>

          <div class="card">
            <div class="card-header">
              <h3 class="card-title"><span class="card-title-dot" style="background:#70d69a"></span>Recent Activity</h3>
              <button type="button" class="btn-link" onclick="window.CaliboShell.activateSection('attendance')">Audit Logs &rarr;</button>
            </div>
            ${activityHtml}
          </div>
        </div>

        <div class="dash-grid-2" style="margin-top:20px">
          <div class="card">
            <div class="card-header">
              <div><h3 class="card-title">Batches Overview</h3>${s.total_batches > data.batches_overview.length ? `<p class="card-subtitle">Showing ${data.batches_overview.length} of ${s.total_batches} batches — click any row for details</p>` : '<p class="card-subtitle">Click any batch row to inspect assigned learners</p>'}</div>
              <button type="button" class="btn-link" onclick="window.CaliboShell.activateSection('batches')">View All &rarr;</button>
            </div>
            <div class="table-wrap">
              <table class="data-table">
                <thead><tr><th>Batch Name</th><th>Course</th><th>Learners</th><th>Trainer</th><th>Attendance</th><th>Status</th></tr></thead>
                <tbody>${batchesRows}</tbody>
              </table>
            </div>
          </div>

          <div class="card">
            <div class="card-header"><h3 class="card-title">Quick Actions</h3></div>
            <div class="quick-actions-grid">
              <button type="button" class="qa-tile blue" id="qaCreateBatch">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/></svg>
                <span>Create Batch</span>
              </button>
              <button type="button" class="qa-tile purple" id="qaAddTrainer">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="8.5" cy="7" r="4"/><line x1="20" y1="8" x2="20" y2="14"/><line x1="23" y1="11" x2="17" y2="11"/></svg>
                <span>Add Trainer</span>
              </button>
              <button type="button" class="qa-tile indigo" id="qaAddLearner">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><line x1="19" y1="8" x2="19" y2="14"/><line x1="22" y1="11" x2="16" y2="11"/></svg>
                <span>Add Learner</span>
              </button>
              <button type="button" class="qa-tile green" onclick="window.CaliboShell.activateSection('attendance')">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="18" rx="2"/><path d="M9 16l2 2 4-4"/></svg>
                <span>Mark Attendance</span>
              </button>
              <button type="button" class="qa-tile teal" onclick="window.CaliboShell.activateSection('reports')">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/></svg>
                <span>View Reports</span>
              </button>
            </div>
          </div>
        </div>
      `;

      renderTrendChart(document.getElementById('adminTrendChart'), data.trend);
      renderDonut(document.getElementById('adminOverallDonut'), s.overall_attendance_percentage, { size: 132, stroke: 15, color: '#70d69a', caption: 'Overall' });

      const barColors = ['#75aef5', '#ba80ed', '#70d69a', '#ffc15c', '#ef8585', '#95b8f6'];
      window.CaliboCharts.renderBarChart(
        document.getElementById('adminBatchBarChart'),
        data.batches_overview.map((b, i) => ({
          label: b.batch_name.replace(/^DIET\s+/i, ''),
          tooltip: `${b.batch_name} (${b.course_name})`,
          value: Number(b.attendance_percentage.toFixed(1)),
          color: barColors[i % barColors.length],
          batchId: b.id,
        })),
        { height: 210, unit: '%', maxVal: 100, onClick: (bar) => viewBatchLearners(bar.batchId) },
      );

      el.querySelector('#heroMarkAttBtn').onclick = () => shell.activateSection('attendance');
      el.querySelectorAll('.stat-card.clickable[data-go]').forEach(card => {
        card.onclick = () => shell.activateSection(card.dataset.go);
      });
      el.querySelectorAll('[data-open-batch-id]').forEach(tr => {
        tr.onclick = () => viewBatchLearners(tr.dataset.openBatchId);
      });
      el.querySelectorAll('[data-open-lv]').forEach(row => {
        row.onclick = (e) => {
          if (e.target.closest('button')) return;
          const lv = data.pending_leaves.find(x => x.id === Number(row.dataset.openLv));
          if (!lv) return;
          const m = openModal({
            title: `Leave Request #${lv.id} — ${lv.learner_name}`,
            bodyHtml: `
              <div class="form-grid">
                <div class="form-group"><label>Batch</label><div>${esc(lv.batch_name)}</div></div>
                <div class="form-group"><label>Status</label><div>${statusBadge(lv.status)}</div></div>
                <div class="form-group"><label>Dates</label><div>${esc(formatDate(lv.from_date))} – ${esc(formatDate(lv.to_date))} (${lv.total_days} day)</div></div>
                <div class="form-group"><label>Duration</label><div>${esc(lv.duration_type.replace('_', ' '))}${lv.half_day_session ? ` (${esc(lv.half_day_session)})` : ''}</div></div>
                <div class="form-group full"><label>Reason</label><div>${esc(lv.reason)}</div></div>
                <div class="form-group full"><label>Supporting Document</label><div>${lv.has_document ? `<a href="${esc(lv.document_url)}" target="_blank" rel="noopener">${esc(lv.document_name)}</a>` : 'None uploaded'}</div></div>
              </div>`,
            footerHtml: `
              <button class="btn btn-secondary btn-sm" id="lvModalClose">Close</button>
              <button class="btn btn-danger-soft btn-sm" id="lvModalReject">Reject</button>
              <button class="btn btn-primary btn-sm" id="lvModalApprove">Approve</button>`,
          });
          m.querySelector('#lvModalClose').onclick = closeModal;
          m.querySelector('#lvModalApprove').onclick = () => openLeaveReviewModal(lv.id, 'approved', () => { loadDashboard(months); shell.loadNotifications(); });
          m.querySelector('#lvModalReject').onclick = () => openLeaveReviewModal(lv.id, 'rejected', () => { loadDashboard(months); shell.loadNotifications(); });
        };
      });

      el.querySelector('#trendRangeSel').addEventListener('change', (e) => loadDashboard(Number(e.target.value)));
      el.querySelector('#qaCreateBatch').addEventListener('click', () => openBatchModal(null, () => loadDashboard(months)));
      el.querySelector('#qaAddTrainer').addEventListener('click', () => openTrainerModal(null, () => loadDashboard(months)));
      el.querySelector('#qaAddLearner').addEventListener('click', async () => { await ensureLookups(); openLearnerModal(null, () => loadDashboard(months)); });

      el.querySelectorAll('[data-quick-review]').forEach(btn => {
        btn.addEventListener('click', (e) => {
          e.stopPropagation();
          openLeaveReviewModal(btn.dataset.quickReview, btn.dataset.decision, () => { loadDashboard(months); shell.loadNotifications(); });
        });
      });
    } catch (err) {
      el.innerHTML = `<div class="banner danger">${esc(err.message)}</div>`;
    }
  }

  // ==================== BATCHES ====================
  async function loadBatches() {
    const el = document.getElementById('sec-batches');
    el.innerHTML = `
      <div class="card">
        <div class="toolbar">
          <div class="toolbar-group">
            <input id="batchSearch" class="filter-input" placeholder="Search batches...">
            <select id="batchStatusFilter" class="filter-input">
              <option value="">All Statuses</option>
              <option value="active">Active</option>
              <option value="completed">Completed</option>
              <option value="inactive">Inactive</option>
            </select>
          </div>
          <button id="newBatchBtn" class="btn btn-primary">+ Create Batch</button>
        </div>
        <div id="batchesTableWrap" class="table-wrap"></div>
      </div>
    `;

    async function render() {
      const q = encodeURIComponent(el.querySelector('#batchSearch').value.trim());
      const st = encodeURIComponent(el.querySelector('#batchStatusFilter').value);
      const { batches } = await get(`/api/admin/batches?search=${q}&status=${st}`);
      cachedBatches = batches;
      const wrap = el.querySelector('#batchesTableWrap');
      if (!batches.length) {
        wrap.innerHTML = '<div class="empty-state">No batches matched your filters.</div>';
        return;
      }
      wrap.innerHTML = `
        <table class="data-table">
          <thead><tr><th>Code</th><th>Batch Name</th><th>Course</th><th>Schedule</th><th>Trainers</th><th>Learners</th><th>Status</th><th>Actions</th></tr></thead>
          <tbody>
            ${batches.map(b => `
              <tr>
                <td><span class="badge badge-grey">${esc(b.batch_code)}</span></td>
                <td><strong>${esc(b.batch_name)}</strong></td>
                <td>${esc(b.course_name)}</td>
                <td>${esc(formatDate(b.start_date))} – ${esc(formatDate(b.end_date))}</td>
                <td>${b.trainers.length ? esc(b.trainers.map(t => t.full_name).join(', ')) : '<span class="form-hint">None</span>'}</td>
                <td><button class="btn-link" data-view-learners="${b.id}">${b.learner_count} learners</button></td>
                <td>${statusBadge(b.status)}</td>
                <td>
                  <div class="toolbar-group">
                    <button class="btn btn-secondary btn-sm" data-edit-batch="${b.id}">Edit</button>
                    <button class="btn ${b.status === 'active' ? 'btn-danger-soft' : 'btn-success-soft'} btn-sm" data-toggle-batch="${b.id}" data-next="${b.status === 'active' ? 'inactive' : 'active'}">${b.status === 'active' ? 'Deactivate' : 'Activate'}</button>
                  </div>
                </td>
              </tr>
            `).join('')}
          </tbody>
        </table>
      `;
      wrap.querySelectorAll('[data-edit-batch]').forEach(btn => {
        btn.onclick = () => openBatchModal(batches.find(x => x.id === Number(btn.dataset.editBatch)), render);
      });
      wrap.querySelectorAll('[data-toggle-batch]').forEach(btn => {
        btn.onclick = async () => {
          const next = btn.dataset.next;
          const ok = await confirmDialog({ title: `${next === 'active' ? 'Activate' : 'Deactivate'} Batch`, message: `Are you sure you want to mark this batch as ${next}?`, danger: next === 'inactive' });
          if (!ok) return;
          try {
            await patch(`/api/admin/batches/${btn.dataset.toggleBatch}/status`, { status: next });
            toast(`Batch marked as ${next}.`);
            render();
          } catch (err) { toast(err.message, 'error'); }
        };
      });
      wrap.querySelectorAll('[data-view-learners]').forEach(btn => {
        btn.onclick = () => viewBatchLearners(btn.dataset.viewLearners);
      });
    }

    el.querySelector('#newBatchBtn').onclick = () => openBatchModal(null, render);
    el.querySelector('#batchSearch').oninput = render;
    el.querySelector('#batchStatusFilter').onchange = render;
    render();
  }

  function openBatchModal(batch, onDone) {
    const isEdit = Boolean(batch);
    const m = openModal({
      title: isEdit ? 'Edit Batch' : 'Create New Batch',
      bodyHtml: `
        <form id="batchForm" class="form-grid">
          <div class="form-group"><label>Batch Name *</label><input name="batch_name" class="form-control" value="${esc(batch?.batch_name)}" placeholder="e.g. DIET Path-1 Batch-1" required></div>
          <div class="form-group"><label>Course Name *</label><input name="course_name" class="form-control" value="${esc(batch?.course_name)}" placeholder="e.g. Generative AI" required></div>
          <div class="form-group"><label>Start Date *</label><input type="date" name="start_date" class="form-control" value="${esc(batch?.start_date || todayIso())}" required></div>
          <div class="form-group"><label>End Date</label><input type="date" name="end_date" class="form-control" value="${esc(batch?.end_date)}"></div>
          <div class="form-group"><label>Status</label>
            <select name="status" class="form-control">
              <option value="active" ${(!batch || batch.status === 'active') ? 'selected' : ''}>Active</option>
              <option value="completed" ${batch?.status === 'completed' ? 'selected' : ''}>Completed</option>
              <option value="inactive" ${batch?.status === 'inactive' ? 'selected' : ''}>Inactive</option>
            </select>
          </div>
          <div class="form-group full"><label>Description</label><textarea name="description" class="form-control" rows="2">${esc(batch?.description)}</textarea></div>
        </form>
      `,
      footerHtml: `<button class="btn btn-secondary" id="mCancel">Cancel</button><button class="btn btn-primary" id="mSave">${isEdit ? 'Save Changes' : 'Create Batch'}</button>`,
    });
    m.querySelector('#mCancel').onclick = closeModal;
    m.querySelector('#mSave').onclick = async () => {
      const form = m.querySelector('#batchForm');
      if (!form.reportValidity()) return;
      const fd = Object.fromEntries(new FormData(form).entries());
      try {
        if (isEdit) await put(`/api/admin/batches/${batch.id}`, fd);
        else await post('/api/admin/batches', fd);
        toast(isEdit ? 'Batch updated.' : 'Batch created.');
        closeModal();
        if (onDone) onDone();
      } catch (err) { toast(err.message, 'error'); }
    };
  }

  async function viewBatchLearners(batchId) {
    const { batch, learners } = await get(`/api/admin/batches/${batchId}/learners`);
    openModal({
      title: `Learners in ${batch.batch_name}`,
      size: 'lg',
      bodyHtml: learners.length
        ? `<table class="data-table"><thead><tr><th>ID</th><th>Name</th><th>Email</th><th>Mobile</th><th>Status</th></tr></thead><tbody>${learners.map(l => `<tr><td>${esc(l.learner_code)}</td><td><strong>${esc(l.full_name)}</strong></td><td>${esc(l.email)}</td><td>${esc(l.phone || '—')}</td><td>${statusBadge(l.status)}</td></tr>`).join('')}</tbody></table>`
        : '<div class="empty-state">No active learners assigned to this batch yet.</div>',
    });
  }

  // ==================== TRAINERS ====================
  async function loadTrainers() {
    const el = document.getElementById('sec-trainers');
    el.innerHTML = `
      <div class="card">
        <div class="toolbar">
          <input id="trainerSearch" class="filter-input" placeholder="Search trainers...">
          <button id="newTrainerBtn" class="btn btn-primary">+ Add Trainer</button>
        </div>
        <div id="trainersTableWrap" class="table-wrap"></div>
      </div>
    `;
    async function render() {
      const q = encodeURIComponent(el.querySelector('#trainerSearch').value.trim());
      const { trainers } = await get(`/api/admin/trainers?search=${q}`);
      cachedTrainers = trainers;
      const wrap = el.querySelector('#trainersTableWrap');
      wrap.innerHTML = trainers.length ? `
        <table class="data-table">
          <thead><tr><th>ID</th><th>Name</th><th>Email</th><th>Mobile</th><th>Specialization</th><th>Assigned Batches</th><th>Status</th><th>Actions</th></tr></thead>
          <tbody>
            ${trainers.map(t => `
              <tr>
                <td><span class="badge badge-grey">${esc(t.trainer_code)}</span></td>
                <td><strong>${esc(t.full_name)}</strong></td>
                <td>${esc(t.email)}</td>
                <td>${esc(t.phone || '—')}</td>
                <td>${esc(t.specialization || '—')}</td>
                <td>${(t.assigned_batches || []).map(b => `<span class="badge badge-purple">${esc(b.batch_name)}</span>`).join(' ') || '<span class="form-hint">None</span>'}</td>
                <td>${statusBadge(t.status)}</td>
                <td>
                  <div class="toolbar-group">
                    <button class="btn btn-secondary btn-sm" data-edit-tr="${t.id}">Edit</button>
                    <button class="btn ${t.status === 'active' ? 'btn-danger-soft' : 'btn-success-soft'} btn-sm" data-toggle-tr="${t.id}" data-next="${t.status === 'active' ? 'inactive' : 'active'}">${t.status === 'active' ? 'Deactivate' : 'Activate'}</button>
                  </div>
                </td>
              </tr>
            `).join('')}
          </tbody>
        </table>
      ` : '<div class="empty-state">No trainers found.</div>';

      wrap.querySelectorAll('[data-edit-tr]').forEach(btn => {
        btn.onclick = () => openTrainerModal(trainers.find(x => x.id === Number(btn.dataset.editTr)), render);
      });
      wrap.querySelectorAll('[data-toggle-tr]').forEach(btn => {
        btn.onclick = async () => {
          const next = btn.dataset.next;
          try {
            await put(`/api/admin/trainers/${btn.dataset.toggleTr}`, { status: next });
            toast(`Trainer marked as ${next}.`);
            render();
          } catch (err) { toast(err.message, 'error'); }
        };
      });
    }
    el.querySelector('#newTrainerBtn').onclick = () => openTrainerModal(null, render);
    el.querySelector('#trainerSearch').oninput = render;
    render();
  }

  function openTrainerModal(trainer, onDone) {
    const isEdit = Boolean(trainer);
    const m = openModal({
      title: isEdit ? 'Edit Trainer' : 'Add New Trainer',
      bodyHtml: `
        <form id="trainerForm" class="form-grid">
          <div class="form-group"><label>Full Name *</label><input name="full_name" class="form-control" value="${esc(trainer?.full_name)}" required></div>
          <div class="form-group"><label>Email *</label><input type="email" name="email" class="form-control" value="${esc(trainer?.email)}" required></div>
          <div class="form-group"><label>Mobile Number</label><input name="phone" class="form-control" value="${esc(trainer?.phone)}"></div>
          <div class="form-group"><label>Specialization</label><input name="specialization" class="form-control" value="${esc(trainer?.specialization)}" placeholder="e.g. GenAI & LLMs"></div>
          <div class="form-group"><label>Joining Date</label><input type="date" name="joining_date" class="form-control" value="${esc(trainer?.joining_date || todayIso())}"></div>
          <div class="form-group"><label>${isEdit ? 'Reset Password (optional)' : 'Password * (min 8 chars)'}</label><input type="password" name="password" class="form-control" ${isEdit ? '' : 'minlength="8" required'}></div>
        </form>
      `,
      footerHtml: `<button class="btn btn-secondary" id="mCancel">Cancel</button><button class="btn btn-primary" id="mSave">${isEdit ? 'Save Changes' : 'Add Trainer'}</button>`,
    });
    m.querySelector('#mCancel').onclick = closeModal;
    m.querySelector('#mSave').onclick = async () => {
      const form = m.querySelector('#trainerForm');
      if (!form.reportValidity()) return;
      const fd = Object.fromEntries(new FormData(form).entries());
      if (isEdit && !fd.password) delete fd.password;
      try {
        if (isEdit) await put(`/api/admin/trainers/${trainer.id}`, fd);
        else await post('/api/admin/trainers', fd);
        toast(isEdit ? 'Trainer updated.' : 'Trainer added.');
        closeModal();
        if (onDone) onDone();
      } catch (err) { toast(err.message, 'error'); }
    };
  }

  // ==================== LEARNERS ====================
  async function loadLearners() {
    await ensureLookups();
    const el = document.getElementById('sec-learners');
    let page = 1;
    el.innerHTML = `
      <div class="card">
        <div class="toolbar">
          <div class="toolbar-group">
            <input id="learnerSearch" class="filter-input" placeholder="Search name, email or ID...">
            <select id="learnerBatchFilter" class="filter-input">
              <option value="">All Batches</option>
              ${cachedBatches.map(b => `<option value="${b.id}">${esc(b.batch_name)}</option>`).join('')}
            </select>
            <select id="learnerStatusFilter" class="filter-input">
              <option value="">All Status</option>
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
            </select>
          </div>
          <button id="newLearnerBtn" class="btn btn-primary">+ Register Learner</button>
        </div>
        <div id="learnersTableWrap" class="table-wrap"></div>
        <div id="learnersPager" class="pagination"></div>
      </div>
    `;

    async function render() {
      const q = encodeURIComponent(el.querySelector('#learnerSearch').value.trim());
      const bid = encodeURIComponent(el.querySelector('#learnerBatchFilter').value);
      const st = encodeURIComponent(el.querySelector('#learnerStatusFilter').value);
      const data = await get(`/api/admin/learners?search=${q}&batch_id=${bid}&status=${st}&page=${page}&per_page=15`);
      const wrap = el.querySelector('#learnersTableWrap');
      wrap.innerHTML = data.learners.length ? `
        <table class="data-table">
          <thead><tr><th>ID</th><th>Name</th><th>Email</th><th>Batch</th><th>Course</th><th>Joined</th><th>Status</th><th>Actions</th></tr></thead>
          <tbody>
            ${data.learners.map(l => `
              <tr>
                <td><span class="badge badge-grey">${esc(l.learner_code)}</span></td>
                <td><strong>${esc(l.full_name)}</strong></td>
                <td>${esc(l.email)}</td>
                <td>${l.current_batch_name ? `<span class="badge badge-purple">${esc(l.current_batch_name)}</span>` : '<span class="form-hint">Unassigned</span>'}</td>
                <td>${esc(l.course_name || '—')}</td>
                <td>${esc(formatDate(l.joining_date))}</td>
                <td>${statusBadge(l.status)}</td>
                <td>
                  <div class="toolbar-group">
                    <button class="btn btn-secondary btn-sm" data-edit-lrn="${l.id}">Edit</button>
                    <button class="btn btn-secondary btn-sm" data-transfer-lrn="${l.id}" ${l.status !== 'active' ? 'disabled' : ''}>Transfer</button>
                    <button class="btn btn-secondary btn-sm" data-hist-lrn="${l.id}">History</button>
                    <button class="btn ${l.status === 'active' ? 'btn-danger-soft' : 'btn-success-soft'} btn-sm" data-toggle-lrn="${l.id}" data-next="${l.status === 'active' ? 'inactive' : 'active'}">${l.status === 'active' ? 'Deactivate' : 'Activate'}</button>
                  </div>
                </td>
              </tr>
            `).join('')}
          </tbody>
        </table>
      ` : '<div class="empty-state">No learners found.</div>';

      el.querySelector('#learnersPager').innerHTML = `
        <span>Page ${data.page} of ${Math.max(1, data.pages)} (${data.total} total)</span>
        <button class="btn btn-secondary btn-sm" id="lrnPrev" ${data.page <= 1 ? 'disabled' : ''}>Prev</button>
        <button class="btn btn-secondary btn-sm" id="lrnNext" ${data.page >= data.pages ? 'disabled' : ''}>Next</button>
      `;
      el.querySelector('#lrnPrev').onclick = () => { if (page > 1) { page--; render(); } };
      el.querySelector('#lrnNext').onclick = () => { if (page < data.pages) { page++; render(); } };

      wrap.querySelectorAll('[data-edit-lrn]').forEach(btn => {
        btn.onclick = () => openLearnerModal(data.learners.find(x => x.id === Number(btn.dataset.editLrn)), render);
      });
      wrap.querySelectorAll('[data-transfer-lrn]').forEach(btn => {
        btn.onclick = () => openTransferModal(data.learners.find(x => x.id === Number(btn.dataset.transferLrn)), render);
      });
      wrap.querySelectorAll('[data-hist-lrn]').forEach(btn => {
        btn.onclick = () => viewLearnerHistory(btn.dataset.histLrn);
      });
      wrap.querySelectorAll('[data-toggle-lrn]').forEach(btn => {
        btn.onclick = async () => {
          const next = btn.dataset.next;
          const ok = await confirmDialog({ title: `${next === 'active' ? 'Activate' : 'Deactivate'} Learner`, message: `Mark this learner account as ${next}?`, danger: next === 'inactive' });
          if (!ok) return;
          try {
            await put(`/api/admin/learners/${btn.dataset.toggleLrn}`, { status: next });
            toast(`Learner marked as ${next}.`);
            render();
          } catch (err) { toast(err.message, 'error'); }
        };
      });
    }
    el.querySelector('#newLearnerBtn').onclick = () => openLearnerModal(null, render);
    el.querySelector('#learnerSearch').oninput = () => { page = 1; render(); };
    el.querySelector('#learnerBatchFilter').onchange = () => { page = 1; render(); };
    el.querySelector('#learnerStatusFilter').onchange = () => { page = 1; render(); };
    render();
  }

  function openLearnerModal(learner, onDone) {
    const isEdit = Boolean(learner);
    const m = openModal({
      title: isEdit ? 'Edit Learner' : 'Register New Learner',
      bodyHtml: `
        <form id="learnerForm" class="form-grid">
          <div class="form-group"><label>Full Name *</label><input name="full_name" class="form-control" value="${esc(learner?.full_name)}" required></div>
          <div class="form-group"><label>Email *</label><input type="email" name="email" class="form-control" value="${esc(learner?.email)}" required></div>
          <div class="form-group"><label>Mobile Number</label><input name="phone" class="form-control" value="${esc(learner?.phone)}"></div>
          <div class="form-group"><label>Joining Date</label><input type="date" name="joining_date" class="form-control" value="${esc(learner?.joining_date || todayIso())}"></div>
          ${isEdit ? `
            <div class="form-group"><label>Account Status</label><select name="status" class="form-control"><option value="active" ${learner.status === 'active' ? 'selected' : ''}>Active</option><option value="inactive" ${learner.status === 'inactive' ? 'selected' : ''}>Inactive</option></select></div>
          ` : `
            <div class="form-group"><label>Assign Batch</label><select name="batch_id" class="form-control"><option value="">-- Select Later --</option>${cachedBatches.filter(b => b.status === 'active').map(b => `<option value="${b.id}">${esc(b.batch_name)} (${esc(b.course_name)})</option>`).join('')}</select></div>
          `}
          <div class="form-group"><label>${isEdit ? 'Reset Password (optional)' : 'Password * (min 8 chars)'}</label><input type="password" name="password" class="form-control" ${isEdit ? '' : 'minlength="8" required'}></div>
        </form>
      `,
      footerHtml: `<button class="btn btn-secondary" id="mCancel">Cancel</button><button class="btn btn-primary" id="mSave">${isEdit ? 'Save Changes' : 'Register Learner'}</button>`,
    });
    m.querySelector('#mCancel').onclick = closeModal;
    m.querySelector('#mSave').onclick = async () => {
      const form = m.querySelector('#learnerForm');
      if (!form.reportValidity()) return;
      const fd = Object.fromEntries(new FormData(form).entries());
      if (isEdit && !fd.password) delete fd.password;
      try {
        if (isEdit) await put(`/api/admin/learners/${learner.id}`, fd);
        else await post('/api/admin/learners', fd);
        toast(isEdit ? 'Learner updated.' : 'Learner registered.');
        closeModal();
        if (onDone) onDone();
      } catch (err) { toast(err.message, 'error'); }
    };
  }

  function openTransferModal(learner, onDone) {
    const m = openModal({
      title: `Transfer / Assign Batch – ${learner.full_name}`,
      bodyHtml: `
        <div class="banner info">Current Batch: <strong>${esc(learner.current_batch_name || 'Unassigned')}</strong>. Historical attendance &amp; batch records will be preserved.</div>
        <form id="transferForm" class="form-grid">
          <div class="form-group full"><label>Target Batch *</label>
            <select name="batch_id" class="form-control" required>
              <option value="">-- Select Batch --</option>
              ${cachedBatches.filter(b => b.status === 'active' && b.id !== learner.current_batch_id).map(b => `<option value="${b.id}">${esc(b.batch_name)} (${esc(b.course_name)})</option>`).join('')}
            </select>
          </div>
          <div class="form-group"><label>Effective Date *</label><input type="date" name="effective_date" class="form-control" value="${todayIso()}" required></div>
          <div class="form-group"><label>Reason</label><input name="reason" class="form-control" placeholder="e.g. Schedule change"></div>
        </form>
      `,
      footerHtml: `<button class="btn btn-secondary" id="mCancel">Cancel</button><button class="btn btn-primary" id="mSave">Confirm Transfer</button>`,
    });
    m.querySelector('#mCancel').onclick = closeModal;
    m.querySelector('#mSave').onclick = async () => {
      const form = m.querySelector('#transferForm');
      if (!form.reportValidity()) return;
      const fd = Object.fromEntries(new FormData(form).entries());
      fd.learner_id = learner.id;
      try {
        const res = await post('/api/admin/assignments/learners', fd);
        toast(res.message);
        closeModal();
        if (onDone) onDone();
      } catch (err) { toast(err.message, 'error'); }
    };
  }

  async function viewLearnerHistory(learnerId) {
    const { learner } = await get(`/api/admin/learners/${learnerId}`);
    const hist = learner.batch_history || [];
    openModal({
      title: `Batch History – ${learner.full_name} (${learner.learner_code})`,
      size: 'lg',
      bodyHtml: hist.length
        ? `<table class="data-table"><thead><tr><th>Batch</th><th>Course</th><th>From</th><th>To</th><th>Reason</th><th>Status</th></tr></thead><tbody>${hist.map(h => `<tr><td><strong>${esc(h.batch_name)}</strong></td><td>${esc(h.course_name)}</td><td>${esc(formatDate(h.start_date))}</td><td>${esc(h.end_date ? formatDate(h.end_date) : 'Present')}</td><td>${esc(h.transfer_reason || '—')}</td><td>${h.is_active ? statusBadge('active') : statusBadge('completed')}</td></tr>`).join('')}</tbody></table>`
        : '<div class="empty-state">No batch history recorded yet.</div>',
    });
  }

  // ==================== ASSIGNMENTS ====================
  async function loadAssignments() {
    await ensureLookups();
    const el = document.getElementById('sec-assignments');
    const [taRes, laRes] = await Promise.all([
      get('/api/admin/assignments/trainers'),
      get('/api/admin/assignments/learners?include_history=true'),
    ]);
    el.innerHTML = `
      <div class="dash-grid-equal">
        <div class="card">
          <div class="card-header"><div><h3 class="card-title">Assign Trainer to Batch</h3><p class="card-subtitle">Supports multiple batches per trainer &amp; multiple trainers per batch</p></div></div>
          <form id="assignTrForm" class="form-grid" style="margin-bottom:16px">
            <div class="form-group"><label>Trainer</label><select name="trainer_id" class="form-control" required>${cachedTrainers.filter(t => t.status === 'active').map(t => `<option value="${t.id}">${esc(t.full_name)} (${esc(t.trainer_code)})</option>`).join('')}</select></div>
            <div class="form-group"><label>Batch</label><select name="batch_id" class="form-control" required>${cachedBatches.map(b => `<option value="${b.id}">${esc(b.batch_name)}</option>`).join('')}</select></div>
            <div class="form-group full"><button type="submit" class="btn btn-primary">Assign Trainer</button></div>
          </form>
          <div class="table-wrap">
            <table class="data-table">
              <thead><tr><th>Trainer</th><th>Batch</th><th>Assigned</th><th></th></tr></thead>
              <tbody>${taRes.assignments.map(a => `<tr><td><strong>${esc(a.trainer_name)}</strong></td><td>${esc(a.batch_name)}</td><td>${esc(formatDate(a.assigned_date))}</td><td><button class="btn btn-danger-soft btn-sm" data-unassign-tb="${a.id}">Remove</button></td></tr>`).join('') || '<tr><td colspan="4" class="empty-state">No active assignments</td></tr>'}</tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><div><h3 class="card-title">Learner Assignment / Transfer</h3><p class="card-subtitle">Each learner holds one active batch; transfers preserve history</p></div></div>
          <form id="assignLrnForm" class="form-grid" style="margin-bottom:16px">
            <div class="form-group"><label>Learner</label><select name="learner_id" class="form-control" required>${cachedLearners.filter(l => l.status === 'active').map(l => `<option value="${l.id}">${esc(l.full_name)} (${esc(l.learner_code)})</option>`).join('')}</select></div>
            <div class="form-group"><label>Batch</label><select name="batch_id" class="form-control" required>${cachedBatches.filter(b => b.status === 'active').map(b => `<option value="${b.id}">${esc(b.batch_name)}</option>`).join('')}</select></div>
            <div class="form-group"><label>Effective Date</label><input type="date" name="effective_date" class="form-control" value="${todayIso()}" required></div>
            <div class="form-group"><label>Reason</label><input name="reason" class="form-control" placeholder="Enrollment / transfer"></div>
            <div class="form-group full"><button type="submit" class="btn btn-primary">Assign / Transfer Learner</button></div>
          </form>
          <div class="table-wrap" style="max-height:300px;overflow-y:auto">
            <table class="data-table">
              <thead><tr><th>Learner</th><th>Batch</th><th>Period</th><th>State</th></tr></thead>
              <tbody>${laRes.assignments.slice(0, 30).map(a => `<tr><td>${esc(a.learner_name)}</td><td>${esc(a.batch_name)}</td><td>${esc(formatDate(a.start_date))} – ${a.end_date ? esc(formatDate(a.end_date)) : 'Now'}</td><td>${a.is_active ? statusBadge('active') : statusBadge('completed')}</td></tr>`).join('')}</tbody>
            </table>
          </div>
        </div>
      </div>
    `;

    el.querySelector('#assignTrForm').onsubmit = async (e) => {
      e.preventDefault();
      try {
        await post('/api/admin/assignments/trainers', Object.fromEntries(new FormData(e.target).entries()));
        toast('Trainer assigned to batch.');
        loadAssignments();
      } catch (err) { toast(err.message, 'error'); }
    };
    el.querySelector('#assignLrnForm').onsubmit = async (e) => {
      e.preventDefault();
      try {
        const res = await post('/api/admin/assignments/learners', Object.fromEntries(new FormData(e.target).entries()));
        toast(res.message);
        loadAssignments();
      } catch (err) { toast(err.message, 'error'); }
    };
    el.querySelectorAll('[data-unassign-tb]').forEach(btn => {
      btn.onclick = async () => {
        if (!await confirmDialog({ title: 'Remove Trainer', message: 'Remove this trainer from the selected batch?', danger: true })) return;
        await del(`/api/admin/assignments/trainers/${btn.dataset.unassignTb}`);
        toast('Trainer unassigned.');
        loadAssignments();
      };
    });
  }

  // ==================== ATTENDANCE & AUDIT LOGS ====================
  async function loadAttendance() {
    await ensureLookups();
    const el = document.getElementById('sec-attendance');
    el.innerHTML = `
      <div class="card">
        <div class="tabs">
          <button class="tab-btn active" data-atab="mark">Mark / Edit Sheet</button>
          <button class="tab-btn" data-atab="records">All Records</button>
          <button class="tab-btn" data-atab="audit">Audit Logs</button>
        </div>
        <div id="attTabBody"></div>
      </div>
    `;
    const body = el.querySelector('#attTabBody');
    el.querySelectorAll('.tab-btn').forEach(btn => {
      btn.onclick = () => {
        el.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        if (btn.dataset.atab === 'mark') renderMarkSheet(body);
        else if (btn.dataset.atab === 'records') renderAllRecords(body);
        else renderAuditLogs(body);
      };
    });
    renderMarkSheet(body);
  }

  function renderMarkSheet(container) {
    container.innerHTML = `
      <div class="toolbar">
        <div class="toolbar-group">
          <select id="attBatchSel" class="filter-input">${cachedBatches.map(b => `<option value="${b.id}">${esc(b.batch_name)} (${esc(b.status)})</option>`).join('')}</select>
          <input id="attDateSel" type="date" class="filter-input" value="${todayIso()}" max="${todayIso()}">
          <button id="attLoadBtn" class="btn btn-secondary btn-sm">Load Sheet</button>
        </div>
        <div class="toolbar-group">
          <label style="display:inline-flex;align-items:center;gap:6px;font-size:12px;color:var(--text-secondary)">
            <input type="checkbox" id="adminOverrideLeaveChk"> Override approved leave
          </label>
          <button id="markAllPresentBtn" class="btn btn-success-soft btn-sm">All Present</button>
          <button id="saveAdminAttBtn" class="btn btn-primary btn-sm">Save Attendance</button>
        </div>
      </div>
      <div id="adminOverrideReasonWrap" style="display:none;margin-bottom:12px">
        <input id="adminOverrideReason" class="form-control" placeholder="Mandatory audit reason for overriding approved leave (min 5 chars)">
      </div>
      <div id="attSheetNotice"></div>
      <div id="attSheetRows" class="table-wrap"></div>
    `;
    let currentRows = [];

    async function load() {
      const bid = container.querySelector('#attBatchSel').value;
      const dt = container.querySelector('#attDateSel').value;
      if (!bid) return;
      const sheet = await get(`/api/admin/attendance/sheet?batch_id=${bid}&date=${dt}`);
      currentRows = sheet.learners.map(r => ({ ...r, status: r.status || 'present' }));
      const notice = container.querySelector('#attSheetNotice');
      notice.innerHTML = sheet.is_holiday
        ? `<div class="banner warning">Holiday: <strong>${esc(sheet.holiday_name)}</strong> (${esc(dt)})</div>`
        : sheet.is_weekend ? `<div class="banner info">Non-working day / Weekend (${esc(dt)})</div>` : '';

      const wrap = container.querySelector('#attSheetRows');
      wrap.innerHTML = currentRows.length ? `
        <table class="data-table">
          <thead><tr><th>Learner</th><th>Status</th><th>Remarks</th><th>Notes</th></tr></thead>
          <tbody>
            ${currentRows.map((r, i) => `
              <tr>
                <td><strong>${esc(r.full_name)}</strong><div class="form-hint">${esc(r.learner_code)}</div></td>
                <td>
                  <div class="status-pills" data-row="${i}">
                    ${['present', 'absent', 'late', 'on_leave'].map(st => `<button type="button" class="status-pill-btn ${st} ${r.status === st ? 'active' : ''}" data-st="${st}">${st.replace('_', ' ').replace(/\b\w/g, c => c.toUpperCase())}</button>`).join('')}
                  </div>
                </td>
                <td><input class="form-control" style="min-width:160px;padding:6px 10px" data-rem="${i}" value="${esc(r.remarks)}" placeholder="Optional remark"></td>
                <td>
                  ${r.locked_by_leave ? `<span class="badge badge-info">Approved Leave${r.approved_leave_duration === 'half_day' ? ' (Half)' : ''}</span>` : ''}
                  ${r.approved_leave_duration === 'half_day' ? `<select class="filter-input" style="margin-top:4px;min-width:120px" data-half-other="${i}"><option value="present" ${(r.half_day_other_status || 'present') === 'present' ? 'selected' : ''}>Other half: Present</option><option value="absent" ${r.half_day_other_status === 'absent' ? 'selected' : ''}>Other half: Absent</option></select>` : ''}
                  ${r.has_pending_leave ? '<span class="badge badge-warning">Pending Leave</span>' : ''}
                </td>
              </tr>
            `).join('')}
          </tbody>
        </table>
      ` : '<div class="empty-state">No active learners assigned to this batch on the selected date.</div>';

      wrap.querySelectorAll('.status-pills').forEach(group => {
        const idx = Number(group.dataset.row);
        group.querySelectorAll('.status-pill-btn').forEach(b => {
          b.onclick = () => {
            group.querySelectorAll('.status-pill-btn').forEach(x => x.classList.remove('active'));
            b.classList.add('active');
            currentRows[idx].status = b.dataset.st;
          };
        });
      });
      wrap.querySelectorAll('[data-rem]').forEach(inp => {
        inp.oninput = () => { currentRows[Number(inp.dataset.rem)].remarks = inp.value; };
      });
      wrap.querySelectorAll('[data-half-other]').forEach(sel => {
        sel.onchange = () => { currentRows[Number(sel.dataset.halfOther)].half_day_other_status = sel.value; };
      });
    }

    container.querySelector('#adminOverrideLeaveChk').onchange = (e) => {
      container.querySelector('#adminOverrideReasonWrap').style.display = e.target.checked ? '' : 'none';
    };
    container.querySelector('#attLoadBtn').onclick = load;
    container.querySelector('#attBatchSel').onchange = load;
    container.querySelector('#attDateSel').onchange = load;
    container.querySelector('#markAllPresentBtn').onclick = () => {
      currentRows.forEach((r, idx) => {
        if (!r.locked_by_leave) {
          r.status = 'present';
          const group = container.querySelector(`.status-pills[data-row="${idx}"]`);
          if (group) {
            group.querySelectorAll('.status-pill-btn').forEach(b => b.classList.toggle('active', b.dataset.st === 'present'));
          }
        }
      });
    };
    container.querySelector('#saveAdminAttBtn').onclick = async () => {
      if (!currentRows.length) return;
      const allowOverride = container.querySelector('#adminOverrideLeaveChk').checked;
      const reason = allowOverride
        ? container.querySelector('#adminOverrideReason').value.trim()
        : 'Admin attendance sheet submission';
      if (allowOverride && reason.length < 5) {
        toast('Please enter a reason (min 5 chars) when overriding approved leave.', 'error');
        return;
      }
      try {
        const res = await post('/api/admin/attendance/mark', {
          batch_id: Number(container.querySelector('#attBatchSel').value),
          date: container.querySelector('#attDateSel').value,
          entries: currentRows.map(r => ({
            learner_id: r.learner_id,
            status: r.status,
            remarks: r.remarks,
            half_day_other_status: r.approved_leave_duration === 'half_day' ? (r.half_day_other_status || 'present') : undefined,
          })),
          allow_override_leave: allowOverride,
          reason,
        });
        const rr = res.results;
        toast(`Saved: ${rr.created} created, ${rr.updated} updated, ${rr.unchanged} unchanged.`);
        load();
      } catch (err) { toast(err.message, 'error'); }
    };
    load();
  }

  function renderAllRecords(container) {
    let page = 1;
    container.innerHTML = `
      <div class="toolbar">
        <div class="toolbar-group">
          <select id="recBatch" class="filter-input"><option value="">All Batches</option>${cachedBatches.map(b => `<option value="${b.id}">${esc(b.batch_name)}</option>`).join('')}</select>
          <select id="recStatus" class="filter-input"><option value="">All Status</option><option value="present">Present</option><option value="absent">Absent</option><option value="late">Late</option><option value="on_leave">On Leave</option></select>
          <input id="recDate" type="date" class="filter-input">
          <button id="recFilterBtn" class="btn btn-secondary btn-sm">Filter</button>
        </div>
      </div>
      <div id="recTableWrap" class="table-wrap"></div>
      <div id="recPager" class="pagination"></div>
    `;
    async function load() {
      const p = new URLSearchParams({ page: String(page), per_page: '25' });
      if (container.querySelector('#recBatch').value) p.set('batch_id', container.querySelector('#recBatch').value);
      if (container.querySelector('#recStatus').value) p.set('status', container.querySelector('#recStatus').value);
      if (container.querySelector('#recDate').value) p.set('date', container.querySelector('#recDate').value);
      const data = await get(`/api/admin/attendance?${p.toString()}`);
      const records = data.records;
      const wrap = container.querySelector('#recTableWrap');
      wrap.innerHTML = records.length ? `
        <table class="data-table">
          <thead><tr><th>Date</th><th>Learner</th><th>Batch</th><th>Status</th><th>Remarks</th><th>Marked By</th><th>Action</th></tr></thead>
          <tbody>
            ${records.map(r => `
              <tr>
                <td>${esc(formatDate(r.attendance_date))}</td>
                <td><strong>${esc(r.learner_name)}</strong><div class="form-hint">${esc(r.learner_code)}</div></td>
                <td>${esc(r.batch_name)}</td>
                <td>${statusBadge(r.status)}${r.is_half_day_leave ? `<div class="form-hint">Other half: ${esc(r.half_day_other_status || 'present')}</div>` : ''}</td>
                <td>${esc(r.remarks || '—')}</td>
                <td>${esc(r.marked_by_name)}</td>
                <td><button class="btn btn-secondary btn-sm" data-correct="${r.id}">Correct</button></td>
              </tr>
            `).join('')}
          </tbody>
        </table>
      ` : '<div class="empty-state">No attendance records match filters.</div>';
      container.querySelector('#recPager').innerHTML = `
        <span>Page ${data.page} of ${Math.max(1, data.pages)} (${data.total} total)</span>
        <button class="btn btn-secondary btn-sm" id="recPrev" ${data.page <= 1 ? 'disabled' : ''}>Prev</button>
        <button class="btn btn-secondary btn-sm" id="recNext" ${data.page >= data.pages ? 'disabled' : ''}>Next</button>
      `;
      container.querySelector('#recPrev').onclick = () => { if (page > 1) { page--; load(); } };
      container.querySelector('#recNext').onclick = () => { if (page < data.pages) { page++; load(); } };
      wrap.querySelectorAll('[data-correct]').forEach(btn => {
        btn.onclick = () => {
          const rec = records.find(x => x.id === Number(btn.dataset.correct));
          openCorrectModal(rec, load);
        };
      });
    }
    container.querySelector('#recFilterBtn').onclick = () => { page = 1; load(); };
    load();
  }

  function openCorrectModal(rec, onDone) {
    const m = openModal({
      title: `Audit-Logged Correction – ${rec.learner_name}`,
      bodyHtml: `
        <div class="banner warning">Every change is permanently recorded in <strong>attendance_audit_logs</strong> with your user ID, timestamp, previous value, and reason.</div>
        <form id="corrForm" class="form-grid">
          <div class="form-group"><label>Date</label><input class="form-control" value="${esc(rec.attendance_date)}" disabled></div>
          <div class="form-group"><label>Previous Status</label><input class="form-control" value="${esc(rec.status)}" disabled></div>
          <div class="form-group full"><label>New Status *</label>
            <select name="status" class="form-control">
              ${['present', 'absent', 'late', 'on_leave'].map(s => `<option value="${s}" ${rec.status === s ? 'selected' : ''}>${s.replace('_', ' ').toUpperCase()}</option>`).join('')}
            </select>
          </div>
          <div class="form-group full"><label>Remarks</label><input name="remarks" class="form-control" value="${esc(rec.remarks)}"></div>
          <div class="form-group full"><label>Correction Reason * (mandatory for audit)</label><textarea name="reason" class="form-control" rows="2" minlength="5" required placeholder="Explain why this record is being corrected"></textarea></div>
        </form>
      `,
      footerHtml: `<button class="btn btn-secondary" id="mCancel">Cancel</button><button class="btn btn-primary" id="mSave">Apply Correction</button>`,
    });
    m.querySelector('#mCancel').onclick = closeModal;
    m.querySelector('#mSave').onclick = async () => {
      const form = m.querySelector('#corrForm');
      if (!form.reportValidity()) return;
      const fd = Object.fromEntries(new FormData(form).entries());
      fd.override_leave = true;
      try {
        await put(`/api/admin/attendance/${rec.id}`, fd);
        toast('Attendance corrected and audit logged.');
        closeModal();
        if (onDone) onDone();
      } catch (err) { toast(err.message, 'error'); }
    };
  }

  async function renderAuditLogs(container) {
    container.innerHTML = `
      <div class="toolbar">
        <div class="toolbar-group">
          <select id="audBatch" class="filter-input"><option value="">All Batches</option>${cachedBatches.map(b => `<option value="${b.id}">${esc(b.batch_name)}</option>`).join('')}</select>
          <input id="audFrom" type="date" class="filter-input" title="From date">
          <input id="audTo" type="date" class="filter-input" title="To date">
          <button id="audFilterBtn" class="btn btn-secondary btn-sm">Filter</button>
        </div>
      </div>
      <div id="audWrap" class="table-wrap"></div>
    `;
    async function load() {
      const p = new URLSearchParams();
      if (container.querySelector('#audBatch').value) p.set('batch_id', container.querySelector('#audBatch').value);
      if (container.querySelector('#audFrom').value) p.set('from_date', container.querySelector('#audFrom').value);
      if (container.querySelector('#audTo').value) p.set('to_date', container.querySelector('#audTo').value);
      const { logs } = await get(`/api/admin/attendance/audit-logs?${p.toString()}`);
      container.querySelector('#audWrap').innerHTML = logs.length ? `
        <table class="data-table">
          <thead><tr><th>Timestamp</th><th>Date</th><th>Learner</th><th>Batch</th><th>Change</th><th>Changed By</th><th>Reason</th></tr></thead>
          <tbody>
            ${logs.map(l => `
              <tr>
                <td>${esc(formatDateTime(l.changed_at))}</td>
                <td>${esc(formatDate(l.attendance_date))}</td>
                <td><strong>${esc(l.learner_name)}</strong></td>
                <td>${esc(l.batch_name)}</td>
                <td>${statusBadge(l.previous_status || 'none')} &rarr; ${statusBadge(l.new_status)}</td>
                <td>${esc(l.changed_by_name)} <span class="form-hint">(${esc(l.changed_by_role)})</span></td>
                <td>${esc(l.reason)}</td>
              </tr>
            `).join('')}
          </tbody>
        </table>
      ` : '<div class="empty-state">No attendance corrections logged matching filters.</div>';
    }
    container.querySelector('#audFilterBtn').onclick = load;
    load();
  }

  // ==================== LEAVE MANAGEMENT ====================
  async function loadLeaves() {
    await ensureLookups();
    const el = document.getElementById('sec-leaves');
    el.innerHTML = `
      <div class="card">
        <div class="toolbar">
          <div class="toolbar-group">
            <select id="lvStatus" class="filter-input">
              <option value="">All Status</option>
              <option value="pending">Pending</option>
              <option value="approved">Approved</option>
              <option value="rejected">Rejected</option>
              <option value="cancelled">Cancelled</option>
            </select>
            <select id="lvBatch" class="filter-input"><option value="">All Batches</option>${cachedBatches.map(b => `<option value="${b.id}">${esc(b.batch_name)}</option>`).join('')}</select>
            <input id="lvDate" type="date" class="filter-input">
            <button id="lvFilterBtn" class="btn btn-secondary btn-sm">Apply</button>
          </div>
        </div>
        <div id="leavesTableWrap" class="table-wrap"></div>
      </div>
    `;
    async function render() {
      const p = new URLSearchParams();
      if (el.querySelector('#lvStatus').value) p.set('status', el.querySelector('#lvStatus').value);
      if (el.querySelector('#lvBatch').value) p.set('batch_id', el.querySelector('#lvBatch').value);
      if (el.querySelector('#lvDate').value) p.set('date', el.querySelector('#lvDate').value);
      const { leaves } = await get(`/api/admin/leaves?${p.toString()}`);
      const wrap = el.querySelector('#leavesTableWrap');
      wrap.innerHTML = leaves.length ? `
        <table class="data-table">
          <thead><tr><th>Learner</th><th>Batch</th><th>Type</th><th>Dates</th><th>Days</th><th>Reason</th><th>Doc</th><th>Status</th><th>Actions</th></tr></thead>
          <tbody>
            ${leaves.map(lv => `
              <tr>
                <td><strong>${esc(lv.learner_name)}</strong><div class="form-hint">${esc(lv.learner_code)}</div></td>
                <td>${esc(lv.batch_name)}</td>
                <td>${esc(lv.duration_type.replace('_', ' '))}${lv.half_day_session ? ` (${esc(lv.half_day_session)})` : ''}</td>
                <td>${esc(formatDate(lv.from_date))}${lv.to_date !== lv.from_date ? '<br>' + esc(formatDate(lv.to_date)) : ''}</td>
                <td>${lv.total_days}</td>
                <td style="max-width:220px">${esc(lv.reason)}${lv.reviewer_remarks ? `<div class="form-hint"><strong>Note:</strong> ${esc(lv.reviewer_remarks)}</div>` : ''}</td>
                <td>${lv.has_document ? `<a href="${esc(lv.document_url)}" target="_blank" rel="noopener">View</a>` : '—'}</td>
                <td>${statusBadge(lv.status)}</td>
                <td>
                  <div class="toolbar-group">
                    <button class="btn btn-secondary btn-sm" data-lv-info="${lv.id}">Details</button>
                    ${lv.status === 'pending' ? `
                      <button class="btn btn-success-soft btn-sm" data-rev="${lv.id}" data-dec="approved">Approve</button>
                      <button class="btn btn-danger-soft btn-sm" data-rev="${lv.id}" data-dec="rejected">Reject</button>
                    ` : ''}
                  </div>
                </td>
              </tr>
            `).join('')}
          </tbody>
        </table>
      ` : '<div class="empty-state">No leave applications found.</div>';

      wrap.querySelectorAll('[data-rev]').forEach(btn => {
        btn.onclick = () => openLeaveReviewModal(btn.dataset.rev, btn.dataset.dec, () => { render(); shell.loadNotifications(); });
      });
      wrap.querySelectorAll('[data-lv-info]').forEach(btn => {
        btn.onclick = () => {
          const lv = leaves.find(x => x.id === Number(btn.dataset.lvInfo));
          const hist = (lv.approval_history || []).map(a => `<li><strong>${esc(a.action.toUpperCase())}</strong> by ${esc(a.reviewer_name)} (${esc(a.reviewer_role)}) on ${esc(formatDateTime(a.action_at))}${a.remarks ? ` — <em>${esc(a.remarks)}</em>` : ''}</li>`).join('');
          openModal({
            title: `Leave Application #${lv.id} – ${lv.learner_name}`,
            bodyHtml: `
              <div class="form-grid">
                <div class="form-group"><label>Status</label><div>${statusBadge(lv.status)}</div></div>
                <div class="form-group"><label>Batch</label><div>${esc(lv.batch_name)}</div></div>
                <div class="form-group"><label>Dates</label><div>${esc(formatDate(lv.from_date))} – ${esc(formatDate(lv.to_date))} (${lv.total_days} day)</div></div>
                <div class="form-group"><label>Type</label><div>${esc(lv.duration_type.replace('_', ' '))}${lv.half_day_session ? ` (${esc(lv.half_day_session)})` : ''}</div></div>
                <div class="form-group full"><label>Reason</label><div>${esc(lv.reason)}</div></div>
                <div class="form-group full"><label>Document</label><div>${lv.has_document ? `<a href="${esc(lv.document_url)}" target="_blank" rel="noopener">${esc(lv.document_name)}</a>` : 'None'}</div></div>
                <div class="form-group full"><label>Decision History</label>${hist ? `<ul style="margin:4px 0 0;padding-left:18px;font-size:12.5px">${hist}</ul>` : '<div class="form-hint">No decisions yet.</div>'}</div>
              </div>
            `,
          });
        };
      });
    }
    el.querySelector('#lvFilterBtn').onclick = render;
    el.querySelector('#lvStatus').onchange = render;
    render();
  }

  function openLeaveReviewModal(leaveId, decision, onDone) {
    const isApprove = decision === 'approved';
    const m = openModal({
      title: isApprove ? 'Approve Leave Application' : 'Reject Leave Application',
      bodyHtml: `
        <p style="margin:0 0 12px;color:var(--text-secondary)">${isApprove ? 'Approving will automatically mark the covered working days as <strong>On Leave</strong> in attendance and recalculate attendance percentages.' : 'Provide optional remarks explaining the rejection.'}</p>
        <div class="form-group"><label>Reviewer Remarks</label><textarea id="revRemarks" class="form-control" rows="3" placeholder="Optional remarks for learner..."></textarea></div>
      `,
      footerHtml: `<button class="btn btn-secondary" id="mCancel">Cancel</button><button class="btn ${isApprove ? 'btn-primary' : 'btn-danger'}" id="mConfirm">${isApprove ? 'Confirm Approval' : 'Confirm Rejection'}</button>`,
    });
    m.querySelector('#mCancel').onclick = closeModal;
    m.querySelector('#mConfirm').onclick = async () => {
      try {
        await post(`/api/admin/leaves/${leaveId}/review`, { decision, remarks: m.querySelector('#revRemarks').value.trim() });
        toast(`Leave application ${decision}.`);
        closeModal();
        if (onDone) onDone();
      } catch (err) { toast(err.message, 'error'); }
    };
  }

  // ==================== REPORTS ====================
  async function loadReports() {
    await ensureLookups();
    const el = document.getElementById('sec-reports');
    const now = new Date();
    const ym = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
    el.innerHTML = `
      <div class="card">
        <div class="tabs">
          <button class="tab-btn active" data-rtab="daily">Daily Report</button>
          <button class="tab-btn" data-rtab="monthly">Monthly Report</button>
          <button class="tab-btn" data-rtab="individual">Individual Learner</button>
          <button class="tab-btn" data-rtab="batch_wise">Batch-wise Report</button>
        </div>
        <div id="repControls" class="toolbar"></div>
        <div id="repOutput"></div>
      </div>
    `;
    const ctrl = el.querySelector('#repControls');
    const out = el.querySelector('#repOutput');

    function setTab(tab) {
      el.querySelectorAll('.tab-btn').forEach(b => b.classList.toggle('active', b.dataset.rtab === tab));
      out.innerHTML = '';
      if (tab === 'daily') {
        ctrl.innerHTML = `
          <div class="toolbar-group">
            <select id="rpBatch" class="filter-input">${cachedBatches.map(b => `<option value="${b.id}">${esc(b.batch_name)}</option>`).join('')}</select>
            <input id="rpDate" type="date" class="filter-input" value="${todayIso()}">
            <button id="rpRun" class="btn btn-primary btn-sm">Generate</button>
          </div>
          <div class="toolbar-group">
            <button id="rpCsv" class="btn btn-secondary btn-sm">Export CSV</button>
            <button id="rpXlsx" class="btn btn-secondary btn-sm">Export Excel</button>
          </div>
        `;
        const qs = () => `batch_id=${ctrl.querySelector('#rpBatch').value}&date=${ctrl.querySelector('#rpDate').value}`;
        ctrl.querySelector('#rpRun').onclick = async () => {
          const r = await get(`/api/reports/daily?${qs()}`);
          const sm = r.summary;
          out.innerHTML = `
            <div class="kpi-strip">
              <div class="kpi-mini"><div class="num">${sm.total_learners}</div><div class="lbl">Learners</div></div>
              <div class="kpi-mini"><div class="num" style="color:var(--success)">${sm.present}</div><div class="lbl">Present</div></div>
              <div class="kpi-mini"><div class="num" style="color:var(--warning)">${sm.late}</div><div class="lbl">Late</div></div>
              <div class="kpi-mini"><div class="num" style="color:var(--danger)">${sm.absent}</div><div class="lbl">Absent</div></div>
              <div class="kpi-mini"><div class="num" style="color:var(--info)">${sm.on_leave}</div><div class="lbl">On Leave</div></div>
            </div>
            <div class="table-wrap"><table class="data-table"><thead><tr><th>ID</th><th>Name</th><th>Email</th><th>Status</th><th>Remarks</th></tr></thead><tbody>${r.rows.map(x => `<tr><td>${esc(x.learner_code)}</td><td><strong>${esc(x.learner_name)}</strong></td><td>${esc(x.email)}</td><td>${statusBadge(x.status)}</td><td>${esc(x.remarks || '—')}</td></tr>`).join('')}</tbody></table></div>
          `;
        };
        ctrl.querySelector('#rpCsv').onclick = () => window.location.href = `/api/reports/daily?${qs()}&export=csv`;
        ctrl.querySelector('#rpXlsx').onclick = () => window.location.href = `/api/reports/daily?${qs()}&export=xlsx`;
        ctrl.querySelector('#rpRun').click();
      } else if (tab === 'monthly') {
        ctrl.innerHTML = `
          <div class="toolbar-group">
            <select id="rpBatch" class="filter-input">${cachedBatches.map(b => `<option value="${b.id}">${esc(b.batch_name)}</option>`).join('')}</select>
            <input id="rpMonth" type="month" class="filter-input" value="${ym}">
            <button id="rpRun" class="btn btn-primary btn-sm">Generate</button>
          </div>
          <div class="toolbar-group">
            <button id="rpCsv" class="btn btn-secondary btn-sm">Export CSV</button>
            <button id="rpXlsx" class="btn btn-secondary btn-sm">Export Excel</button>
          </div>
        `;
        const qs = () => {
          const [y, m] = ctrl.querySelector('#rpMonth').value.split('-');
          return `batch_id=${ctrl.querySelector('#rpBatch').value}&year=${y}&month=${Number(m)}`;
        };
        ctrl.querySelector('#rpRun').onclick = async () => {
          const r = await get(`/api/reports/monthly?${qs()}`);
          const sm = r.summary;
          out.innerHTML = `
            <div class="kpi-strip">
              <div class="kpi-mini"><div class="num">${sm.total_learners}</div><div class="lbl">Learners</div></div>
              <div class="kpi-mini"><div class="num" style="color:var(--success)">${sm.total_present}</div><div class="lbl">Present Days</div></div>
              <div class="kpi-mini"><div class="num" style="color:var(--warning)">${sm.total_late}</div><div class="lbl">Late Days</div></div>
              <div class="kpi-mini"><div class="num" style="color:var(--danger)">${sm.total_absent}</div><div class="lbl">Absent Days</div></div>
              <div class="kpi-mini"><div class="num" style="color:var(--info)">${sm.total_approved_leave}</div><div class="lbl">Approved Leave</div></div>
              <div class="kpi-mini"><div class="num" style="color:var(--primary)">${sm.average_attendance_percentage}%</div><div class="lbl">Avg Attendance</div></div>
            </div>
            <div class="table-wrap"><table class="data-table"><thead><tr><th>ID</th><th>Learner</th><th>Working Days</th><th>Unmarked</th><th>Present</th><th>Late</th><th>Absent</th><th>Leave</th><th>Countable</th><th>%</th></tr></thead><tbody>${r.rows.map(x => `<tr><td>${esc(x.learner_code)}</td><td><strong>${esc(x.learner_name)}</strong></td><td>${x.total_working_days}</td><td>${x.unmarked_days ?? 0}</td><td>${x.present_days}</td><td>${x.late_days}</td><td>${x.absent_days}</td><td>${x.approved_leave_days}</td><td>${x.countable_working_days}</td><td><strong>${x.attendance_percentage}%</strong></td></tr>`).join('')}</tbody></table></div>
          `;
        };
        ctrl.querySelector('#rpCsv').onclick = () => window.location.href = `/api/reports/monthly?${qs()}&export=csv`;
        ctrl.querySelector('#rpXlsx').onclick = () => window.location.href = `/api/reports/monthly?${qs()}&export=xlsx`;
        ctrl.querySelector('#rpRun').click();
      } else if (tab === 'individual') {
        ctrl.innerHTML = `
          <div class="toolbar-group">
            <select id="rpLearner" class="filter-input">${cachedLearners.map(l => `<option value="${l.id}">${esc(l.full_name)} (${esc(l.learner_code)})</option>`).join('')}</select>
            <input id="rpMonth" type="month" class="filter-input" value="">
            <button id="rpRun" class="btn btn-primary btn-sm">Generate</button>
          </div>
          <div class="toolbar-group">
            <button id="rpCsv" class="btn btn-secondary btn-sm">Export CSV</button>
            <button id="rpXlsx" class="btn btn-secondary btn-sm">Export Excel</button>
          </div>
        `;
        const qs = () => {
          const mv = ctrl.querySelector('#rpMonth').value;
          const base = `learner_id=${ctrl.querySelector('#rpLearner').value}`;
          if (!mv) return base;
          const [y, m] = mv.split('-');
          return `${base}&year=${y}&month=${Number(m)}`;
        };
        ctrl.querySelector('#rpRun').onclick = async () => {
          const r = await get(`/api/reports/individual?${qs()}`);
          const sm = r.summary;
          out.innerHTML = `
            <div class="kpi-strip">
              <div class="kpi-mini"><div class="num">${sm.total_working_days}</div><div class="lbl">Working Days</div></div>
              <div class="kpi-mini"><div class="num" style="color:var(--success)">${sm.present_days}</div><div class="lbl">Present</div></div>
              <div class="kpi-mini"><div class="num" style="color:var(--warning)">${sm.late_days}</div><div class="lbl">Late</div></div>
              <div class="kpi-mini"><div class="num" style="color:var(--danger)">${sm.absent_days}</div><div class="lbl">Absent</div></div>
              <div class="kpi-mini"><div class="num" style="color:var(--info)">${sm.approved_leave_days}</div><div class="lbl">Approved Leave</div></div>
              <div class="kpi-mini"><div class="num" style="color:var(--primary)">${sm.attendance_percentage}%</div><div class="lbl">Attendance %</div></div>
            </div>
            <div class="table-wrap"><table class="data-table"><thead><tr><th>Date</th><th>Batch</th><th>Status</th><th>Remarks</th><th>Marked By</th></tr></thead><tbody>${r.attendance_history.map(x => `<tr><td>${esc(formatDate(x.attendance_date))}</td><td>${esc(x.batch_name)}</td><td>${statusBadge(x.status)}</td><td>${esc(x.remarks || '—')}</td><td>${esc(x.marked_by_name)}</td></tr>`).join('') || '<tr><td colspan="5" class="empty-state">No records</td></tr>'}</tbody></table></div>
          `;
        };
        ctrl.querySelector('#rpCsv').onclick = () => window.location.href = `/api/reports/individual?${qs()}&export=csv`;
        ctrl.querySelector('#rpXlsx').onclick = () => window.location.href = `/api/reports/individual?${qs()}&export=xlsx`;
        if (cachedLearners.length) ctrl.querySelector('#rpRun').click();
      } else {
        ctrl.innerHTML = `
          <div class="toolbar-group">
            <input id="rpMonth" type="month" class="filter-input" value="">
            <button id="rpRun" class="btn btn-primary btn-sm">Generate</button>
          </div>
          <div class="toolbar-group">
            <button id="rpCsv" class="btn btn-secondary btn-sm">Export CSV</button>
            <button id="rpXlsx" class="btn btn-secondary btn-sm">Export Excel</button>
          </div>
        `;
        const qs = () => {
          const mv = ctrl.querySelector('#rpMonth').value;
          if (!mv) return '';
          const [y, m] = mv.split('-');
          return `year=${y}&month=${Number(m)}`;
        };
        ctrl.querySelector('#rpRun').onclick = async () => {
          const q = qs();
          const r = await get(`/api/reports/batch-wise${q ? '?' + q : ''}`);
          out.innerHTML = `<div class="table-wrap"><table class="data-table"><thead><tr><th>Batch</th><th>Course</th><th>Trainer(s)</th><th>Learners</th><th>Present</th><th>Late</th><th>Absent</th><th>Leave</th><th>Avg %</th></tr></thead><tbody>${r.rows.map(x => `<tr><td><strong>${esc(x.batch_name)}</strong></td><td>${esc(x.course_name)}</td><td>${esc(x.trainers)}</td><td>${x.total_learners}</td><td>${x.total_present}</td><td>${x.total_late}</td><td>${x.total_absent}</td><td>${x.total_approved_leave}</td><td><strong>${x.average_attendance_percentage}%</strong></td></tr>`).join('')}</tbody></table></div>`;
        };
        ctrl.querySelector('#rpCsv').onclick = () => window.location.href = `/api/reports/batch-wise?${qs()}&export=csv`;
        ctrl.querySelector('#rpXlsx').onclick = () => window.location.href = `/api/reports/batch-wise?${qs()}&export=xlsx`;
        ctrl.querySelector('#rpRun').click();
      }
    }

    el.querySelectorAll('.tab-btn').forEach(btn => btn.onclick = () => setTab(btn.dataset.rtab));
    setTab('daily');
  }

  // ==================== HOLIDAYS ====================
  async function loadHolidays() {
    const el = document.getElementById('sec-holidays');
    const { holidays } = await get('/api/admin/holidays');
    el.innerHTML = `
      <div class="dash-grid-2">
        <div class="card">
          <div class="card-header"><h3 class="card-title">Configured Holidays &amp; Non-Working Days</h3></div>
          <div class="table-wrap">
            <table class="data-table">
              <thead><tr><th>Date</th><th>Name</th><th>Type</th><th>Description</th><th></th></tr></thead>
              <tbody>${holidays.map(h => `<tr><td><strong>${esc(formatDate(h.holiday_date))}</strong></td><td>${esc(h.name)}</td><td><span class="badge badge-info">${esc(h.holiday_type.replace('_', ' '))}</span></td><td>${esc(h.description || '—')}</td><td><button class="btn btn-danger-soft btn-sm" data-del-hol="${h.id}">Delete</button></td></tr>`).join('') || '<tr><td colspan="5" class="empty-state">No holidays added.</td></tr>'}</tbody>
            </table>
          </div>
        </div>
        <div class="card">
          <div class="card-header"><h3 class="card-title">Add Holiday</h3></div>
          <form id="holidayForm" class="form-grid">
            <div class="form-group full"><label>Date *</label><input type="date" name="holiday_date" class="form-control" required></div>
            <div class="form-group full"><label>Holiday Name *</label><input name="name" class="form-control" placeholder="e.g. Republic Day" required></div>
            <div class="form-group full"><label>Type</label><select name="holiday_type" class="form-control"><option value="academy">Academy Holiday</option><option value="national">National Holiday</option><option value="non_working">Non-Working Day</option></select></div>
            <div class="form-group full"><label>Description</label><input name="description" class="form-control"></div>
            <div class="form-group full"><button type="submit" class="btn btn-primary btn-block">+ Add Holiday</button></div>
          </form>
        </div>
      </div>
    `;
    el.querySelector('#holidayForm').onsubmit = async (e) => {
      e.preventDefault();
      try {
        await post('/api/admin/holidays', Object.fromEntries(new FormData(e.target).entries()));
        toast('Holiday added.');
        loadHolidays();
      } catch (err) { toast(err.message, 'error'); }
    };
    el.querySelectorAll('[data-del-hol]').forEach(btn => {
      btn.onclick = async () => {
        if (!await confirmDialog({ title: 'Remove Holiday', message: 'Remove this holiday from the academy calendar?', danger: true })) return;
        await del(`/api/admin/holidays/${btn.dataset.delHol}`);
        toast('Holiday removed.');
        loadHolidays();
      };
    });
  }

  // ==================== SETTINGS ====================
  async function loadSettings() {
    const el = document.getElementById('sec-settings');
    const { settings } = await get('/api/admin/settings');
    const val = (k) => settings[k]?.setting_value || '';
    el.innerHTML = `
      <div class="card" style="max-width:820px">
        <div class="card-header"><div><h3 class="card-title">Academy Policy Configuration</h3><p class="card-subtitle">Controls leave approval authority, attendance calculation, and edit windows</p></div></div>
        <form id="settingsForm">
          <div class="settings-row">
            <div class="settings-meta"><div class="settings-title">Leave Approval Authority</div><div class="settings-desc">Allow assigned trainers to approve/reject leaves, or restrict to Admin only.</div></div>
            <div class="settings-ctrl"><select name="leave_approval_authority" class="form-control"><option value="both" ${val('leave_approval_authority') === 'both' ? 'selected' : ''}>Admin &amp; Assigned Trainer</option><option value="admin_only" ${val('leave_approval_authority') === 'admin_only' ? 'selected' : ''}>Admin Only</option></select></div>
          </div>
          <div class="settings-row">
            <div class="settings-meta"><div class="settings-title">Trainer Attendance Correction Window (Days)</div><div class="settings-desc">Number of past days a Trainer is permitted to edit attendance records.</div></div>
            <div class="settings-ctrl"><input type="number" min="0" max="90" name="attendance_correction_days" class="form-control" value="${esc(val('attendance_correction_days'))}"></div>
          </div>
          <div class="settings-row">
            <div class="settings-meta"><div class="settings-title">Count Late as Attended</div><div class="settings-desc">BRD default: Present + Late count as attended in percentage formula.</div></div>
            <div class="settings-ctrl"><select name="late_counts_as_present" class="form-control"><option value="true" ${val('late_counts_as_present') === 'true' ? 'selected' : ''}>Yes (BRD Default)</option><option value="false" ${val('late_counts_as_present') === 'false' ? 'selected' : ''}>No</option></select></div>
          </div>
          <div class="settings-row">
            <div class="settings-meta"><div class="settings-title">Allow Past-Date Leave Applications</div><div class="settings-desc">Permit learners to submit retroactive leave requests.</div></div>
            <div class="settings-ctrl"><select name="allow_past_date_leave" class="form-control"><option value="true" ${val('allow_past_date_leave') === 'true' ? 'selected' : ''}>Allowed</option><option value="false" ${val('allow_past_date_leave') === 'false' ? 'selected' : ''}>Disabled</option></select></div>
          </div>
          <div class="settings-row">
            <div class="settings-meta"><div class="settings-title">Max Past Leave Days</div><div class="settings-desc">Maximum days in the past allowed when past-date leave is enabled.</div></div>
            <div class="settings-ctrl"><input type="number" min="0" max="120" name="max_past_leave_days" class="form-control" value="${esc(val('max_past_leave_days'))}"></div>
          </div>
          <div class="settings-row">
            <div class="settings-meta"><div class="settings-title">Weekly Off Days</div><div class="settings-desc">Python weekday numbers (0=Mon .. 5=Sat, 6=Sun). Default "5,6" = Sat &amp; Sun.</div></div>
            <div class="settings-ctrl"><input type="text" name="weekly_off_days" class="form-control" value="${esc(val('weekly_off_days'))}"></div>
          </div>
          <div style="margin-top:18px;text-align:right"><button type="submit" class="btn btn-primary">Save Policy Settings</button></div>
        </form>
      </div>
    `;
    el.querySelector('#settingsForm').onsubmit = async (e) => {
      e.preventDefault();
      try {
        await put('/api/admin/settings', Object.fromEntries(new FormData(e.target).entries()));
        toast('Academy policy settings saved.');
      } catch (err) { toast(err.message, 'error'); }
    };
  }
});

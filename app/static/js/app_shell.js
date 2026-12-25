/* Shared App Shell: Mobile sidebar, notifications bell, profile dropdown & password modal */
window.CaliboShell = (() => {
  const { get, post, put, esc, initials, formatDateTime, openModal, closeModal, toast } = window.CaliboAPI;

  let currentUser = null;

  function init({ onSectionChange } = {}) {
    const sidebar = document.getElementById('sidebar');
    const backdrop = document.getElementById('sidebarBackdrop');
    const menuBtn = document.getElementById('mobileMenuBtn');

    if (menuBtn && sidebar && backdrop) {
      menuBtn.addEventListener('click', () => {
        sidebar.classList.toggle('open');
        backdrop.classList.toggle('open');
      });
      backdrop.addEventListener('click', () => {
        sidebar.classList.remove('open');
        backdrop.classList.remove('open');
      });
    }

    // Sidebar navigation buttons
    document.querySelectorAll('.nav-item[data-section]').forEach(btn => {
      btn.addEventListener('click', () => {
        const sec = btn.dataset.section;
        activateSection(sec, onSectionChange);
        if (sidebar) sidebar.classList.remove('open');
        if (backdrop) backdrop.classList.remove('open');
      });
    });

    // Dropdown toggles
    const notifBtn = document.getElementById('notifBtn');
    const notifPanel = document.getElementById('notifPanel');
    const userBtn = document.getElementById('userChipBtn');
    const userPanel = document.getElementById('userDropdown');

    if (notifBtn && notifPanel) {
      notifBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        if (userPanel) userPanel.classList.remove('open');
        notifPanel.classList.toggle('open');
        if (notifPanel.classList.contains('open')) loadNotifications();
      });
    }
    if (userBtn && userPanel) {
      userBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        if (notifPanel) notifPanel.classList.remove('open');
        userPanel.classList.toggle('open');
      });
    }
    document.addEventListener('click', () => {
      if (notifPanel) notifPanel.classList.remove('open');
      if (userPanel) userPanel.classList.remove('open');
    });
    if (notifPanel) notifPanel.addEventListener('click', e => e.stopPropagation());
    if (userPanel) userPanel.addEventListener('click', e => e.stopPropagation());

    // Mark all read
    const readAllBtn = document.getElementById('markAllReadBtn');
    if (readAllBtn) {
      readAllBtn.addEventListener('click', async () => {
        await post('/api/notifications/read-all');
        loadNotifications();
      });
    }

    // Logout buttons
    document.querySelectorAll('[data-action="logout"]').forEach(btn => {
      btn.addEventListener('click', async () => {
        try {
          const res = await post('/api/auth/logout');
          window.location.href = res.redirect_url || '/login';
        } catch (err) {
          toast(err.message, 'error');
        }
      });
    });

    // Change password quick action
    document.querySelectorAll('[data-action="change-password"]').forEach(btn => {
      btn.addEventListener('click', () => {
        if (userPanel) userPanel.classList.remove('open');
        openChangePasswordModal();
      });
    });

    // Load user info & notifications
    loadCurrentUser();
    loadNotifications();

    // Activate hash route or default dashboard
    const initialHash = window.location.hash.replace('#', '');
    if (initialHash && document.getElementById(`sec-${initialHash}`)) {
      activateSection(initialHash, onSectionChange);
    } else {
      activateSection('dashboard', onSectionChange);
    }
  }

  function activateSection(sec, cb) {
    document.querySelectorAll('.view-section').forEach(el => el.classList.remove('active'));
    document.querySelectorAll('.nav-item[data-section]').forEach(el => el.classList.remove('active'));
    const target = document.getElementById(`sec-${sec}`);
    const navBtn = document.querySelector(`.nav-item[data-section="${sec}"]`);
    if (target) target.classList.add('active');
    if (navBtn) {
      navBtn.classList.add('active');
      const titleEl = document.getElementById('topbarTitle');
      const subEl = document.getElementById('topbarSubtitle');
      if (titleEl && navBtn.dataset.title) titleEl.textContent = navBtn.dataset.title;
      if (subEl && navBtn.dataset.subtitle) subEl.textContent = navBtn.dataset.subtitle;
    }
    window.history.replaceState(null, '', `#${sec}`);
    if (cb) cb(sec);
  }

  async function loadCurrentUser() {
    try {
      const data = await get('/api/auth/me');
      currentUser = data.user;
      const av = document.getElementById('topbarAvatar');
      const nm = document.getElementById('topbarUserName');
      const mt = document.getElementById('topbarUserMeta');
      if (av) av.textContent = initials(currentUser.full_name);
      if (nm) nm.textContent = currentUser.full_name;
      if (mt) mt.textContent = currentUser.email;
    } catch {
      /* handled by API wrapper */
    }
  }

  async function loadNotifications() {
    try {
      const data = await get('/api/notifications?limit=15');
      const badge = document.getElementById('notifCountBadge');
      const list = document.getElementById('notifList');
      if (badge) {
        if (data.unread_count > 0) {
          badge.textContent = data.unread_count > 99 ? '99+' : String(data.unread_count);
          badge.style.display = 'flex';
        } else {
          badge.style.display = 'none';
        }
      }
      if (list) {
        if (!data.notifications.length) {
          list.innerHTML = '<div class="empty-state">No notifications yet.</div>';
          return;
        }
        list.innerHTML = data.notifications.map(n => `
          <div class="notif-item ${n.is_read ? '' : 'unread'}" data-nid="${n.id}" data-link="${esc(n.link)}">
            <div class="notif-item-title">${esc(n.title)}</div>
            <div class="notif-item-msg">${esc(n.message)}</div>
            <div class="notif-item-time">${esc(formatDateTime(n.created_at))}</div>
          </div>
        `).join('');
        list.querySelectorAll('.notif-item').forEach(el => {
          el.addEventListener('click', async () => {
            await post(`/api/notifications/${el.dataset.nid}/read`);
            loadNotifications();
            if (el.dataset.link && el.dataset.link.includes('#')) {
              const sec = el.dataset.link.split('#')[1];
              const btn = document.querySelector(`.nav-item[data-section="${sec}"]`);
              if (btn) btn.click();
            }
          });
        });
      }
    } catch { /* ignore */ }
  }

  function openChangePasswordModal() {
    const m = openModal({
      title: 'Change Password',
      bodyHtml: `
        <form id="chgPwdForm" class="form-grid">
          <div class="form-group full">
            <label>Current Password</label>
            <input type="password" name="current_password" class="form-control" required>
          </div>
          <div class="form-group full">
            <label>New Password (min 8 chars)</label>
            <input type="password" name="new_password" class="form-control" minlength="8" required>
          </div>
          <div class="form-group full">
            <label>Confirm New Password</label>
            <input type="password" name="confirm_password" class="form-control" minlength="8" required>
          </div>
        </form>
      `,
      footerHtml: `
        <button type="button" class="btn btn-secondary" id="pwdCancelBtn">Cancel</button>
        <button type="button" class="btn btn-primary" id="pwdSaveBtn">Update Password</button>
      `,
    });
    m.querySelector('#pwdCancelBtn').onclick = closeModal;
    m.querySelector('#pwdSaveBtn').onclick = async () => {
      const form = m.querySelector('#chgPwdForm');
      if (!form.reportValidity()) return;
      const fd = Object.fromEntries(new FormData(form).entries());
      try {
        await post('/api/auth/change-password', fd);
        toast('Password updated successfully!');
        closeModal();
      } catch (err) {
        toast(err.message, 'error');
      }
    };
  }

  async function renderProfileSection(containerId) {
    const el = document.getElementById(containerId);
    if (!el) return;
    try {
      const { profile } = await get('/api/profile');
      const extra = profile.profile || {};
      let roleMetaHtml = '';
      if (profile.role === 'trainer') {
        const batches = (extra.assigned_batches || []).map(b => `<span class="badge badge-purple">${esc(b.batch_name)}</span>`).join(' ');
        roleMetaHtml = `
          <div class="form-group"><label>Trainer ID</label><input class="form-control" value="${esc(extra.trainer_code)}" disabled></div>
          <div class="form-group"><label>Specialization</label><input name="specialization" class="form-control" value="${esc(extra.specialization)}"></div>
          <div class="form-group full"><label>Assigned Batches</label><div style="display:flex;gap:6px;flex-wrap:wrap;padding-top:4px">${batches || '<span class="form-hint">None assigned yet</span>'}</div></div>
        `;
      } else if (profile.role === 'learner') {
        roleMetaHtml = `
          <div class="form-group"><label>Learner ID</label><input class="form-control" value="${esc(extra.learner_code)}" disabled></div>
          <div class="form-group"><label>Current Batch</label><input class="form-control" value="${esc(extra.current_batch_name || 'Not assigned')}" disabled></div>
          <div class="form-group"><label>Course</label><input class="form-control" value="${esc(extra.course_name || '—')}" disabled></div>
          <div class="form-group"><label>Joining Date</label><input class="form-control" value="${esc(extra.joining_date || '—')}" disabled></div>
        `;
      }

      el.innerHTML = `
        <div class="dash-grid-equal">
          <div class="card">
            <div class="card-header">
              <div><h3 class="card-title">My Profile</h3><p class="card-subtitle">Manage your account information</p></div>
              <span class="badge badge-purple">${esc(profile.role.toUpperCase())}</span>
            </div>
            <form id="profileUpdateForm" class="form-grid">
              <div class="form-group"><label>Full Name</label><input name="full_name" class="form-control" value="${esc(profile.full_name)}" required></div>
              <div class="form-group"><label>Email</label><input class="form-control" value="${esc(profile.email)}" disabled></div>
              <div class="form-group"><label>Username</label><input class="form-control" value="${esc(profile.username)}" disabled></div>
              <div class="form-group"><label>Mobile Number</label><input name="phone" class="form-control" value="${esc(profile.phone)}"></div>
              ${roleMetaHtml}
              <div class="form-group full" style="margin-top:6px">
                <button type="submit" class="btn btn-primary">Save Profile Changes</button>
              </div>
            </form>
          </div>
          <div class="card">
            <div class="card-header"><div><h3 class="card-title">Security & Password</h3><p class="card-subtitle">Keep your Calibo AI Academy account secure</p></div></div>
            <form id="inlinePwdForm" class="form-grid">
              <div class="form-group full"><label>Current Password</label><input type="password" name="current_password" class="form-control" required></div>
              <div class="form-group full"><label>New Password (min 8 chars)</label><input type="password" name="new_password" class="form-control" minlength="8" required></div>
              <div class="form-group full"><label>Confirm New Password</label><input type="password" name="confirm_password" class="form-control" minlength="8" required></div>
              <div class="form-group full" style="margin-top:6px">
                <button type="submit" class="btn btn-secondary">Change Password</button>
              </div>
            </form>
          </div>
        </div>
      `;

      el.querySelector('#profileUpdateForm').addEventListener('submit', async (e) => {
        e.preventDefault();
        const fd = Object.fromEntries(new FormData(e.target).entries());
        try {
          await put('/api/profile', fd);
          toast('Profile updated successfully.');
          loadCurrentUser();
        } catch (err) { toast(err.message, 'error'); }
      });

      el.querySelector('#inlinePwdForm').addEventListener('submit', async (e) => {
        e.preventDefault();
        const fd = Object.fromEntries(new FormData(e.target).entries());
        try {
          await post('/api/auth/change-password', fd);
          e.target.reset();
          toast('Password changed successfully.');
        } catch (err) { toast(err.message, 'error'); }
      });
    } catch (err) {
      el.innerHTML = `<div class="banner danger">${esc(err.message)}</div>`;
    }
  }

  return { init, activateSection, loadNotifications, renderProfileSection, getUser: () => currentUser };
})();

/* Shared API client, CSRF handling, XSS escaping, modals, confirmations & toasts */
window.CaliboAPI = (() => {
  function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute('content') : '';
  }

  function setCsrfToken(token) {
    if (!token) return;
    let meta = document.querySelector('meta[name="csrf-token"]');
    if (!meta) {
      meta = document.createElement('meta');
      meta.setAttribute('name', 'csrf-token');
      document.head.appendChild(meta);
    }
    meta.setAttribute('content', token);
  }

  function esc(str) {
    if (str === null || str === undefined) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function initials(name) {
    if (!name) return 'U';
    return name.trim().split(/\s+/).slice(0, 2).map(p => p[0].toUpperCase()).join('');
  }

  function formatDate(iso) {
    if (!iso) return '—';
    const parts = iso.split('T')[0].split('-');
    if (parts.length !== 3) return iso;
    const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
    const m = parseInt(parts[1], 10) - 1;
    return `${months[m] || parts[1]} ${parseInt(parts[2], 10)}, ${parts[0]}`;
  }

  function formatDateTime(iso) {
    if (!iso) return '—';
    const d = new Date(iso.endsWith('Z') ? iso : iso + 'Z');
    if (isNaN(d.getTime())) return iso;
    return d.toLocaleString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
  }

  function statusBadge(status) {
    const s = (status || 'unmarked').toLowerCase();
    const label = s === 'on_leave' ? 'Approved Leave'
      : s === 'unmarked' ? 'Not Marked'
      : s.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase());
    return `<span class="badge badge-${esc(s)}">${esc(label)}</span>`;
  }

  async function request(url, options = {}) {
    const method = (options.method || 'GET').toUpperCase();
    const headers = Object.assign({}, options.headers || {});
    if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
      headers['X-CSRF-Token'] = getCsrfToken();
    }
    let body = options.body;
    if (body && !(body instanceof FormData) && typeof body === 'object') {
      headers['Content-Type'] = 'application/json';
      body = JSON.stringify(body);
    }

    const res = await fetch(url, {
      method,
      headers,
      body,
      credentials: 'same-origin',
    });

    const contentType = res.headers.get('content-type') || '';
    const data = contentType.includes('application/json') ? await res.json() : await res.text();

    if (!res.ok) {
      if (res.status === 401 && !url.includes('/api/auth/login')) {
        window.location.href = '/login';
      }
      const msg = (data && data.error) ? data.error : `Request failed (${res.status})`;
      const err = new Error(msg);
      err.status = res.status;
      err.data = data;
      throw err;
    }
    if (data && data.csrf_token) setCsrfToken(data.csrf_token);
    return data;
  }

  function toast(message, type = 'success') {
    let container = document.getElementById('toastContainer');
    if (!container) {
      container = document.createElement('div');
      container.id = 'toastContainer';
      container.className = 'toast-container';
      document.body.appendChild(container);
    }
    const el = document.createElement('div');
    el.className = `toast ${type}`;
    el.innerHTML = `<span>${esc(message)}</span>`;
    container.appendChild(el);
    setTimeout(() => {
      el.style.opacity = '0';
      el.style.transition = 'opacity 0.25s ease';
      setTimeout(() => el.remove(), 260);
    }, 3400);
  }

  function openModal({ title, bodyHtml, footerHtml = '', size = '' }) {
    let backdrop = document.getElementById('globalModal');
    if (!backdrop) {
      backdrop = document.createElement('div');
      backdrop.id = 'globalModal';
      backdrop.className = 'modal-backdrop';
      document.body.appendChild(backdrop);
      backdrop.addEventListener('click', (e) => {
        if (e.target === backdrop) closeModal();
      });
    }
    backdrop.innerHTML = `
      <div class="modal ${esc(size)}" role="dialog" aria-modal="true">
        <div class="modal-header">
          <h3 class="modal-title">${esc(title)}</h3>
          <button type="button" class="modal-close" aria-label="Close">&times;</button>
        </div>
        <div class="modal-body">${bodyHtml}</div>
        ${footerHtml ? `<div class="modal-footer">${footerHtml}</div>` : ''}
      </div>
    `;
    backdrop.querySelector('.modal-close').addEventListener('click', closeModal);
    backdrop.classList.add('open');
    return backdrop;
  }

  function closeModal() {
    const backdrop = document.getElementById('globalModal');
    if (backdrop) backdrop.classList.remove('open');
  }

  function confirmDialog({ title = 'Confirm Action', message, confirmText = 'Confirm', danger = false }) {
    return new Promise((resolve) => {
      const m = openModal({
        title,
        bodyHtml: `<p style="margin:0;color:var(--text-secondary)">${esc(message)}</p>`,
        footerHtml: `
          <button type="button" class="btn btn-secondary" data-act="cancel">Cancel</button>
          <button type="button" class="btn ${danger ? 'btn-danger' : 'btn-primary'}" data-act="ok">${esc(confirmText)}</button>
        `,
      });
      m.querySelector('[data-act="cancel"]').onclick = () => { closeModal(); resolve(false); };
      m.querySelector('[data-act="ok"]').onclick = () => { closeModal(); resolve(true); };
    });
  }

  function todayIso() {
    const now = new Date();
    const y = now.getFullYear();
    const m = String(now.getMonth() + 1).padStart(2, '0');
    const d = String(now.getDate()).padStart(2, '0');
    return `${y}-${m}-${d}`;
  }

  return {
    request,
    get: (url) => request(url, { method: 'GET' }),
    post: (url, body) => request(url, { method: 'POST', body }),
    put: (url, body) => request(url, { method: 'PUT', body }),
    patch: (url, body) => request(url, { method: 'PATCH', body }),
    del: (url) => request(url, { method: 'DELETE' }),
    esc,
    initials,
    formatDate,
    formatDateTime,
    statusBadge,
    toast,
    openModal,
    closeModal,
    confirmDialog,
    todayIso,
    setCsrfToken,
  };
})();

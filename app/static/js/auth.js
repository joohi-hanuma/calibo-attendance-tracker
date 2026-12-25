/* Login & Forgot/Reset Password Interactions */
document.addEventListener('DOMContentLoaded', () => {
  const { post, esc, toast } = window.CaliboAPI;

  // Toggle password visibility
  document.querySelectorAll('[data-toggle-password]').forEach(btn => {
    btn.addEventListener('click', () => {
      const target = document.getElementById(btn.dataset.togglePassword);
      if (!target) return;
      target.type = target.type === 'password' ? 'text' : 'password';
    });
  });

  // Login form
  const loginForm = document.getElementById('loginForm');
  if (loginForm) {
    const errBox = document.getElementById('authError');
    loginForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      errBox.style.display = 'none';
      const btn = loginForm.querySelector('button[type="submit"]');
      btn.disabled = true;
      btn.textContent = 'Signing in...';
      try {
        const res = await post('/api/auth/login', {
          identifier: document.getElementById('identifier').value.trim(),
          password: document.getElementById('password').value,
          remember: Boolean(document.getElementById('rememberMe')?.checked),
        });
        toast('Welcome back, ' + res.user.full_name + '!');
        window.location.href = res.redirect_url || '/';
      } catch (err) {
        errBox.textContent = err.message;
        errBox.style.display = 'block';
        btn.disabled = false;
        btn.textContent = 'Sign In';
      }
    });

    // Safe demo role email quick-fill pills (no passwords embedded in HTML)
    document.querySelectorAll('.demo-pill[data-email]').forEach(pill => {
      pill.addEventListener('click', () => {
        document.getElementById('identifier').value = pill.dataset.email;
        document.getElementById('password').focus();
        errBox.style.display = 'none';
        toast(`Filled ${pill.dataset.role} email — enter your password to sign in.`, 'info');
      });
    });
  }

  // Forgot password form
  const forgotForm = document.getElementById('forgotForm');
  if (forgotForm) {
    const msgBox = document.getElementById('forgotMessage');
    forgotForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      msgBox.innerHTML = '';
      try {
        const res = await post('/api/auth/forgot-password', {
          email: document.getElementById('forgotEmail').value.trim(),
        });
        let html = `<div class="banner success">${esc(res.message)}</div>`;
        if (res.demo_reset_url) {
          html += `<div class="banner info"><div><strong>${esc(res.demo_note)}</strong><br><a href="${esc(res.demo_reset_url)}">Open Password Reset Link &rarr;</a></div></div>`;
        }
        msgBox.innerHTML = html;
      } catch (err) {
        msgBox.innerHTML = `<div class="banner danger">${esc(err.message)}</div>`;
      }
    });
  }

  // Reset password form
  const resetForm = document.getElementById('resetForm');
  if (resetForm) {
    const msgBox = document.getElementById('resetMessage');
    const params = new URLSearchParams(window.location.search);
    const tokenInput = document.getElementById('resetToken');
    if (tokenInput && params.get('token')) tokenInput.value = params.get('token');

    resetForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      msgBox.innerHTML = '';
      try {
        const res = await post('/api/auth/reset-password', {
          token: tokenInput.value.trim(),
          new_password: document.getElementById('newPassword').value,
          confirm_password: document.getElementById('confirmPassword').value,
        });
        msgBox.innerHTML = `<div class="banner success">${esc(res.message)} <a href="/login">Go to Sign In &rarr;</a></div>`;
        resetForm.reset();
      } catch (err) {
        msgBox.innerHTML = `<div class="banner danger">${esc(err.message)}</div>`;
      }
    });
  }
});

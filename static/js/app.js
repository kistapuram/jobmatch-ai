// Global application script
document.addEventListener('DOMContentLoaded', () => {
    // Auto dismiss success and info messages; keep warnings and errors until closed
    document.querySelectorAll('.flash-success, .flash-info').forEach(alert => {
        setTimeout(() => {
            alert.style.opacity = '0';
            alert.style.transition = 'opacity 0.5s ease';
            setTimeout(() => alert.remove(), 500);
        }, 6000);
    });

    // Mobile menu
    const toggle = document.querySelector('.nav-toggle');
    const menu = document.getElementById('nav-menu');
    if (toggle && menu) {
        toggle.addEventListener('click', () => {
            const open = menu.classList.toggle('is-open');
            toggle.setAttribute('aria-expanded', String(open));
        });
    }

    // Close the account menu on outside click or Escape
    const userMenu = document.querySelector('.user-menu');
    if (userMenu) {
        document.addEventListener('click', e => {
            if (!userMenu.contains(e.target)) userMenu.open = false;
        });
        document.addEventListener('keydown', e => {
            if (e.key === 'Escape') userMenu.open = false;
        });
    }

    // Show / hide password
    document.querySelectorAll('[data-toggle-password]').forEach(button => {
        button.addEventListener('click', () => {
            const input = document.getElementById(button.dataset.togglePassword);
            const show = input.type === 'password';
            input.type = show ? 'text' : 'password';
            button.textContent = show ? 'Hide' : 'Show';
        });
    });

    // Prevent double submits and show progress on slow forms
    document.querySelectorAll('form[data-loading]').forEach(form => {
        form.addEventListener('submit', e => {
            if (e.defaultPrevented) return;
            const button = form.querySelector('[type="submit"]');
            if (!button) return;
            button.dataset.label = button.textContent;
            button.disabled = true;
            button.textContent = form.dataset.loading;
        });
    });
});

// Restore buttons when the browser returns to a cached page
window.addEventListener('pageshow', () => {
    document.querySelectorAll('button[data-label]').forEach(button => {
        button.disabled = false;
        button.textContent = button.dataset.label;
    });
});

function showToast(message) {
    let toast = document.querySelector('.toast');
    if (!toast) {
        toast = document.createElement('div');
        toast.className = 'toast';
        toast.setAttribute('role', 'status');
        document.body.appendChild(toast);
    }
    toast.textContent = message;
    toast.classList.add('is-visible');
    clearTimeout(showToast.timer);
    showToast.timer = setTimeout(() => toast.classList.remove('is-visible'), 2600);
}

// Helper AJAX function for bookmark toggling
async function toggleSaveJob(jobId, btnElement) {
    btnElement.disabled = true;
    try {
        const response = await fetch(`/saved-jobs/toggle/${jobId}`, {
            method: 'POST',
            headers: {
                'X-Requested-With': 'XMLHttpRequest',
                'Content-Type': 'application/json'
            }
        });

        // Signed-out visitors are redirected to the login page
        if (response.status === 401 || response.redirected) {
            window.location.href = '/auth/login';
            return;
        }
        if (!response.ok) throw new Error(`Request failed: ${response.status}`);

        const data = await response.json();
        btnElement.classList.toggle('saved', data.saved);
        btnElement.setAttribute('aria-pressed', String(data.saved));
        btnElement.textContent = data.saved ? 'Saved' : 'Save';
        showToast(data.message);
    } catch (err) {
        console.error('Error toggling job bookmark:', err);
        showToast('Could not update saved jobs. Please try again.');
    } finally {
        btnElement.disabled = false;
    }
}

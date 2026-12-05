import { t } from '../core/i18n.js';
import { csrfToken } from '../core/http.js';
import { showToast } from '../core/toast.js';

// Global HTMX config
document.body.addEventListener('htmx:configRequest', (evt) => {
    evt.detail.headers['X-Requested-With'] = 'XMLHttpRequest';
    evt.detail.headers['X-CSRF-Token'] = csrfToken();
});

// Show loading indicator
document.body.addEventListener('htmx:beforeRequest', (evt) => {
    if (!evt.detail.target.classList.contains('no-indicator')) {
        document.body.classList.add('htmx-loading');
        const btn = evt.detail.target.closest('button, a');
        if (btn && !btn.disabled) {
            btn.dataset.originalText = btn.innerHTML;
            btn.disabled = true;
            btn.classList.add('opacity-50', 'cursor-wait');
        }
    }
});

document.body.addEventListener('htmx:afterRequest', (evt) => {
    document.body.classList.remove('htmx-loading');
    const btn = evt.detail.target.closest('button, a');
    if (btn && btn.dataset.originalText) {
        btn.innerHTML = btn.dataset.originalText;
        btn.disabled = false;
        btn.classList.remove('opacity-50', 'cursor-wait');
        delete btn.dataset.originalText;
    }
});

// Global error handling
document.body.addEventListener('htmx:responseError', (evt) => {
    if (evt.detail.xhr.status >= 400) {
        try {
            const response = JSON.parse(evt.detail.xhr.responseText);
            const message = response.error?.message || response.detail || t("Wystąpił błąd");
            showToast(message, 'error');
        } catch (e) {
            showToast('Wystąpił błąd: ' + evt.detail.xhr.statusText, 'error');
        }
    }
});

// Global success handling
document.body.addEventListener('htmx:afterRequest', (evt) => {
    if (evt.detail.xhr.status >= 200 && evt.detail.xhr.status < 300) {
        try {
            const response = JSON.parse(evt.detail.xhr.responseText);
            if (response.message) {
                showToast(response.message, 'success');
            }
        } catch (e) {}
    }
});

// Modal handling - close on outside click
document.body.addEventListener('click', (evt) => {
    if (evt.target.id === 'modal-container') {
        const container = document.getElementById('modal-container');
        if (container) container.innerHTML = '';
    }
});

// Modal focus management
document.body.addEventListener('htmx:afterSwap', (evt) => {
    if (evt.detail.target.id === 'modal-container') {
        const firstInput = evt.detail.target.querySelector('input:not([type="hidden"]), select, textarea');
        if (firstInput) firstInput.focus();

        // Add escape key handler
        const modal = evt.detail.target.querySelector('.modal-overlay, [role="dialog"]');
        if (modal) {
            const handleEscape = (e) => {
                if (e.key === 'Escape') {
                    const container = document.getElementById('modal-container');
                    if (container) container.innerHTML = '';
                    document.removeEventListener('keydown', handleEscape);
                }
            };
            document.addEventListener('keydown', handleEscape);
        }
    }
});


document.addEventListener('click', event => {
    if (!event.target.closest('[data-action="close-modal"]')) return;
    const container = document.getElementById('modal-container');
    if (container) container.innerHTML = '';
});

function removeAlertStat() {
    document.querySelectorAll('#stat-alerts').forEach(element => element.closest('.bg-white')?.remove());
}

document.addEventListener('DOMContentLoaded', removeAlertStat);
document.body.addEventListener('htmx:afterSwap', removeAlertStat);

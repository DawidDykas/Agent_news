import { t } from '../core/i18n.js';
import { csrfToken } from '../core/http.js';
import { showToast } from '../core/toast.js';

// Global HTMX config
document.body.addEventListener('htmx:configRequest', (evt) => {
    evt.detail.headers['X-Requested-With'] = 'XMLHttpRequest';
    evt.detail.headers['X-CSRF-Token'] = csrfToken();
});

function requestButton(evt) {
    const elt = evt.detail.elt;
    if (!elt) return null;
    if (elt.matches?.('button, a')) return elt;
    return elt.querySelector?.('button[type="submit"], button') || null;
}

function startRequest(evt) {
    const target = evt.detail.target;
    if (!target || target.classList.contains('no-indicator')) return;
    document.body.classList.add('htmx-loading');
    target.setAttribute('aria-busy', 'true');
    const button = requestButton(evt);
    if (button && evt.detail.target?.id === 'modal-container') {
        modalReturnFocus = button;
    }
    if (button && !button.disabled) {
        button.dataset.originalText = button.innerHTML;
        button.disabled = true;
        button.classList.add('opacity-50', 'cursor-wait');
    }
}

function finishRequest(evt) {
    document.body.classList.remove('htmx-loading');
    evt.detail.target?.removeAttribute('aria-busy');
    const button = requestButton(evt);
    if (button?.dataset.originalText) {
        button.innerHTML = button.dataset.originalText;
        button.disabled = false;
        button.classList.remove('opacity-50', 'cursor-wait');
        delete button.dataset.originalText;
    }
}

document.body.addEventListener('htmx:beforeRequest', startRequest);

document.body.addEventListener('htmx:afterRequest', evt => {
    finishRequest(evt);
    if (evt.detail.xhr.status >= 200 && evt.detail.xhr.status < 300) {
        try {
            const response = JSON.parse(evt.detail.xhr.responseText);
            if (response.message) showToast(response.message, 'success');
        } catch (error) {
            // Non-JSON responses are rendered by HTMX, nothing to announce.
        }
    }
});

document.body.addEventListener('htmx:responseError', evt => {
    try {
        const response = JSON.parse(evt.detail.xhr.responseText);
        const message = response.error?.message || response.detail || t("Wystąpił błąd");
        showToast(message, 'error');
    } catch (error) {
        showToast(t("Wystąpił błąd") + ': ' + evt.detail.xhr.statusText, 'error');
    }
});

document.body.addEventListener('htmx:sendError', evt => {
    finishRequest(evt);
    showToast(t("Błąd połączenia. Sprawdź sieć i spróbuj ponownie."), 'error');
});

document.body.addEventListener('htmx:timeout', evt => {
    finishRequest(evt);
    showToast(t("Przekroczono czas oczekiwania na odpowiedź."), 'error');
});

let modalReturnFocus = null;

function focusableElements(container) {
    return [...container.querySelectorAll(
        'a[href], button:not([disabled]), input:not([type="hidden"]):not([disabled]), select, textarea, [tabindex]:not([tabindex="-1"])',
    )].filter(element => element.offsetParent !== null);
}

function closeModal() {
    const container = document.getElementById('modal-container');
    if (!container) return;
    if (container.modalTrap) document.removeEventListener('keydown', container.modalTrap);
    delete container.modalTrap;
    container.innerHTML = '';
    modalReturnFocus?.focus?.();
    modalReturnFocus = null;
}

function openModal(container) {
    if (!modalReturnFocus) modalReturnFocus = document.activeElement;
    const focusable = focusableElements(container);
    (focusable[0] || container).focus();

    container.modalTrap = event => {
        if (event.key === 'Escape') {
            event.preventDefault();
            closeModal();
            return;
        }
        if (event.key !== 'Tab') return;
        const items = focusableElements(container);
        if (!items.length) return;
        const first = items[0];
        const last = items[items.length - 1];
        if (event.shiftKey && document.activeElement === first) {
            event.preventDefault();
            last.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
            event.preventDefault();
            first.focus();
        }
    };
    document.addEventListener('keydown', container.modalTrap);
}

document.body.addEventListener('htmx:afterSwap', evt => {
    if (evt.detail.target.id === 'modal-container') openModal(evt.detail.target);
});

document.body.addEventListener('click', evt => {
    if (evt.target.id === 'modal-container') closeModal();
});

document.addEventListener('click', evt => {
    if (evt.target.closest('[data-action="close-modal"]')) closeModal();
});

function removeAlertStat() {
    document.querySelectorAll('#stat-alerts').forEach(element => element.closest('.bg-white')?.remove());
}

document.addEventListener('DOMContentLoaded', removeAlertStat);
document.body.addEventListener('htmx:afterSwap', removeAlertStat);

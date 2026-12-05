import { applyUiLanguage, observeUiLanguageChanges, setUiLanguage, translateDocumentTitle } from '../core/i18n.js';
import { csrfHeaders } from '../core/http.js';
import { showToast } from '../core/toast.js';

document.addEventListener('change', async event => {
    if (event.target.id !== 'ui-language') return;
    setUiLanguage(event.target.value);
    try {
        const response = await fetch('/settings/language', {
            method: 'POST',
            headers: csrfHeaders(),
        });
        if (!response.ok) throw new Error('Nie udało się zapisać języka');
        showToast(
            event.target.value === 'pl'
                ? 'Język zapisany'
                : event.target.value === 'zh' ? '语言已保存' : 'Language saved',
            'success',
        );
        window.location.reload();
    } catch (error) {
        showToast(error.message, 'error');
    }
});
document.addEventListener('DOMContentLoaded', () => {
    setUiLanguage(document.getElementById('ui-language')?.value || document.documentElement.lang || 'en');
    observeUiLanguageChanges();
    document.querySelectorAll('#stat-alerts').forEach(element => element.closest('.bg-white')?.remove());
});
document.body.addEventListener('htmx:afterSwap', () => {
    applyUiLanguage(document.getElementById('ui-language')?.value || 'en');
    document.querySelectorAll('#stat-alerts').forEach(element => element.closest('.bg-white')?.remove());
});
document.body.addEventListener('htmx:afterSettle', translateDocumentTitle);

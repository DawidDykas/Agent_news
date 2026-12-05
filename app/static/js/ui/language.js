// Language switching. The server renders every page in the active language,
// so a change stores the cookie and reloads.
import { csrfHeaders } from '../core/http.js';
import { t } from '../core/i18n.js';
import { showToast } from '../core/toast.js';

document.addEventListener('change', async event => {
    if (event.target.id !== 'ui-language') return;
    const language = ['en', 'pl', 'zh'].includes(event.target.value) ? event.target.value : 'en';
    document.cookie = `agent-news-language=${language}; path=/; max-age=31536000; SameSite=Lax`;
    try {
        const response = await fetch('/settings/language', {
            method: 'POST',
            headers: csrfHeaders(),
        });
        if (!response.ok) throw new Error(t('Nie udało się zapisać języka'));
        window.location.reload();
    } catch (error) {
        showToast(error.message, 'error');
    }
});

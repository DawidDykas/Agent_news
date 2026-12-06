import { t } from '../core/i18n.js';
import { showToast } from '../core/toast.js';
    async function processFeedArticle(articleId, button) {
        const original = button.textContent.trim();
        button.disabled = true;
        button.textContent = t("Kolejka...");
        try {
            const response = await fetch(`/api/v1/ai/process/${articleId}?force=true`, {method: 'POST'});
            const data = await response.json();
            if (!response.ok) throw new Error(data.detail || t("Nie można rozpocząć przetwarzania"));
            let status = 'PENDING';
            while (['PENDING', 'STARTED', 'RETRY'].includes(status)) {
                const taskResponse = await fetch(`/api/v1/ai/task/${data.task_id}`);
                const task = await taskResponse.json();
                status = task.status;
                button.textContent = status === 'STARTED' ? t("Przetwarzanie...") : t("W kolejce...");
                if (status === 'SUCCESS') {
                    button.textContent = t("Gotowe");
                    setTimeout(() => window.location.reload(), 500);
                    return;
                }
                if (status === 'FAILURE') throw new Error(task.traceback || t("Przetwarzanie zakończone błędem"));
                await new Promise(resolve => setTimeout(resolve, 1000));
            }
        } catch (error) {
            button.textContent = error.message;
            setTimeout(() => {
                button.textContent = original;
                button.disabled = false;
            }, 5000);
        }
    }


async function regenerateFeedSummary(articleId, button) {
    button.disabled = true;
    try {
        const response = await fetch(`/api/v1/ai/regenerate-summary/${articleId}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: '{}',
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || t("Nie można zlecić regeneracji"));
        let status = 'PENDING';
        while (['PENDING', 'STARTED', 'RETRY'].includes(status)) {
            await new Promise(resolve => setTimeout(resolve, 1000));
            const taskResponse = await fetch(`/api/v1/ai/task/${data.task_id}`);
            const task = await taskResponse.json();
            status = task.status;
            if (status === 'FAILURE') throw new Error(task.traceback || t("Regeneracja zakończona błędem"));
        }
        if (status !== 'SUCCESS') throw new Error(t("Regeneracja zakończyła się nieznanym stanem"));
        showToast(t("Gotowe"), 'success');
        setTimeout(() => window.location.reload(), 500);
    } catch (error) {
        showToast(error.message, 'error');
        button.disabled = false;
    }
}

document.addEventListener('click', event => {
    const trigger = event.target.closest('[data-action="process-feed-article"], [data-action="regenerate-summary"]');
    if (!trigger) return;
    if (trigger.dataset.action === 'process-feed-article') {
        void processFeedArticle(trigger.dataset.articleId, trigger);
    } else if (trigger.dataset.action === 'regenerate-summary') {
        void regenerateFeedSummary(trigger.dataset.articleId, trigger);
    }
});

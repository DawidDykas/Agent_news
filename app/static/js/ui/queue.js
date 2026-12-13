import { t } from '../core/i18n.js';
let queueStatusTimer;
let lastKnownCount = null;
function queueStatusText(data) {
    let text = t('Pozostało w kolejce: {count}', { count: Number(data.remaining || 0) });
    if (Number(data.classifying || 0) > 0) {
        text += t(' · klasyfikacja: {count}', { count: Number(data.classifying) });
    }
    if (Number(data.excluded || 0) > 0) {
        text += t(' · poza preferencjami: {count}', { count: Number(data.excluded) });
    }
    return text;
}

export function startQueueStatusPolling() {
    const counter = document.getElementById('queue-remaining');
    if (!counter || queueStatusTimer) return;
    const update = async () => {
        try {
            const response = await fetch('/api/v1/ai/queue-status');
            if (!response.ok) throw new Error(t("Nie udało się pobrać stanu kolejki"));
            const data = await response.json();
            const count = Number(data.remaining || 0);
            counter.textContent = queueStatusText(data);
            // Rows are server-rendered; tell the table to refetch when the
            // queue drains so statuses change without a page reload.
            if (lastKnownCount !== null && lastKnownCount !== count) {
                document.body.dispatchEvent(new CustomEvent('queue:changed', {
                    detail: { remaining: count, previous: lastKnownCount },
                }));
            }
            lastKnownCount = count;
        } catch (error) {
            counter.textContent = t("Stan kolejki niedostępny");
        }
    };
    update();
    queueStatusTimer = setInterval(() => {
        if (document.getElementById('queue-remaining')) update();
        else {
            clearInterval(queueStatusTimer);
            queueStatusTimer = undefined;
        }
    }, 3000);
}

document.addEventListener('DOMContentLoaded', startQueueStatusPolling);
document.body.addEventListener('htmx:afterSwap', startQueueStatusPolling);

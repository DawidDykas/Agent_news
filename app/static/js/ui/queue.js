import { t } from '../core/i18n.js';
let queueStatusTimer;
function queueStatusText(count) {
    return t('Pozostało w kolejce: {count}', { count });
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
            counter.textContent = queueStatusText(count);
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

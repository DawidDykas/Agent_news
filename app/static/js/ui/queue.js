let queueStatusTimer;
function queueStatusText(count) {
    const language = document.documentElement.lang || 'en';
    if (language === 'pl') return `Pozostało w kolejce: ${count}`;
    if (language === 'zh') return `队列中剩余：${count}`;
    return `Remaining in queue: ${count}`;
}

export function startQueueStatusPolling() {
    const counter = document.getElementById('queue-remaining');
    if (!counter || queueStatusTimer) return;
    const update = async () => {
        try {
            const response = await fetch('/api/v1/ai/queue-status');
            if (!response.ok) throw new Error('Nie udało się pobrać stanu kolejki');
            const data = await response.json();
            const count = Number(data.remaining || 0);
            counter.textContent = queueStatusText(count);
        } catch (error) {
            const language = document.documentElement.lang || 'en';
            counter.textContent = language === 'pl'
                ? 'Stan kolejki niedostępny'
                : language === 'zh' ? '队列状态不可用' : 'Queue status unavailable';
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

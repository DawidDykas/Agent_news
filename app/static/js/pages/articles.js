import { html } from '../core/dom.js';

async function processArticle(articleId, button) {
    const original = button.innerHTML;
    button.disabled = true;
    button.innerHTML = '<span class="text-xs">Kolejka...</span>';
    try {
        const response = await fetch(`/api/v1/ai/process/${articleId}?force=true`, {method: 'POST'});
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || 'Nie można rozpocząć przetwarzania');
        let status = 'PENDING';
        while (['PENDING', 'STARTED', 'RETRY'].includes(status)) {
            const taskResponse = await fetch(`/api/v1/ai/task/${data.task_id}`);
            const task = await taskResponse.json();
            status = task.status;
            button.innerHTML = html`<span class="text-xs">${status === 'STARTED' ? 'Przetwarzanie...' : 'W kolejce...'}</span>`;
            if (status === 'SUCCESS') {
                button.innerHTML = '<span class="text-xs text-green-700">Gotowe</span>';
                setTimeout(() => window.location.reload(), 500);
                return;
            }
            if (status === 'FAILURE') throw new Error(task.traceback || 'Przetwarzanie zakończone błędem');
            await new Promise(resolve => setTimeout(resolve, 1000));
        }
    } catch (error) {
        button.innerHTML = '<span class="text-xs text-red-700">Nie przetworzono</span>';
        button.title = error.message;
        const message = document.createElement('div');
        message.className = 'fixed bottom-4 right-4 z-50 max-w-md rounded-lg bg-red-600 px-4 py-3 text-white shadow-lg';
        message.textContent = error.message;
        document.body.appendChild(message);
        setTimeout(() => message.remove(), 6000);
        setTimeout(() => { button.innerHTML = original; button.disabled = false; }, 4000);
    }
}

async function processBatch(button) {
    const status = document.getElementById('batch-process-status');
    const original = button.textContent.trim();
    button.disabled = true;
    button.textContent = 'Sprawdzanie...';
    status.textContent = '';
    try {
        const response = await fetch('/api/v1/ai/process-batch?limit=50', {method: 'POST'});
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || data.message || 'Nie można uruchomić przetwarzania batch');
        status.textContent = 'Przetwarzanie w kolejce...';
        button.textContent = 'Przetwarzanie...';
        let taskStatus = 'PENDING';
        while (['PENDING', 'STARTED', 'RETRY'].includes(taskStatus)) {
            const taskResponse = await fetch(`/api/v1/ai/task/${data.task_id}`);
            const task = await taskResponse.json();
            taskStatus = task.status;
            status.textContent = taskStatus === 'STARTED' ? 'Worker przetwarza artykuły...' : 'Artykuły są w kolejce...';
            if (taskStatus === 'SUCCESS') {
                status.textContent = `Zakończono: ${task.result?.articles_queued ?? 0} dodanych do kolejki.`;
                button.textContent = 'Gotowe';
                setTimeout(() => window.location.reload(), 1200);
                return;
            }
            if (taskStatus === 'FAILURE') throw new Error(task.traceback || 'Batch zakończył się błędem');
            await new Promise(resolve => setTimeout(resolve, 1000));
        }
    } catch (error) {
        status.className = 'text-sm text-red-600';
        status.textContent = error.message;
        button.textContent = original;
        button.disabled = false;
    }
}

async function processSelectedArticles() {
    const ids = [...document.querySelectorAll('.article-select:checked')].map(input => input.value);
    const button = document.getElementById('selected-process-button');
    const status = document.getElementById('batch-process-status');
    if (!ids.length) {
        status.className = 'text-sm text-red-600';
        status.textContent = 'Zaznacz co najmniej jeden artykuł.';
        return;
    }
    button.disabled = true;
    status.className = 'text-sm text-gray-600';
    status.textContent = `Dodawanie ${ids.length} artykułów do kolejki...`;
    try {
        const tasks = await Promise.all(ids.map(async id => {
            const response = await fetch(`/api/v1/ai/process/${id}?force=true`, {method: 'POST'});
            const data = await response.json();
            if (!response.ok) throw new Error(data.detail || 'Nie można przetworzyć artykułu');
            return data.task_id;
        }));
        const pending = new Set(tasks);
        while (pending.size) {
            await new Promise(resolve => setTimeout(resolve, 1000));
            await Promise.all([...pending].map(async taskId => {
                const response = await fetch(`/api/v1/ai/task/${taskId}`);
                const task = await response.json();
                if (task.status === 'FAILURE') throw new Error(task.traceback || 'Przetwarzanie zakończone błędem');
                if (task.status === 'SUCCESS') pending.delete(taskId);
            }));
            status.textContent = `Przetworzono ${tasks.length - pending.size} z ${tasks.length} artykułów...`;
        }
        status.className = 'text-sm text-green-600';
        status.textContent = `Zakończono przetwarzanie ${tasks.length} artykułów.`;
        setTimeout(() => window.location.reload(), 800);
    } catch (error) {
        status.className = 'text-sm text-red-600';
        status.textContent = error.message;
        button.disabled = false;
    }
}

function updateArticleSelectionState() {
    const selectAll = document.getElementById('select-all-articles');
    if (!selectAll) return;
    const checkboxes = [...document.querySelectorAll('#articles-list .article-select')];
    const selected = checkboxes.filter(checkbox => checkbox.checked).length;
    selectAll.checked = checkboxes.length > 0 && selected === checkboxes.length;
    selectAll.indeterminate = selected > 0 && selected < checkboxes.length;
}

document.addEventListener('change', event => {
    if (event.target.id === 'select-all-articles') {
        document.querySelectorAll('#articles-list .article-select').forEach(checkbox => {
            checkbox.checked = event.target.checked;
        });
        updateArticleSelectionState();
    } else if (event.target.classList.contains('article-select')) {
        updateArticleSelectionState();
    }
});

document.body.addEventListener('htmx:afterSwap', event => {
    if (event.detail.target?.id === 'articles-list') updateArticleSelectionState();
});

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', updateArticleSelectionState, { once: true });
} else {
    updateArticleSelectionState();
}

document.addEventListener('click', event => {
    const trigger = event.target.closest('[data-action]');
    if (!trigger) return;
    if (trigger.dataset.action === 'process-article') {
        void processArticle(trigger.dataset.articleId, trigger);
    } else if (trigger.dataset.action === 'process-batch') {
        void processBatch(trigger);
    } else if (trigger.dataset.action === 'process-selected') {
        void processSelectedArticles();
    }
});

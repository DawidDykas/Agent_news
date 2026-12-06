import { showToast } from '../core/toast.js';

    function updateWeight(categoryId, weight) {
        fetch(`/api/v1/preferences/${categoryId}`, {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ weight: parseFloat(weight) })
        }).then(response => {
            if (!response.ok) {
                showToast('Błąd aktualizacji wagi', 'error');
                return;
            }
            const card = document.querySelector(`[data-category-id="${categoryId}"]`)?.closest('.preference-card');
            const value = card?.querySelector('[data-weight-value]');
            if (value) value.textContent = parseFloat(weight).toFixed(1);
        }).catch(() => showToast('Błąd aktualizacji wagi', 'error'));
    }

document.addEventListener('change', event => {
    const trigger = event.target.closest('[data-action="update-weight"]');
    if (!trigger) return;
    void updateWeight(trigger.dataset.categoryId, trigger.value);
});

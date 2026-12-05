import { t } from '../core/i18n.js';
async function generatePageSummaries() {
  const period = document.getElementById('summary-period').value;
  const status = document.getElementById('summary-status');
  await regenerateSummary(period, null, status);
}

async function regenerateSummary(period, button, statusElement = null) {
  const status = statusElement || document.getElementById('summary-status');
  if (button) button.disabled = true;
  status.textContent = t("Generowanie...");
  try {
    const response = await fetch(`/api/v1/ai/category-summaries?period=${period}&force=true`, {method: 'POST'});
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || t("Nie udało się zlecić generowania"));
    if (!data.task_id) throw new Error(t("Serwer nie zwrócił identyfikatora zadania"));
    let taskStatus = 'PENDING';
    let taskData = null;
    const deadline = Date.now() + 15 * 60 * 1000;
    while (['PENDING', 'STARTED', 'RETRY'].includes(taskStatus) && Date.now() < deadline) {
      await new Promise(resolve => setTimeout(resolve, 1000));
      const taskResponse = await fetch(`/api/v1/ai/task/${data.task_id}`);
      taskData = await taskResponse.json();
      if (!taskResponse.ok) throw new Error(taskData.detail || t("Nie udało się sprawdzić zadania"));
      taskStatus = taskData.status;
      if (taskStatus === 'FAILURE') {
        throw new Error(taskData.traceback || t("Generowanie zakończone błędem"));
      }
    }
    if (['PENDING', 'STARTED', 'RETRY'].includes(taskStatus)) {
      throw new Error(t("Generowanie trwa zbyt długo. Sprawdź wynik ponownie za chwilę."));
    }
    if (taskStatus !== 'SUCCESS') throw new Error(t("Generowanie zakończyło się nieznanym stanem"));
    if (taskData?.result && taskData.result.status === 'skipped') {
      throw new Error(t("Generowanie zostało pominięte. Spróbuj ponownie za chwilę."));
    }
    status.className = 'text-sm text-green-600';
    status.textContent = t("Nowe podsumowanie wygenerowane");
    window.location.reload();
  } catch (error) {
    status.className = 'text-sm text-red-600';
    status.textContent = error.message;
    if (button) button.disabled = false;
  }
}

document.addEventListener('click', event => {
    const trigger = event.target.closest('[data-action]');
    if (!trigger) return;
    if (trigger.dataset.action === 'generate-page-summaries') {
        void generatePageSummaries();
    } else if (trigger.dataset.action === 'regenerate-summary') {
        void regenerateSummary(trigger.dataset.period, trigger);
    }
});

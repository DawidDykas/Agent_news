import { t } from '../core/i18n.js';
import { html } from '../core/dom.js';
import { csrfHeaders } from '../core/http.js';
import { showToast } from '../core/toast.js';

const bootstrap = JSON.parse(document.getElementById('settings-bootstrap')?.textContent || '{}');

    async function sendReport() {
        const recipient = document.getElementById('report-recipient').value;
        const period = document.getElementById('report-period').value;
        const result = document.getElementById('report-result');
        if (!recipient) return;
        result.textContent = t("Raport jest przygotowywany...");
        try {
            const response = await fetch(`/api/v1/ai/report?recipient=${encodeURIComponent(recipient)}&period=${period}`, {method: 'POST'});
            const data = await response.json();
            if (!response.ok) throw new Error(data.detail || t("Nie udało się zlecić raportu"));
            result.className = 'px-6 pb-4 text-sm text-green-600';
            result.textContent = `Raport dodany do kolejki (${data.task_id}).`;
        } catch (error) {
            result.className = 'px-6 pb-4 text-sm text-red-600';
            result.textContent = error.message;
        }
    }

    async function generateSummaries() {
        const period = document.getElementById('report-period').value;
        const result = document.getElementById('report-result');
        result.className = 'px-6 pb-4 text-sm text-gray-600';
        result.textContent = t("Podsumowania są generowane...");
        try {
            const response = await fetch(`/api/v1/ai/category-summaries?period=${period}&force=true`, {method: 'POST'});
            const data = await response.json();
            if (!response.ok) throw new Error(data.detail || t("Nie udało się zlecić podsumowań"));
            let taskStatus = 'PENDING';
            while (['PENDING', 'STARTED', 'RETRY'].includes(taskStatus)) {
                await new Promise(resolve => setTimeout(resolve, 1000));
                const taskResponse = await fetch(`/api/v1/ai/task/${data.task_id}`);
                const task = await taskResponse.json();
                taskStatus = task.status;
                if (taskStatus === 'FAILURE') throw new Error(task.traceback || t("Generowanie zakończone błędem"));
            }
            if (taskStatus !== 'SUCCESS') throw new Error(t("Generowanie zakończyło się nieznanym stanem"));
            result.className = 'px-6 pb-4 text-sm text-green-600';
            result.textContent = t("Podsumowania wygenerowane.");
        } catch (error) {
            result.className = 'px-6 pb-4 text-sm text-red-600';
            result.textContent = error.message;
        }
    }

    async function saveSettings(modelOverride = '') {
            const provider = document.getElementById('default-provider').value;
            const modelElement = document.getElementById(`${provider}-model`);
            const providerModel = modelElement?.value || '';
            const selectedModel = modelOverride || providerModel;
            const data = new URLSearchParams({
                default_provider: document.getElementById('default-provider').value,
                default_model: selectedModel || document.getElementById('ollama-model-to-pull').value.trim(),
                ollama_url: document.getElementById('ollama-url').value,
                opencode_url: document.getElementById('opencode-url').value,
                model_language: document.getElementById('model-language').value,
                email_host: document.getElementById('email-host').value,
                email_port: document.getElementById('email-port').value,
                email_username: document.getElementById('email-username').value,
                email_password: document.getElementById('email-password').value,
                email_sender: document.getElementById('email-sender').value,
                report_recipient: document.getElementById('report-recipient-settings').value,
                report_period: document.getElementById('report-period-settings').value,
                report_interval_minutes: document.getElementById('report-interval-settings').value,
                summary_schedule_period: document.getElementById('summary-schedule-period').value,
                summary_schedule_interval_minutes: document.getElementById('summary-schedule-interval').value,
            });
            if (document.getElementById('summary-schedule-enabled').checked) {
                data.set('summary_schedule_enabled', 'true');
            }
            if (document.getElementById('report-enabled-settings').checked) data.set('report_enabled', 'true');
            const result = document.getElementById('settings-result');
            try {
                const response = await fetch('/settings/form', {
                    method: 'POST',
                    body: data,
                    headers: csrfHeaders(),
                });
                const payload = await response.json();
                if (!response.ok) throw new Error(payload.detail || t("Nie udało się zapisać ustawień"));
                document.getElementById('default-provider').value = payload.settings.default_provider;
                document.getElementById('model-language').value = payload.settings.summary_language;
                const savedModelElement = document.getElementById(
                    `${payload.settings.default_provider}-model`,
                );
                if (savedModelElement) savedModelElement.value = payload.settings.default_model;
                result.className = 'mt-3 text-sm text-green-600';
                result.textContent = payload.message;
            } catch (error) {
                result.className = 'mt-3 text-sm text-red-600';
                result.textContent = error.message;
        }
    }

    async function saveProviderFromCard(provider, button) {
        const modelElement = document.getElementById(`${provider}-model`);
        let model = modelElement?.value?.trim() || '';
        if (!model && provider === 'ollama') {
            model = document.getElementById('ollama-model-to-pull')?.value.trim() || '';
        }
        const language = document.getElementById('model-language').value;
        if (!model) {
            showToast('Wybierz lub wpisz model AI.', 'error');
            return;
        }
        const originalText = button?.textContent;
        if (button) {
            button.disabled = true;
            button.textContent = 'Zapisywanie...';
        }
        try {
            const response = await fetch('/settings/provider', {
                method: 'POST',
                body: new URLSearchParams({provider, model, language}),
                headers: csrfHeaders(),
            });
            const payload = await response.json();
            if (!response.ok || payload.verified !== true) {
                throw new Error(payload.detail || 'Nie udało się zapisać konfiguracji');
            }
            document.getElementById('default-provider').value = provider;
            showToast(`Zapisano ${provider}: ${model}`, 'success');
        } catch (error) {
            showToast(error.message, 'error');
        } finally {
            if (button) {
                button.disabled = false;
                button.textContent = originalText;
            }
        }
    }

    async function saveProviderSettings(button) {
        const provider = document.getElementById('default-provider').value;
        const modelElement = document.getElementById(`${provider}-model`);
        const model = modelElement?.value.trim()
            || document.getElementById('ollama-model-to-pull')?.value.trim()
            || '';
        const language = document.getElementById('model-language').value;
        const result = document.getElementById('provider-settings-result');
        if (!model) {
            result.className = 'text-sm text-red-600';
            result.textContent = t("Wybierz lub wpisz model AI.");
            return;
        }
        if (button) button.disabled = true;
        result.className = 'text-sm text-gray-600';
        result.textContent = t("Zapisywanie i sprawdzanie...");
        try {
            const response = await fetch('/settings/provider', {
                method: 'POST',
                body: new URLSearchParams({provider, model, language}),
                headers: csrfHeaders(),
            });
            const payload = await response.json();
            if (!response.ok || payload.verified !== true) {
                throw new Error(payload.detail || t("Nie udało się potwierdzić zapisu"));
            }
            result.className = 'text-sm text-green-600';
            result.textContent = `${payload.message}: ${payload.settings.provider}, ${payload.settings.language}.`;
        } catch (error) {
            result.className = 'text-sm text-red-600';
            result.textContent = error.message;
        } finally {
            if (button) button.disabled = false;
        }
    }

    async function testOllamaConnection(btn) {
        const url = document.getElementById('ollama-url').value;
        btn.disabled = true;
        const originalText = btn.textContent;
        btn.textContent = t("Testowanie...");
        try {
            const response = await fetch(`/api/v1/ai/test-ollama?url=${encodeURIComponent(url)}`);
            const data = await response.json();
            if (!data.success) throw new Error(data.error || t("Nie można połączyć z Ollama"));
            showToast('Połączenie z Ollama działa!', 'success');
            await loadOllamaModels();
        } catch (error) {
            showToast('Błąd: ' + error.message, 'error');
        } finally {
            btn.disabled = false;
            btn.textContent = originalText;
        }
    }

    async function loadOllamaModels() {
        const url = document.getElementById('ollama-url').value;
        const response = await fetch(`/api/v1/ai/ollama/models?url=${encodeURIComponent(url)}`);
        const data = await response.json();
        if (!data.success) throw new Error(data.error || t("Nie można pobrać listy modeli"));
        const select = document.getElementById('ollama-model');
        const container = document.getElementById('ollama-models');
        const savedModel = bootstrap.savedModel;
        select.innerHTML = data.models.length
            ? data.models.map(model => html`<option value="${model.name}">${model.name}</option>`).join('')
            : '<option value="">' + t("Brak modeli") + '</option>';
        if ([...select.options].some(option => option.value === savedModel)) {
            select.value = savedModel;
        }

        document.getElementById('ollama-model-to-pull').value = select.value;
        container.innerHTML = data.models.length
            ? data.models.map(model => html`
                <div class="flex items-center justify-between border rounded px-3 py-2">
                    <span>${model.name}</span>
                    <button type="button" class="text-red-600 hover:underline" data-delete-model="${model.name}">${t("Usuń")}</button>
                </div>`).join('')
            : '<span>' + t("Brak pobranych modeli.") + '</span>';
        container.querySelectorAll('[data-delete-model]').forEach(button => {
            button.addEventListener('click', () => deleteOllamaModel(button.dataset.deleteModel));
        });
    }

    async function loadOpenCodeModels() {
        const url = document.getElementById('opencode-url').value;
        const response = await fetch(`/api/v1/ai/opencode/models?url=${encodeURIComponent(url)}`);
        const data = await response.json();
        if (!data.success) throw new Error(data.error || t("Nie można pobrać listy modeli OpenCode"));
        const select = document.getElementById('opencode-model');
        const container = document.getElementById('opencode-models');
        const savedModel = bootstrap.savedModel;
        select.innerHTML = data.models.length
            ? data.models.map(model => {
                const name = model.id || model.name;
                return html`<option value="${name}">${name}</option>`;
            }).join('')
            : '<option value="">' + t("Brak modeli") + '</option>';
        if ([...select.options].some(option => option.value === savedModel)) {
            select.value = savedModel;
        }
        container.innerHTML = data.models.length
            ? data.models.map(model => html`<div class="border rounded px-3 py-2">${model.id || model.name}</div>`).join('')
            : '<span>' + t("Brak modeli.") + '</span>';
    }

    document.getElementById('default-provider')?.addEventListener('change', event => {
        if (event.target.value === 'opencode') {
            loadOpenCodeModels().catch(error => showToast('OpenCode: ' + error.message, 'error'));
        }
    });

    async function pullOllamaModel() {
        try {
            const model = document.getElementById('ollama-model-to-pull').value.trim();
            const url = document.getElementById('ollama-url').value;
            if (!model) return showToast('Wpisz nazwę modelu do pobrania', 'error');
            showToast('Pobieranie modelu rozpoczęte...', 'info');
            const response = await fetch(`/api/v1/ai/ollama/models/pull?model=${encodeURIComponent(model)}&url=${encodeURIComponent(url)}`, {method: 'POST'});
            const data = await response.json();
            if (!data.success) throw new Error(data.error || t("Nie można pobrać modelu"));
            showToast('Model pobrany', 'success');
            await loadOllamaModels();
            document.getElementById('ollama-model').value = model;
            document.getElementById('ollama-model-to-pull').value = model;
        } catch (error) {
            showToast('Błąd: ' + error.message, 'error');
        }
    }

    async function deleteOllamaModel(model) {
        try {
            const url = document.getElementById('ollama-url').value;
            if (!confirm(t('Usunąć model {model}?', { model }))) return;
            const response = await fetch(`/api/v1/ai/ollama/models/${encodeURIComponent(model)}?url=${encodeURIComponent(url)}`, {method: 'DELETE'});
            const data = await response.json();
            if (!data.success) throw new Error(data.error || t("Nie można usunąć modelu"));
            showToast('Model usunięty', 'success');
            await loadOllamaModels();
        } catch (error) {
            showToast('Błąd: ' + error.message, 'error');
        }
    }

document.addEventListener('click', event => {
    const trigger = event.target.closest('[data-action]');
    if (!trigger) return;
    switch (trigger.dataset.action) {
        case 'save-provider':
            void saveProviderFromCard(trigger.dataset.provider, trigger);
            break;
        case 'load-opencode-models':
            void loadOpenCodeModels().catch(error => showToast('OpenCode: ' + error.message, 'error'));
            break;
        case 'pull-ollama-model':
            void pullOllamaModel();
            break;
        case 'test-ollama':
            void testOllamaConnection(trigger);
            break;
        case 'save-provider-settings':
            void saveProviderSettings(trigger);
            break;
        case 'send-report':
            void sendReport();
            break;
        case 'generate-summaries':
            void generateSummaries();
            break;
        case 'save-settings':
            void saveSettings();
            break;
    }
});

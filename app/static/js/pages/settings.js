import { t } from '../core/i18n.js';
import { html } from '../core/dom.js';
import { csrfHeaders } from '../core/http.js';
import { showToast } from '../core/toast.js';

const bootstrap = JSON.parse(document.getElementById('settings-bootstrap')?.textContent || '{}');

function fitReportPreview() {
    const wrap = document.getElementById('report-preview-wrap');
    const preview = document.getElementById('report-template-preview');
    if (!wrap || !preview) return;
    const scale = wrap.clientWidth / 794;
    preview.style.transform = `scale(${scale})`;
    wrap.style.height = `${Math.round(1123 * scale)}px`;
}

function wireReportTemplates() {
    const preview = document.getElementById('report-template-preview');
    const openLink = document.getElementById('report-template-open');
    const panel = document.getElementById('report-template-panel');
    if (!preview) return;
    const show = (value, name) => {
        preview.src = `/settings/report-template/${encodeURIComponent(value)}`;
        if (openLink) openLink.href = preview.src;
        const label = document.getElementById('selected-template-name');
        if (label && name) label.textContent = name;
        document.querySelectorAll('.template-card').forEach((card) => {
            const input = card.querySelector('input');
            card.classList.toggle('is-selected', Boolean(input?.checked));
        });
    };
    document.querySelectorAll('input[name="report_template"]').forEach((input) => {
        input.addEventListener('change', () => {
            const name = input.closest('.template-card')?.querySelector('.template-name')?.textContent || '';
            show(input.value, name.trim());
        });
    });
    if (panel) panel.addEventListener('toggle', fitReportPreview);
    addEventListener('resize', fitReportPreview);
    if (panel?.open) fitReportPreview();
}

wireReportTemplates();

function wireReportTimes() {
    const list = document.getElementById('report-times');
    if (!list) return;
    const sync = () => {
        const rows = list.querySelectorAll('.report-time-row');
        rows.forEach((row) => {
            const button = row.querySelector('[data-action="remove-report-time"]');
            if (button) button.disabled = rows.length <= 1;
        });
    };
    document.addEventListener('click', (event) => {
        const add = event.target.closest('[data-action="add-report-time"]');
        if (add) {
            const rows = list.querySelectorAll('.report-time-row');
            const clone = rows[rows.length - 1]?.cloneNode(true);
            if (!clone) return;
            const input = clone.querySelector('input[type="time"]');
            if (input) input.value = '12:00';
            list.appendChild(clone);
            sync();
            return;
        }
        const remove = event.target.closest('[data-action="remove-report-time"]');
        if (remove && list.querySelectorAll('.report-time-row').length > 1) {
            remove.closest('.report-time-row')?.remove();
            sync();
        }
    });
    sync();
}

wireReportTimes();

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
                default_model: selectedModel,
                opencode_url: document.getElementById('opencode-url').value,
                model_language: document.getElementById('model-language').value,
                email_host: document.getElementById('email-host').value,
                email_port: document.getElementById('email-port').value,
                email_username: document.getElementById('email-username').value,
                email_password: document.getElementById('email-password').value,
                email_sender: document.getElementById('email-sender').value,
                report_recipient: document.getElementById('report-recipient-settings').value,
                report_period: document.getElementById('report-period-settings').value,
                report_template: document.querySelector('input[name="report_template"]:checked')?.value || '',
                summary_schedule_period: document.getElementById('summary-schedule-period').value,
                summary_schedule_interval_minutes: document.getElementById('summary-schedule-interval').value,
                fetch_interval_minutes: document.getElementById('fetch-interval-minutes').value,
                user_agent: document.getElementById('scraper-user-agent').value,
            });
            document.querySelectorAll('input[name="report_times"]').forEach((input) => {
                if (input.value) data.append('report_times', input.value);
            });
            if (document.getElementById('summary-schedule-enabled').checked) {
                data.set('summary_schedule_enabled', 'true');
            }
            if (document.getElementById('report-enabled-settings').checked) data.set('report_enabled', 'true');
            if (document.getElementById('email-use-tls').checked) data.set('email_use_tls', 'true');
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
        const model = modelElement?.value?.trim() || '';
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
        const model = modelElement?.value.trim() || '';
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

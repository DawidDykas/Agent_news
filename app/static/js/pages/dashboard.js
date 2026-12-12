import { escapeHtml, html, rawHtml, safeColor } from '../core/dom.js';
import { t, uiLocale } from '../core/i18n.js';

    // Load dashboard data on page load and after HTMX navigation
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', loadDashboardData, { once: true });
    } else {
        loadDashboardData();
    }

    async function loadDashboardData() {
        try {
            const response = await fetch('/api/v1/dashboard/stats');
            if (!response.ok) throw new Error(`Dashboard stats request failed (${response.status})`);
            const data = await response.json();
            updateStats(data);
            await Promise.all([
                loadSourceHealth(),
                loadRecentArticles(),
                loadAIUsage(),
                loadCategoriesDistribution(),
            ]);
        } catch (error) {
            console.error('Failed to load dashboard data:', error);
        }
    }

    function updateStats(data) {
        document.getElementById('stat-active-sources').textContent = data.active_sources ?? 0;
        document.getElementById('stat-articles-24h').textContent = data.articles_24h ?? 0;
        document.getElementById('stat-ai-tokens').textContent = formatNumber(data.ai_tokens ?? 0);
    }

    function sentimentBadge(sentiment) {
        // The html tag escapes interpolations, so the badge markup has to be
        // returned as rawHtml or it renders as literal text.
        if (!sentiment) return '';
        const palette = sentiment === 'positive'
            ? 'bg-green-100 text-green-700'
            : sentiment === 'negative'
                ? 'bg-red-100 text-red-700'
                : 'bg-gray-100 text-gray-700';
        const label = sentiment === 'positive'
            ? t("Pozytywny")
            : sentiment === 'negative'
                ? t("Negatywny")
                : t("Neutralny");
        return rawHtml(
            `<span class="px-2 py-1 text-xs rounded-full ${palette}">${escapeHtml(label)}</span>`,
        );
    }

    function formatNumber(num) {
        if (num >= 1000000) return (num / 1000000).toFixed(1) + 'M';
        if (num >= 1000) return (num / 1000).toFixed(1) + 'K';
        return num.toString();
    }

    async function loadSourceHealth() {
        try {
            const response = await fetch('/api/v1/dashboard/source-health');
            if (!response.ok) throw new Error(`Source health request failed (${response.status})`);
            const sources = await response.json();
            const container = document.getElementById('source-health-list');
            
            if (sources.length === 0) {
                container.innerHTML = html`
                    <div class="text-center py-8">
                        <svg class="w-12 h-12 mx-auto mb-3 text-gray-300" fill="none" stroke="currentColor" viewBox="0 0 24 24" stroke-width="1.5">
                            <path stroke-linecap="round" stroke-linejoin="round" d="M13.828 10.172a4 4 0 00-5.656 0l-4 4a4 4 0 105.656 5.656l4-4a4 4 0 000-5.656l-4-4a4 4 0 10-5.656 5.656l4 4a4 4 0 005.656-5.656l4-4a4 4 0 10-5.656 5.656z" />
                        </svg>
                        <p class="text-gray-500">${t("Brak źródeł")}</p>
                        <button 
                            hx-get="/sources/partial?action=create" 
                            hx-target="#modal-container" 
                            hx-swap="innerHTML"
                            class="mt-3 px-4 py-2 bg-blue-600 text-white rounded-lg font-medium hover:bg-blue-700 transition-colors text-sm">
                            ${t("Dodaj pierwsze źródło")}
                        </button>
                    </div>`;
                return;
            }

            container.innerHTML = sources.map(source => html`
                <div class="flex items-center justify-between p-3 bg-gray-50 rounded-lg hover:bg-gray-100 transition-colors">
                    <div class="flex items-center gap-3">
                        <div class="w-3 h-3 rounded-full ${source.status === 'active' ? 'bg-green-500' : source.status === 'inactive' ? 'bg-gray-400' : 'bg-red-500'}" title="${source.status}"></div>
                        <div>
                            <p class="font-medium text-gray-900">${source.name}</p>
                            <p class="text-sm text-gray-500">${source.source_type} • ${source.category || t("Brak kategorii")}</p>
                        </div>
                    </div>
                    <div class="flex items-center gap-3">
                        <span class="text-sm ${source.consecutive_failures > 0 ? 'text-red-600 font-medium' : 'text-gray-500'}">
                            ${source.consecutive_failures > 0 ? t("⚠ Błędy: ") + source.consecutive_failures : 'OK'}
                        </span>
                        <span class="px-2 py-1 text-xs rounded-full ${source.status === 'active' ? 'bg-green-100 text-green-700' : source.status === 'inactive' ? 'bg-gray-100 text-gray-700' : 'bg-red-100 text-red-700'}">
                            ${source.status === 'active' ? t("Aktywne") : source.status === 'inactive' ? t("Nieaktywne") : t("Błąd")}
                        </span>
                    </div>
                </div>
            `).join('');
        } catch (error) {
            console.error('Failed to load source health:', error);
            document.getElementById('source-health-list').innerHTML = '<p class="text-center text-red-500 py-8">' + t("Błąd ładowania") + '</p>';
        }
    }

    async function loadRecentArticles() {
        try {
            const response = await fetch('/api/v1/articles?limit=5&offset=0');
            if (!response.ok) throw new Error(`Articles request failed (${response.status})`);
            const data = await response.json();
            const container = document.getElementById('recent-articles-list');
            
            if (data.length === 0) {
                container.innerHTML = html`
                    <div class="text-center py-8">
                        <svg class="w-12 h-12 mx-auto mb-3 text-gray-300" fill="none" stroke="currentColor" viewBox="0 0 24 24" stroke-width="1.5">
                            <path stroke-linecap="round" stroke-linejoin="round" d="M19 20H5a2 2 0 01-2-2V6a2 2 0 012-2h10a2 2 0 012 2v2m-2 4h6m-6 4H7" />
                        </svg>
                        <p class="text-gray-500">${t("Brak artykułów")}</p>
                    </div>`;
                return;
            }

            container.innerHTML = data.map(article => html`
                <a href="/articles/${article.id}" class="block p-3 hover:bg-gray-50 rounded-lg transition-colors border border-transparent hover:border-gray-200">
                    <div class="flex items-start gap-3">
                        <div class="flex-1 min-w-0">
                            <p class="font-medium text-gray-900 line-clamp-2">${article.title}</p>
                            <p class="text-sm text-gray-500 mt-1 flex items-center gap-2">
                                <span>${article.source_name || t("Nieznane źródło")}</span>
                                <span class="text-gray-300">•</span>
                                <span>${new Date(article.published_at || article.fetched_at).toLocaleDateString(uiLocale())}</span>
                            </p>
                        </div>
                        ${sentimentBadge(article.sentiment)}
                    </div>
                </a>
            `).join('');
        } catch (error) {
            console.error('Failed to load recent articles:', error);
            document.getElementById('recent-articles-list').innerHTML = '<p class="text-center text-red-500 py-8">' + t("Błąd ładowania") + '</p>';
        }
    }

    async function loadAIUsage() {
        try {
            const response = await fetch('/api/v1/dashboard/ai-usage');
            if (!response.ok) throw new Error(`AI usage request failed (${response.status})`);
            const data = await response.json();
            const container = document.getElementById('ai-usage-list');
            
            if (data.length === 0) {
                container.innerHTML = html`
                    <div class="text-center py-8">
                        <svg class="w-12 h-12 mx-auto mb-3 text-gray-300" fill="none" stroke="currentColor" viewBox="0 0 24 24" stroke-width="1.5">
                            <path stroke-linecap="round" stroke-linejoin="round" d="M9.75 17L9 20l-1 1h8l-1-1-.708.708c-.69.69-.69 1.8 0 2.48L13 21.708l1.171-1.171a1 1 0 001.414 0l.708-.707 1.707 1.707a1 1 0 001.414 0l3.293-3.293a1 1 0 000-1.414l-.708-.707 1.707-1.707a1 1 0 000-1.414l-.707-.707-1.707-1.707a1 1 0 00-1.414 0L12 16.707l-1.171-1.171a1 1 0 00-1.414 0l-.708.708L6.5 14.5 4.5 16.5l-.707.707a1 1 0 000 1.414l.707.707 1.707 1.707a1 1 0 001.414 0L12 20.293l1.171 1.171a1 1 0 001.414 0l.708-.707 1.707 1.707a1 1 0 001.414 0l3.293-3.293a1 1 0 000-1.414l-.707-.707-1.707-1.707a1 1 0 00-1.414 0l-1.535-1.535-3.32-3.32" />
                        </svg>
                        <p class="text-gray-500">${t("Brak danych AI")}</p>
                    </div>`;
                return;
            }

            container.innerHTML = data.map(item => html`
                <div class="flex items-center justify-between p-3 bg-gray-50 rounded-lg hover:bg-gray-100 transition-colors">
                    <div class="flex items-center gap-3">
                        <div class="w-3 h-3 rounded-full ${item.provider === 'openai' ? 'bg-green-500' : item.provider === 'anthropic' ? 'bg-purple-500' : 'bg-orange-500'}"></div>
                        <div>
                            <p class="font-medium text-gray-900 capitalize">${item.provider}</p>
                            <p class="text-sm text-gray-500">${item.model}</p>
                        </div>
                    </div>
                    <div class="text-right">
                        <p class="font-mono font-medium text-gray-900">${item.tokens.toLocaleString(uiLocale())}</p>
                        <p class="text-xs text-gray-500">${t("tokenów")}</p>
                    </div>
                </div>
            `).join('');
        } catch (error) {
            console.error('Failed to load AI usage:', error);
            document.getElementById('ai-usage-list').innerHTML = '<p class="text-center text-red-500 py-8">' + t("Błąd ładowania") + '</p>';
        }
    }

    async function loadCategoriesDistribution() {
        try {
            const response = await fetch('/api/v1/categories?limit=10');
            if (!response.ok) throw new Error(`Categories request failed (${response.status})`);
            const categories = await response.json();
            const container = document.getElementById('categories-distribution');
            
            if (categories.length === 0) {
                container.innerHTML = html`
                    <div class="text-center py-8">
                        <svg class="w-12 h-12 mx-auto mb-3 text-gray-300" fill="none" stroke="currentColor" viewBox="0 0 24 24" stroke-width="1.5">
                            <path stroke-linecap="round" stroke-linejoin="round" d="M7 7h.01M7 3h5c.512 0 1.024.195 1.414.586l7 7a2 2 0 010 2.828l-7 7a2 2 0 01-2.828 0l-7-7A1.994 1.994 0 013 12V7a4 4 0 014-4z" />
                        </svg>
                        <p class="text-gray-500">${t("Brak kategorii")}</p>
                        <button 
                            hx-get="/categories/partial?action=category_create" 
                            hx-target="#modal-container" 
                            hx-swap="innerHTML"
                            class="mt-3 px-4 py-2 bg-blue-600 text-white rounded-lg font-medium hover:bg-blue-700 transition-colors text-sm">
                            ${t("Dodaj pierwszą kategorię")}
                        </button>
                    </div>`;
                return;
            }

            // Get article counts for categories (simplified)
            container.innerHTML = categories.map(cat => {
                const color = safeColor(cat.color);
                return html`
                    <div class="flex items-center justify-between p-3 bg-gray-50 rounded-lg hover:bg-gray-100 transition-colors">
                        <div class="flex items-center gap-3">
                            ${color ? rawHtml(`<div class="w-3 h-3 rounded-full" style="background-color: ${color}"></div>`) : ''}
                            <div>
                                <p class="font-medium text-gray-900">${cat.name}</p>
                                <p class="text-sm text-gray-500">${cat.keywords?.slice(0, 3).join(', ') || t("Brak słów kluczowych")}</p>
                            </div>
                        </div>
                        <span class="px-2 py-1 text-xs rounded-full ${cat.is_active ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-700'}">
                            ${cat.is_active ? t("Aktywna") : t("Nieaktywna")}
                        </span>
                    </div>
                `;
            }).join('');
        } catch (error) {
            console.error('Failed to load categories distribution:', error);
            document.getElementById('categories-distribution').innerHTML = '<p class="text-center text-red-500 py-8">' + t("Błąd ładowania") + '</p>';
        }
    }

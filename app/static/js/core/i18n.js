// Translation helpers backed by the server-rendered catalogue.
const messages = (() => {
    const node = document.getElementById('i18n-messages');
    if (!node) return {};
    try {
        return JSON.parse(node.textContent || '{}');
    } catch (error) {
        return {};
    }
})();

export function t(text, params = {}) {
    let translated = messages[text] ?? text;
    for (const [key, value] of Object.entries(params)) {
        translated = translated.split(`{${key}}`).join(String(value));
    }
    return translated;
}

export function uiLocale() {
    const language = document.documentElement.lang || 'en';
    return { pl: 'pl-PL', zh: 'zh-CN' }[language] || 'en-US';
}

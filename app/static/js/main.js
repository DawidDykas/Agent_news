// Frontend bootstrap: shared modules and temporary globals for inline scripts.

import './ui/htmx.js';
import './ui/language.js';
import './ui/queue.js';
import './ui/alpine.js';
import './core/theme.js';

import { escapeHtml, html, rawHtml, safeColor } from './core/dom.js';
import { csrfHeaders } from './core/http.js';
import { applyUiLanguage, setUiLanguage, translateUiText, uiLocale } from './core/i18n.js';
import { showToast } from './core/toast.js';
import { toggleTheme } from './core/theme.js';

// Inline page scripts still expect these helpers on ``window``. They disappear
// once every page is migrated to an ES module.
Object.assign(window, {
    html,
    escapeHtml,
    rawHtml,
    safeColor,
    csrfHeaders,
    showToast,
    uiLocale,
    translateUiText,
    setUiLanguage,
    applyUiLanguage,
    toggleTheme,
});

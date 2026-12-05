// HTML escaping helpers. Every dynamic value rendered into markup must pass
// through `html` (auto-escaping tagged template) or `escapeHtml`.
export const HTML_ESCAPES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
const RAW_HTML = Symbol('rawHtml');

export function escapeHtml(value) {
    return String(value ?? '').replace(/[&<>"']/g, character => HTML_ESCAPES[character]);
}

export function rawHtml(value) {
    return { [RAW_HTML]: String(value ?? '') };
}

function renderHtmlValue(value) {
    if (Array.isArray(value)) return value.map(renderHtmlValue).join('');
    if (value && typeof value === 'object' && RAW_HTML in value) return value[RAW_HTML];
    return escapeHtml(value);
}

export function html(strings, ...values) {
    return strings.reduce(
        (output, chunk, index) =>
            output + chunk + (index < values.length ? renderHtmlValue(values[index]) : ''),
        '',
    );
}

export function safeColor(value) {
    const color = String(value ?? '').trim();
    return /^#[0-9a-fA-F]{3,8}$/.test(color) ? color : '';
}

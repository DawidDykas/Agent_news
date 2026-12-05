export function csrfToken() {
    return document.querySelector('meta[name="csrf-token"]')?.content || '';
}

export function csrfHeaders(extra = {}) {
    return { ...extra, 'X-CSRF-Token': csrfToken() };
}

export async function fetchJson(url, options = {}) {
    const response = await fetch(url, options);
    let payload = null;
    try {
        payload = await response.json();
    } catch (error) {
        payload = null;
    }
    if (!response.ok) {
        const message = payload?.detail || payload?.error?.message || `Request failed (${response.status})`;
        throw new Error(message);
    }
    return payload;
}


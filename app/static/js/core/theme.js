export function toggleTheme() {
    const isDark = document.documentElement.classList.toggle('dark');
    localStorage.setItem('agent-news-theme', isDark ? 'dark' : 'light');
    const icon = document.getElementById('theme-toggle-icon');
    if (icon) icon.textContent = isDark ? '☀' : '☾';
}

document.addEventListener('DOMContentLoaded', () => {
    // Sync the icon with the theme restored before paint.
    const icon = document.getElementById('theme-toggle-icon');
    if (icon && document.documentElement.classList.contains('dark')) icon.textContent = '☀';
});


document.addEventListener('click', event => {
    if (event.target.closest('[data-action="toggle-theme"]')) toggleTheme();
});

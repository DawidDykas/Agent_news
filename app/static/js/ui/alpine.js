// Alpine fade-in animation
document.addEventListener('alpine:init', () => {
    Alpine.data('fadeIn', () => ({
        init() {
            this.$el.style.opacity = '0';
            this.$el.style.transform = 'translateY(-4px)';
            requestAnimationFrame(() => {
                this.$el.style.transition = 'opacity 0.2s ease, transform 0.2s ease';
                this.$el.style.opacity = '1';
                this.$el.style.transform = 'translateY(0)';
            });
        }
    }));
});

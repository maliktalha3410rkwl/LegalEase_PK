// LegalEase PK - Main JavaScript

document.addEventListener('DOMContentLoaded', function () {
    // Scroll-triggered fade-in. Content stays visible unless JS runs and motion is allowed.
    (function initScrollReveal() {
        if (!('IntersectionObserver' in window)) return;
        if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
        const targets = document.querySelectorAll('main section .container > *, main .card-custom:not(.card-feature):not(.no-reveal)');
        const io = new IntersectionObserver(function (entries) {
            entries.forEach(function (entry) {
                if (entry.isIntersecting) {
                    entry.target.classList.add('is-revealed');
                    io.unobserve(entry.target);
                }
            });
        }, { rootMargin: '0px 0px -2% 0px', threshold: 0.01 });
        targets.forEach(function (t) {
            if (t.closest('.hero-section, .hero-v2')) return;
            t.classList.add('reveal');
            io.observe(t);
        });
        document.documentElement.classList.add('js-reveal');
    })();

    // Auto-dismiss alerts after 6 seconds
    const alerts = document.querySelectorAll('.alert-dismissible');
    alerts.forEach(function (alert) {
        setTimeout(function () {
            const bsAlert = new bootstrap.Alert(alert);
            bsAlert.close();
        }, 6000);
    });

    // Initialize tooltips
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });
});

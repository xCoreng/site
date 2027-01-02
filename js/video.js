// Institutional video: starts (muted) only when most of it is on screen and
// pauses when it leaves the screen or the tab is hidden. A pause made by the
// visitor is respected, and with reduced motion it never starts by itself.
(() => {
    const video = document.getElementById('intro-video');
    const sound = document.getElementById('intro-sound');
    if (!video || !('IntersectionObserver' in window)) return;

    const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
    const ENOUGH = 0.6; // share of the video that must be visible
    let inView = false, userPaused = false, byScript = false;

    const play = () => {
        if (still || userPaused || video.ended || document.hidden || !inView) return;
        video.play().catch(() => {
            // Browsers refuse autoplay with sound: try again muted.
            video.muted = true;
            video.play().catch(() => {});
        });
    };
    const pause = () => {
        if (video.paused) return;
        byScript = true;
        video.pause();
    };

    video.addEventListener('pause', () => {
        if (!byScript && inView && !document.hidden && !video.ended) userPaused = true;
        byScript = false;
    });
    video.addEventListener('play', () => { userPaused = false; });

    sound.hidden = false;
    sound.addEventListener('click', () => {
        video.muted = false;
        userPaused = false;
        video.play().catch(() => {});
    });
    video.addEventListener('volumechange', () => { sound.hidden = !video.muted; });

    new IntersectionObserver(([entry]) => {
        const now = entry.intersectionRatio >= ENOUGH - 0.01;
        if (now !== inView) {
            inView = now;
            if (now) play(); else pause();
        } else if (!entry.isIntersecting) {
            pause(); // started by hand while only partly visible
        }
    }, { threshold: [0, ENOUGH] }).observe(video);

    document.addEventListener('visibilitychange', () => {
        if (document.hidden) pause(); else play();
    });
})();

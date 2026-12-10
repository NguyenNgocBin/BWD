(function () {
    const progressBar = document.getElementById("scroll-progress");
    const video = document.getElementById("hero-background-video");
    const videoToggle = document.querySelector(".hero-video-toggle");
    const page = document.scrollingElement;
    let progressFrame = 0;

    function updateProgress() {
        progressFrame = 0;
        const scrollRange = page.scrollHeight - page.clientHeight;
        const progress = scrollRange > 0 ? Math.min(1, Math.max(0, page.scrollTop / scrollRange)) : 0;
        progressBar.style.setProperty("--scroll-progress", progress);
    }

    function scheduleProgress() {
        if (!progressFrame) progressFrame = requestAnimationFrame(updateProgress);
    }

    function updateVideoToggle() {
        videoToggle.toggleAttribute("data-playing", !video.paused);
        videoToggle.setAttribute("aria-label", video.paused ? "Phát video nền" : "Tạm dừng video nền");
    }

    window.addEventListener("scroll", scheduleProgress, { passive: true });
    window.addEventListener("resize", scheduleProgress);
    window.addEventListener("pageshow", scheduleProgress);
    scheduleProgress();

    videoToggle.addEventListener("click", () => {
        if (video.paused) {
            video.play().catch(updateVideoToggle);
        } else {
            video.pause();
        }
    });
    video.addEventListener("play", updateVideoToggle);
    video.addEventListener("pause", updateVideoToggle);
    updateVideoToggle();
    videoToggle.hidden = false;
})();

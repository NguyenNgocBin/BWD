(function () {
    if (!("IntersectionObserver" in window)) return;

    function revealImage(image) {
        async function showImage() {
            image.removeEventListener("load", showImage);
            image.removeEventListener("error", showImage);

            if (image.naturalWidth && typeof image.decode === "function") {
                await image.decode().catch(() => {});
            }

            image.classList.remove("is-image-loading");
            if (image.naturalWidth) image.classList.add("is-image-visible");
        }

        if (image.complete) {
            showImage();
        } else {
            image.classList.add("is-image-loading");
            image.addEventListener("load", showImage);
            image.addEventListener("error", showImage);
        }
    }

    const observer = new IntersectionObserver((entries) => {
        for (const { isIntersecting, target } of entries) {
            if (!isIntersecting) continue;

            observer.unobserve(target);
            if (target.matches('img[loading="lazy"]')) {
                revealImage(target);
            } else if (!target.matches(":focus-within")) {
                target.classList.add("is-motion-visible");
            }
        }
    }, { rootMargin: "0px 0px -24px 0px" });

    function clearReveal(event) {
        if (event.animationName === "motion-reveal" || event.animationName === "motion-drum") {
            event.target.classList.remove("is-motion-visible");
        }

        if (event.animationName === "lazy-image-reveal") {
            event.target.classList.remove("is-image-visible");
        }
    }

    document.addEventListener("animationend", clearReveal);
    document.addEventListener("animationcancel", clearReveal);
    document.querySelectorAll('[data-motion], img[loading="lazy"]').forEach((element) => observer.observe(element));
})();

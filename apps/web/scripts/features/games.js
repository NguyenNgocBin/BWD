(function () {
    const auth = window.DongSonAuth;
    const track = document.getElementById("gamesTrack");
    const controls = document.querySelectorAll(".slide-btn");
    const heroName = document.getElementById("gameHeroName");
    const heroScore = document.getElementById("gameHeroScore");
    const gameCards = Array.from(document.querySelectorAll(".game-card[data-game-status]"));

    // Đổi điểm số thành chuỗi hiển thị.
    function formatScore(value) {
        return Number(value || 0).toLocaleString("vi-VN");
    }

    // Chỉ thay tên và điểm hiện tại vì BE đã có user và total_score.
    function renderHeroUser(user) {
        if (heroName) heroName.textContent = user?.username || "Khách tham quan";
        if (heroScore) heroScore.textContent = formatScore(user?.total_score || 0);
    }

    function renderGameStatuses() {
        const user = auth.getUser();
        gameCards.forEach((card) => {
            const status = card.dataset.gameStatus;
            const label = card.querySelector("[data-status-label]");
            const button = card.querySelector(".card-btn");
            if (!label) return;

            if (status === "development") {
                label.textContent = "Đang phát triển";
                label.dataset.state = "development";
                if (button) {
                    button.textContent = "Sắp ra mắt";
                    button.setAttribute("aria-disabled", "true");
                    button.removeAttribute("href");
                }
                return;
            }

            label.textContent = user ? "Đã sẵn sàng" : "Cần đăng nhập để lưu điểm";
            label.dataset.state = user ? "ready" : "login-required";
        });
    }

    renderHeroUser(auth.getUser());
    renderGameStatuses();
    window.addEventListener("dongson:auth-changed", () => {
        renderHeroUser(auth.getUser());
        renderGameStatuses();
    });

    if (!track || !controls.length) return;

    const getStep = () => Math.max(track.clientWidth * 0.85, 260);

    controls.forEach((button) => {
        button.addEventListener("click", () => {
            const dir = button.dataset.dir === "next" ? 1 : -1;
            track.scrollBy({
                left: getStep() * dir,
                behavior: "smooth",
            });
        });
    });
})();

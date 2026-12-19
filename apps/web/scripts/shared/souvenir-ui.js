/* Lucian UX/UI Prompt #018, #435, #442, #444 · MIT License (c) 2026 Seokwoooo · https://lucianlabs.dev/uxui-prompt/ */
(() => {
    const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    // #435 Stacking toast notifications (hover pauses & fans out, swipe/Escape/× dismisses, optional Undo)
    const toastHost = (() => {
        let region = null;
        const toasts = [];
        const H = 56;
        const GAP = 8;
        const LIFE = 4200;
        const MAX = 3;
        let open = false;
        let paused = false;
        let leaveTimer = 0;

        function ensureRegion() {
            if (region) return region;
            const host = document.createElement("div");
            host.className = "ux u435-host";
            region = document.createElement("section");
            region.className = "u435-rg";
            region.setAttribute("aria-label", "Thông báo cửa hàng");
            host.append(region);
            document.body.append(host);

            const setOpen = (value) => {
                if (open === value) return;
                open = value;
                paused = value;
                region.classList.toggle("is-paused", value);
                toasts.forEach((toast) => {
                    if (toast.gone) return;
                    if (value) {
                        clearTimeout(toast.tm);
                        toast.left = Math.max(500, toast.left - (Date.now() - toast.t0));
                    } else {
                        schedule(toast);
                    }
                });
                layout();
            };

            region.addEventListener("pointerenter", () => { clearTimeout(leaveTimer); setOpen(true); });
            region.addEventListener("pointerleave", () => {
                clearTimeout(leaveTimer);
                leaveTimer = setTimeout(() => { if (!region.contains(document.activeElement)) setOpen(false); }, 120);
            });
            region.addEventListener("focusin", () => setOpen(true));
            region.addEventListener("focusout", (event) => { if (!region.contains(event.relatedTarget)) setOpen(false); });
            region.addEventListener("keydown", (event) => {
                if (event.key !== "Escape") return;
                const el = event.target.closest(".u435-t");
                const found = toasts.find((item) => item.el === el);
                if (found && !found.gone) {
                    event.preventDefault();
                    event.stopPropagation();
                    dismiss(found);
                }
            });
            return region;
        }

        function layout() {
            if (!region) return;
            const live = toasts.filter((item) => !item.gone);
            const n = live.length;
            live.forEach((toast, idx) => {
                const i = n - 1 - idx;
                const y = open ? -i * (H + GAP) : -i * 10;
                const s = open ? 1 : 1 - i * 0.055;
                toast.el.style.setProperty("--y", `${y}px`);
                toast.el.style.setProperty("--s", s.toFixed(3));
                toast.el.style.setProperty("--o", i < MAX ? "1" : "0");
                toast.el.style.zIndex = String(20 - i);
                toast.el.classList.toggle("is-back", !open && i > 0);
            });
            region.style.height = n ? `${open && n > 1 ? n * H + (n - 1) * GAP : H + 20}px` : "0px";
        }

        function schedule(toast) {
            clearTimeout(toast.tm);
            toast.t0 = Date.now();
            if (!paused) toast.tm = setTimeout(() => { if (region?.isConnected) dismiss(toast); }, toast.left);
        }

        function startBar(toast, ms) {
            const pb = toast.el.querySelector(".u435-pb");
            pb.innerHTML = `<i style="animation-duration:${ms}ms"></i>`;
            toast.left = ms;
            schedule(toast);
        }

        function dismiss(toast, dir = 0, quiet = false) {
            if (toast.gone) return;
            toast.gone = true;
            clearTimeout(toast.tm);
            const el = toast.el;
            el.style.pointerEvents = "none";
            const finish = () => {
                el.remove();
                const idx = toasts.indexOf(toast);
                if (idx >= 0) toasts.splice(idx, 1);
                layout();
            };
            layout();
            if (reducedMotion() || !el.animate) { finish(); return; }
            const y = el.style.getPropertyValue("--y") || "0px";
            const s = Number(el.style.getPropertyValue("--s") || "1");
            if (dir) {
                const v = Math.max(1.2, Math.abs(toast.v || 0));
                const dist = 360;
                const dur = Math.max(160, Math.min(320, dist / v));
                el.classList.add("is-drag");
                el.animate(
                    [
                        { transform: `translate3d(${toast.dx || 0}px,${y},0) scale(${s})`, opacity: 1 },
                        { transform: `translate3d(${dir * dist}px,${y},0) scale(${s}) rotate(${dir * 6}deg)`, opacity: 0 },
                    ],
                    { duration: dur, easing: "cubic-bezier(.2,.7,.3,1)", fill: "forwards" }
                ).onfinish = finish;
            } else {
                el.animate(
                    [
                        { opacity: quiet ? 0 : 1 },
                        { transform: `translate3d(0,calc(${y} + 14px),0) scale(${s * 0.94})`, opacity: 0 },
                    ],
                    { duration: 240, easing: "cubic-bezier(.4,0,.6,1)", fill: "forwards" }
                ).onfinish = finish;
            }
        }

        function attachSwipe(toast) {
            const el = toast.el;
            let dragging = false;
            let startX = 0;
            let history = [];
            el.addEventListener("pointerdown", (event) => {
                if (event.button !== 0 || event.target.closest("button") || toast.gone) return;
                dragging = true;
                startX = event.clientX;
                toast.dx = 0;
                toast.v = 0;
                history = [[event.clientX, event.timeStamp]];
                el.classList.add("is-drag");
                try { el.setPointerCapture(event.pointerId); } catch {}
            });
            el.addEventListener("pointermove", (event) => {
                if (!dragging) return;
                toast.dx = event.clientX - startX;
                history.push([event.clientX, event.timeStamp]);
                if (history.length > 5) history.shift();
                el.style.setProperty("--x", `${toast.dx.toFixed(1)}px`);
                el.style.opacity = String(Math.max(0.35, 1 - Math.abs(toast.dx) / 300));
            });
            const end = () => {
                if (!dragging) return;
                dragging = false;
                const a = history[0];
                const b = history[history.length - 1];
                toast.v = b && a && b[1] > a[1] ? (b[0] - a[0]) / (b[1] - a[1]) : 0;
                el.style.opacity = "";
                if (Math.abs(toast.dx) > 80 || Math.abs(toast.v) > 0.6) {
                    dismiss(toast, (Math.abs(toast.v) > 0.6 ? toast.v : toast.dx) > 0 ? 1 : -1);
                    return;
                }
                el.classList.remove("is-drag");
                el.style.setProperty("--x", "0px");
                toast.dx = 0;
            };
            el.addEventListener("pointerup", end);
            el.addEventListener("pointercancel", end);
        }

        return function show(message, { variant = "ok", undo = null, undoneText = "Đã hoàn tác" } = {}) {
            const rg = ensureRegion();
            const el = document.createElement("div");
            el.className = `u435-t${variant === "error" ? " is-error" : ""}`;
            el.setAttribute("role", "status");
            const iconPath = variant === "error" ? '<path d="M12 7v6m0 4h.01"/>' : '<path d="m6 12.5 4 4 8-9"/>';
            el.innerHTML =
                `<span class="u435-ic" aria-hidden="true"><span class="ok"><svg viewBox="0 0 24 24">${iconPath}</svg></span>` +
                '<span class="bk"><svg viewBox="0 0 24 24"><path d="M9 14 4.5 9.5 9 5"/><path d="M4.5 9.5h9a5.5 5.5 0 0 1 0 11H11"/></svg></span></span>' +
                '<span class="u435-tx"><b></b><b aria-hidden="true"></b></span>' +
                (undo ? '<button type="button" class="u435-un">Hoàn tác</button>' : "") +
                '<button type="button" class="u435-x" aria-label="Đóng thông báo"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg></button>' +
                '<span class="u435-pb" aria-hidden="true"></span>';
            const labels = el.querySelectorAll(".u435-tx b");
            labels[0].textContent = message;
            labels[1].textContent = undoneText;

            const toast = { el };
            el.querySelector(".u435-x").addEventListener("click", () => dismiss(toast));
            const undoBtn = el.querySelector(".u435-un");
            if (undoBtn && typeof undo === "function") {
                undoBtn.addEventListener("click", () => {
                    if (toast.undone) return;
                    toast.undone = true;
                    undo();
                    el.classList.add("is-undo");
                    labels[0].setAttribute("aria-hidden", "true");
                    labels[1].removeAttribute("aria-hidden");
                    startBar(toast, 1800);
                });
            }
            attachSwipe(toast);
            toasts.push(toast);
            if (!reducedMotion()) {
                el.classList.add("is-in");
                el.style.setProperty("--y", "84px");
                el.style.setProperty("--s", ".9");
                el.style.setProperty("--o", "0");
                el.style.transition = "none";
                rg.append(el);
                void el.offsetWidth;
                el.style.transition = "";
            } else {
                rg.append(el);
            }
            startBar(toast, LIFE);
            const live = toasts.filter((item) => !item.gone);
            if (live.length > MAX) dismiss(live[0], 0, true);
            layout();
            return toast;
        };
    })();

    // #442 Fly-to-cart arc & badge wiggle
    function flyToCart(sourceImage, cartButton, onArrive) {
        const hit = () => {
            if (typeof onArrive === "function") onArrive();
            if (!cartButton) return;
            cartButton.classList.remove("is-hit");
            void cartButton.offsetWidth;
            cartButton.classList.add("is-hit");
        };
        if (reducedMotion() || !sourceImage || !cartButton || !Element.prototype.animate) {
            hit();
            return;
        }
        const a = sourceImage.getBoundingClientRect();
        const b = cartButton.getBoundingClientRect();
        if (!a.width || !b.width) { hit(); return; }
        const fly = document.createElement("span");
        fly.className = "ux u442-fly";
        fly.setAttribute("aria-hidden", "true");
        const clone = document.createElement("img");
        clone.src = sourceImage.currentSrc || sourceImage.src;
        clone.alt = "";
        fly.append(clone);
        document.body.append(fly);

        const sx = a.left + a.width / 2 - 26;
        const sy = a.top + a.height / 2 - 26;
        const ex = b.left + b.width / 2 - 26;
        const ey = b.top + b.height / 2 - 26;
        const cx = (sx + ex) / 2;
        const cy = Math.min(sy, ey) - 86;
        const frames = [];
        for (let i = 0; i <= 12; i++) {
            const t = i / 12;
            const u = 1 - t;
            const x = u * u * sx + 2 * u * t * cx + t * t * ex;
            const y = u * u * sy + 2 * u * t * cy + t * t * ey;
            frames.push({
                transform: `translate(${x.toFixed(1)}px,${y.toFixed(1)}px) scale(${(1 - t * 0.62).toFixed(3)}) rotate(${(t * 20).toFixed(1)}deg)`,
                opacity: t > 0.92 ? 0 : 1,
                offset: t,
            });
        }
        const animation = fly.animate(frames, { duration: 640, easing: "cubic-bezier(.45,0,.55,1)", fill: "forwards" });
        animation.onfinish = () => {
            fly.remove();
            hit();
        };
    }

    // #018 Rolling quantity stepper for cart items
    function createQuantityStepper({ value, min = 1, max = 99, unitPrice, formatPrice, disabled = false, onChange }) {
        const root = document.createElement("div");
        root.className = "ux u018";
        root.innerHTML =
            '<div class="u018-step" role="group" aria-label="Điều chỉnh số lượng">' +
            '<button class="u018-b mi" type="button" aria-label="Giảm một sản phẩm"><svg viewBox="0 0 20 20" aria-hidden="true"><path d="M5 10h10"/></svg></button>' +
            '<span class="u018-num" aria-live="polite" aria-atomic="true"><span class="u018-sr"></span><span class="u018-col" aria-hidden="true"></span><span class="u018-col" aria-hidden="true"></span></span>' +
            '<button class="u018-b pl" type="button" aria-label="Tăng một sản phẩm"><svg viewBox="0 0 20 20" aria-hidden="true"><path d="M10 5v10M5 10h10"/></svg></button>' +
            "</div>" +
            '<div class="u018-sum"><small>Thành tiền</small><b class="u018-total"></b></div>';

        const step = root.querySelector(".u018-step");
        const mi = root.querySelector(".mi");
        const pl = root.querySelector(".pl");
        const cols = root.querySelectorAll(".u018-col");
        const sr = root.querySelector(".u018-sr");
        const totalEl = root.querySelector(".u018-total");
        let q = value;
        let shown = q * (unitPrice || 0);
        let raf = 0;

        cols.forEach((col) => {
            for (let d = 0; d < 10; d++) {
                const span = document.createElement("span");
                span.textContent = String(d);
                col.append(span);
            }
            col.style.width = "14px";
        });

        function countTo(target) {
            if (!unitPrice) { totalEl.textContent = "—"; return; }
            cancelAnimationFrame(raf);
            if (reducedMotion()) {
                shown = target;
                totalEl.textContent = formatPrice(shown);
                return;
            }
            const from = shown;
            const t0 = performance.now();
            const dur = 420;
            const tick = (now) => {
                const x = Math.min(1, (now - t0) / dur);
                shown = Math.round(from + (target - from) * (1 - Math.pow(1 - x, 3)));
                totalEl.textContent = formatPrice(shown);
                if (x < 1 && root.isConnected) raf = requestAnimationFrame(tick);
            };
            raf = requestAnimationFrame(tick);
        }

        function sync(animateTotal = true) {
            const tens = Math.floor(q / 10);
            const ones = q % 10;
            cols[0].style.transform = `translateY(${-tens * 30}px)`;
            cols[0].classList.toggle("is-hide", tens === 0);
            cols[1].style.transform = `translateY(${-ones * 30}px)`;
            mi.setAttribute("aria-disabled", String(disabled || q <= min));
            pl.setAttribute("aria-disabled", String(disabled || q >= max));
            sr.textContent = `${q} sản phẩm`;
            if (animateTotal) countTo(q * (unitPrice || 0));
            else totalEl.textContent = unitPrice ? formatPrice(q * unitPrice) : "—";
        }

        function bump(delta) {
            const next = q + delta;
            if (disabled || next < min || next > max) {
                step.classList.remove("is-shake");
                void step.offsetWidth;
                step.classList.add("is-shake");
                return;
            }
            q = next;
            sync(true);
            if (typeof onChange === "function") onChange(q);
        }

        mi.addEventListener("click", () => bump(-1));
        pl.addEventListener("click", () => bump(1));
        step.addEventListener("keydown", (event) => {
            if (event.key === "ArrowUp" || event.key === "ArrowRight") { event.preventDefault(); bump(1); }
            if (event.key === "ArrowDown" || event.key === "ArrowLeft") { event.preventDefault(); bump(-1); }
        });

        sync(false);
        return root;
    }

    // #444 Checkout steps initializer (reads [data-checkout-steps="0|1|2"])
    function initCheckoutSteps() {
        const container = document.querySelector("[data-checkout-steps]");
        if (!container) return;
        const current = Number(container.dataset.checkoutSteps || 0);
        const labels = ["Giỏ hàng", "Đặt hàng COD", "Hoàn tất"];
        const checkSvg = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m5.5 12.5 4 4 9-9.5"/></svg>';
        container.classList.add("ux", "u444");
        const ol = document.createElement("ol");
        ol.className = "u444-st";
        ol.setAttribute("aria-label", "Tiến trình đặt đồ lưu niệm");

        labels.forEach((label, idx) => {
            if (idx > 0) {
                const line = document.createElement("li");
                line.className = `u444-ln${idx <= current ? " is-on" : ""}`;
                line.setAttribute("aria-hidden", "true");
                line.style.left = `calc(${((idx - 0.5) / labels.length) * 100}% + 22px)`;
                line.style.width = `calc(${100 / labels.length}% - 44px)`;
                line.innerHTML = "<i></i>";
                ol.append(line);
            }
            const li = document.createElement("li");
            const done = idx < current;
            const active = idx === current;
            li.className = `u444-s${done ? " is-done" : ""}${active ? " is-cur" : ""}`;
            if (active) li.setAttribute("aria-current", "step");
            li.innerHTML = `<span class="u444-dot"><b>${idx + 1}</b>${checkSvg}</span><span></span>`;
            li.querySelector("span:last-child").textContent = label;
            ol.append(li);
        });
        container.replaceChildren(ol);
    }

    document.addEventListener("DOMContentLoaded", initCheckoutSteps);
    window.SouvenirUI = { toast: toastHost, flyToCart, createQuantityStepper, initCheckoutSteps };
})();

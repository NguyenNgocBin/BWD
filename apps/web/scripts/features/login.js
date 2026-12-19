(function () {
    const auth = window.DongSonAuth;
    const REQUEST_TIMEOUT_MS = 30000;
    const BACKEND_UNAVAILABLE_MESSAGE = `Không kết nối được backend. Hãy chạy FastAPI ở ${auth.apiOrigin} rồi thử lại.`;
    const form = document.getElementById("loginForm");
    const message = document.getElementById("loginMessage");

    function setMessage(text, isSuccess) {
        if (!message) return;
        message.textContent = text || "";
        message.classList.toggle("is-success", Boolean(isSuccess));
    }

    function setFieldError(fieldName, text) {
        const field = form?.elements[fieldName];
        const error = form?.querySelector(`[data-error-for="${fieldName}"]`);

        if (field) {
            field.classList.toggle("is-invalid", Boolean(text));
        }

        if (error) {
            error.textContent = text || "";
        }
    }

    function clearErrors() {
        form.querySelectorAll(".auth-input").forEach((input) => {
            input.classList.remove("is-invalid");
        });

        form.querySelectorAll(".field-error").forEach((error) => {
            error.textContent = "";
        });
    }

    function isValidEmail(email) {
        return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
    }

    function setupPasswordToggles() {
        document.querySelectorAll("[data-toggle-password]").forEach((button) => {
            button.addEventListener("click", () => {
                const input = document.getElementById(button.dataset.togglePassword);
                const icon = button.querySelector(".material-symbols-outlined");

                if (!input) return;

                const shouldShow = input.type === "password";
                input.type = shouldShow ? "text" : "password";
                button.setAttribute("aria-label", shouldShow ? "Ẩn mật khẩu" : "Hiện mật khẩu");

                if (icon) {
                    icon.textContent = shouldShow ? "visibility_off" : "visibility";
                }
            });
        });
    }

    function setupSocialButtons() {
        const button = document.querySelector('[data-social="Google"]');
        const notice = auth.googleNotice();
        if (notice.message) setMessage(notice.message, false);
        if (!button) return;
        auth.googleEnabled().then((enabled) => {
            button.disabled = !enabled;
            if (!enabled) button.title = "Đăng nhập Google chưa được cấu hình.";
        }).catch(() => { button.disabled = true; });
        button.addEventListener("click", async () => {
            button.disabled = true;
            try {
                const returnTo = new URLSearchParams(window.location.search).get("return");
                if (returnTo === "souvenir-checkout") sessionStorage.setItem("bwd:checkout-after-google", "1");
                else sessionStorage.removeItem("bwd:checkout-after-google");
                await auth.startGoogle({ remember: form.remember.checked });
            } catch (error) {
                setMessage(error.message, false);
                button.disabled = false;
            }
        });
    }

    async function login(email, password) {
        const controller = new AbortController();
        const timeoutId = window.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
        try {
            return await auth.login({ email, password, remember: form.remember.checked }, controller.signal);
        } catch (error) {
            if (error.name === "AbortError" || error instanceof TypeError) throw new Error(BACKEND_UNAVAILABLE_MESSAGE);
            throw error;
        } finally {
            window.clearTimeout(timeoutId);
        }
    }

    function setupForm() {
        if (!form) return;

        form.addEventListener("submit", async (event) => {
            event.preventDefault();
            clearErrors();
            setMessage("");

            const email = form.email.value.trim().toLowerCase();
            const password = form.password.value;
            let isValid = true;

            if (!email) {
                setFieldError("email", "Vui lòng nhập email");
                isValid = false;
            } else if (!isValidEmail(email)) {
                setFieldError("email", "Email không hợp lệ");
                isValid = false;
            }

            if (!password) {
                setFieldError("password", "Vui lòng nhập mật khẩu");
                isValid = false;
            }

            if (!isValid) return;

            const submitButton = form.querySelector(".auth-button");
            submitButton.disabled = true;

            try {
                await login(email, password);
                setMessage("Đăng nhập thành công", true);
                const returnTo = new URLSearchParams(window.location.search).get("return");
                window.location.href = returnTo === "souvenir-checkout" ? "./dat-hang.html" : "./profile.html";
            } catch (error) {
                setMessage(error.message || "Không đăng nhập được, vui lòng thử lại", false);
            } finally {
                submitButton.disabled = false;
            }
        });
    }

    setupPasswordToggles();
    setupSocialButtons();
    setupForm();
})();

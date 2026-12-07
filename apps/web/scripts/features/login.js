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
            const verifyLink = document.getElementById("verifyLoginLink");
            verifyLink.hidden = true;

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
                window.location.href = "./profile.html";
            } catch (error) {
                setMessage(error.message || "Không đăng nhập được, vui lòng thử lại", false);
                verifyLink.hidden = error.code !== "EMAIL_VERIFICATION_REQUIRED";
            } finally {
                submitButton.disabled = false;
            }
        });
    }

    function setupRecovery() {
        const mode = new URLSearchParams(window.location.search).get("auth");
        const views = {
            forgot: {
                title: "Quên mật khẩu", hint: "Nhập email tài khoản để nhận mã đặt lại.",
                button: "Gửi mã đặt lại", endpoint: "/password/forgot", fields: ["Email"],
                next: ["reset", "Nhập mã đặt lại"],
            },
            resend: {
                title: "Gửi mã xác minh", hint: "Nhập email đã dùng để đăng ký.",
                button: "Gửi mã xác minh", endpoint: "/email/resend", fields: ["Email"],
                next: ["verify", "Nhập mã xác minh"],
            },
            verify: {
                title: "Xác minh email", hint: "Nhập mã đã gửi tới email của bạn.",
                button: "Xác minh email", endpoint: "/email/verify", fields: ["Code"],
                next: ["resend", "Gửi lại mã xác minh"],
            },
            reset: {
                title: "Đặt lại mật khẩu", hint: "Nhập mã trong email và chọn mật khẩu mới.",
                button: "Đặt lại mật khẩu", endpoint: "/password/reset", fields: ["Code", "Password"],
                next: ["forgot", "Gửi mã mới"],
            },
        };
        if (!Object.hasOwn(views, mode)) return false;
        const view = views[mode];
        document.body.classList.add("auth-recovery-page");
        document.getElementById("loginView").hidden = true;
        document.getElementById("recoveryView").hidden = false;
        document.getElementById("loginTitle").textContent = view.title;
        document.getElementById("recoveryInstructions").textContent = view.hint;
        const recovery = document.getElementById("recoveryForm");
        const submit = document.getElementById("recoverySubmit");
        const status = document.getElementById("recoveryStatus");
        const alternate = document.getElementById("recoveryAlternate");
        submit.textContent = view.button;
        alternate.href = "./login.html?auth=" + view.next[0];
        alternate.textContent = view.next[1];
        alternate.hidden = false;
        document.getElementById("recoveryVerifyLink").hidden = mode !== "forgot";
        for (const name of view.fields) {
            document.getElementById("recovery" + name + "Field").hidden = false;
            document.getElementById("recovery" + name).required = true;
        }
        recovery.addEventListener("submit", async (event) => {
            event.preventDefault();
            const fields = new FormData(recovery);
            const payload = view.fields.includes("Email") ? { email: fields.get("email").trim() } : { code: fields.get("code").trim() };
            if (mode === "reset") payload.new_password = fields.get("password");
            status.textContent = "";
            submit.disabled = true;
            try {
                const data = await auth.postAccount(view.endpoint, payload);
                status.textContent = data.message;
                status.classList.add("is-success");
                if (mode === "verify" || mode === "reset") {
                    recovery.reset();
                    recovery.hidden = true;
                    alternate.hidden = true;
                }
            } catch (error) {
                status.textContent = error instanceof TypeError ? BACKEND_UNAVAILABLE_MESSAGE : error.message;
                status.classList.remove("is-success");
            } finally {
                submit.disabled = false;
            }
        });
        return true;
    }

    if (!setupRecovery()) {
        setupPasswordToggles();
        setupSocialButtons();
        setupForm();
    }
})();

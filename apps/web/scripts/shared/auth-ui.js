(function () {
    if (window.DongSonAuth) return;

    const loopback = ["localhost", "127.0.0.1", "[::1]"].includes(location.hostname);
    const apiOrigin = loopback ? location.protocol + "//" + location.hostname + ":5000" : location.origin;
    const authPath = "/api/v1/auth";
    const notices = {
        google_existing_email: "Email này đã có tài khoản. Hãy đăng nhập bằng mật khẩu rồi chọn Liên kết Google trong Hồ sơ.",
        google_cancelled: "Bạn đã hủy thao tác với Google.",
        google_invalid_state: "Yêu cầu Google đã hết hạn hoặc đã được sử dụng. Vui lòng thử lại.",
        google_unverified_email: "Google chưa xác minh email của tài khoản này.",
        google_already_linked: "Tài khoản Google đã được liên kết.",
        google_invalid_session: "Phiên liên kết đã kết thúc. Vui lòng đăng nhập lại.",
        google_failed: "Không thể xác thực với Google. Vui lòng thử lại.",
        google_linked: "Đã liên kết tài khoản Google.",
    };
    let currentUser = null;
    let accessToken = null;
    let expiresAt = 0;
    let restoring;
    let optionsLoad;
    let sessionVersion = 0;
    const channel = typeof BroadcastChannel === "function" ? new BroadcastChannel("dongson-auth") : null;

    for (const storage of [localStorage, sessionStorage]) {
        storage.removeItem("authToken");
        storage.removeItem("authUser");
    }

    function setUser(user) {
        const changed = JSON.stringify(user) !== JSON.stringify(currentUser);
        currentUser = user;
        if (changed) window.dispatchEvent(new CustomEvent("dongson:auth-changed", { detail: { user } }));
    }

    function invalidateSession(announce = false) {
        sessionVersion += 1;
        accessToken = null;
        expiresAt = 0;
        setUser(null);
        if (announce) channel?.postMessage("signed-out");
    }

    function acceptSession(data) {
        accessToken = data.access_token;
        expiresAt = Date.now() + data.expires_in * 1000;
        setUser(data.user);
        return data.user;
    }

    function request(path, options) {
        return fetch(apiOrigin + path, { ...options, credentials: "include", cache: "no-store" });
    }

    function withSessionLock(callback) {
        return navigator.locks ? navigator.locks.request("dongson-session", callback) : callback();
    }

    function withBearer(options) {
        const headers = new Headers(options?.headers);
        if (accessToken) headers.set("Authorization", "Bearer " + accessToken);
        return { ...options, headers };
    }

    function jsonOptions(method, data, signal) {
        return { method, signal, headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) };
    }

    async function readJson(response) {
        const data = await response.json().catch(() => ({}));
        if (!response.ok) {
            const error = new Error(data.message || "Không thể thực hiện yêu cầu. Vui lòng thử lại.");
            error.status = response.status;
            error.code = data.code;
            throw error;
        }
        return data;
    }

    async function refreshRequest() {
        let response = await request(authPath + "/refresh", { method: "POST" });
        // Tabs without Web Locks can retry after the winning tab has received Set-Cookie.
        for (const delay of [100, 250]) {
            if (response.status !== 409) break;
            await new Promise((resolve) => window.setTimeout(resolve, delay));
            response = await request(authPath + "/refresh", { method: "POST" });
        }
        return response;
    }

    function loadSession() {
        if (accessToken && expiresAt > Date.now() + 5000) return Promise.resolve(currentUser);
        if (!restoring) {
            restoring = withSessionLock(async () => {
                if (accessToken && expiresAt > Date.now() + 5000) return currentUser;
                const version = sessionVersion;
                const response = await refreshRequest();
                if (version !== sessionVersion) return currentUser;
                if (response.status === 401) {
                    invalidateSession();
                    return null;
                }
                const data = await readJson(response);
                return version === sessionVersion ? acceptSession(data) : currentUser;
            }).finally(() => { restoring = null; });
        }
        return restoring;
    }

    async function authenticatedFetch(path, options) {
        if (!await loadSession()) {
            return new Response(JSON.stringify({ message: "Vui lòng đăng nhập.", code: "AUTH_REQUIRED" }), { status: 401 });
        }
        const sentToken = accessToken;
        let response = await request(path, withBearer(options));
        if (response.status !== 401) return response;

        const { code } = await response.clone().json().catch(() => ({}));
        if (code === "SESSION_REVOKED" && accessToken === sentToken) invalidateSession();
        if (code !== "TOKEN_EXPIRED") return response;
        if (accessToken === sentToken) expiresAt = 0;
        const method = (options?.method || "GET").toUpperCase();
        if (["GET", "HEAD"].includes(method) && await loadSession()) {
            response = await request(path, withBearer(options));
        }
        return response;
    }

    async function login(payload, signal) {
        return withSessionLock(async () => {
            const data = await readJson(await request(authPath + "/login", jsonOptions("POST", payload, signal)));
            sessionVersion += 1;
            acceptSession(data);
            channel?.postMessage("signed-in");
            return data.user;
        });
    }

    async function postAccount(endpoint, payload = {}, signedIn = false) {
        const send = signedIn ? authenticatedFetch : request;
        return readJson(await send(authPath + endpoint, jsonOptions("POST", payload)));
    }

    async function logout(allSessions = false) {
        if (allSessions && !await loadSession()) throw new Error("Phiên đăng nhập đã kết thúc.");
        await withSessionLock(async () => {
            const path = authPath + (allSessions ? "/logout-all" : "/logout");
            await readJson(await request(path, withBearer({ method: "POST" })));
            invalidateSession(true);
        });
    }

    function googleEnabled() {
        optionsLoad ??= request(authPath + "/options").then(readJson).then((data) => data.google_enabled);
        return optionsLoad;
    }

    async function startGoogle(payload, linking = false) {
        const path = authPath + (linking ? "/google/link" : "/google/start");
        const options = jsonOptions("POST", payload);
        const response = linking ? await authenticatedFetch(path, options) : await request(path, options);
        const { authorization_url: url } = await readJson(response);
        window.location.assign(url);
    }

    function googleNotice() {
        const url = new URL(window.location.href);
        const code = url.searchParams.get("google");
        if (code) {
            url.searchParams.delete("google");
            window.history.replaceState(null, "", url);
        }
        return { message: Object.hasOwn(notices, code) ? notices[code] : "", ok: code === "google_linked" };
    }

    function renderHeaderAuth() {
        for (const button of document.querySelectorAll(".btn-login")) {
            if (!button.dataset.loginHref) button.dataset.loginHref = button.getAttribute("href") || "./login.html";
            button.textContent = currentUser ? currentUser.username || "Tài khoản" : "Đăng nhập";
            button.href = currentUser
                ? button.dataset.loginHref.replace(/login\.html(?:\?.*)?$/, "profile.html")
                : button.dataset.loginHref;
            button.title = currentUser ? "Mở hồ sơ cá nhân" : "Đăng nhập";
            button.classList.toggle("is-authenticated", Boolean(currentUser));
        }
    }

    function resolveAvatarAsset(value) {
        return typeof value === "string" ? value.replace(/^(\.\.\/|\/)images\//, "$1assets/images/") : value;
    }

    window.DongSonAuth = {
        apiOrigin, authPath, authenticatedFetch, getUser: () => currentUser, googleEnabled, googleNotice,
        invalidateSession, loadSession, login, logout, postAccount, request, resolveAvatarAsset, setUser, startGoogle,
    };
    document.addEventListener("DOMContentLoaded", () => loadSession().catch(() => {}));
    channel?.addEventListener("message", (event) => {
        if (!["signed-in", "signed-out"].includes(event.data)) return;
        invalidateSession();
        if (event.data === "signed-in") loadSession().catch(() => {});
    });
    window.addEventListener("dongson:auth-changed", renderHeaderAuth);
})();

(() => {
    const list = document.getElementById("artifact-list");
    const message = document.getElementById("artifact-message");
    const table = document.getElementById("artifact-table-wrap");
    const form = document.getElementById("artifact-form");
    const formMessage = document.getElementById("artifact-form-message");
    const submitButton = form.querySelector("button[type=submit]");
    const imageFile = document.getElementById("artifact-image-file");
    const imageUrl = form.elements.namedItem("image_url");
    const formTitle = document.getElementById("artifact-form-title");
    const cancelEditButton = document.getElementById("artifact-cancel-edit");
    const adminPath = "/api/v1/admin/artifacts";
    const statusLabels = new Map([
        ["draft", "Nháp"],
        ["published", "Đã xuất bản"],
        ["hidden", "Đã ẩn"],
    ]);


// ham nay dung de
    function createRow(artifact) {
        const row = document.createElement("tr");
        const status = statusLabels.get(artifact.status) ?? artifact.status;
        const name = document.createElement("th");
        name.scope = "row";
        name.textContent = artifact.name;
        row.append(name);

        for (const value of [artifact.artifact_type, artifact.era, artifact.discovery_location]) {
            const cell = document.createElement("td");
            cell.textContent = value;
            row.append(cell);
        }
        const statusCell = document.createElement("td");
        const badge = document.createElement("span");
        badge.className = "artifact-status";
        badge.dataset.status = artifact.status;
        badge.textContent = status;
        statusCell.append(badge);
        row.append(statusCell);

        const actionCell = document.createElement("td");
        const actions = document.createElement("div");
        actions.className = "artifact-row-actions";

const editButton = document.createElement("button");
editButton.type = "button";
editButton.className = "artifact-button";
editButton.textContent = "Sửa";
editButton.addEventListener("click", () => {
    if (!submitButton.disabled) startEdit(artifact);
});

actions.append(editButton);
const path = `${adminPath}/${encodeURIComponent(artifact.id)}`;

if (artifact.status === "draft" || artifact.status === "hidden") {
    const label = artifact.status === "draft" ? "Xuất bản" : "Xuất bản lại";

    actions.append(createActionButton(label, `${path}/status`, "PATCH", {
        body: { status: "published" },
        success: "Đã xuất bản hiện vật.",
    }));
}

if (artifact.status === "published") {
    const publicLink = document.createElement("a");
    publicLink.className = "artifact-button";
    publicLink.href = `./hien-vat.html?id=${encodeURIComponent(artifact.slug)}`;
    publicLink.textContent = "Xem trang công khai";
    actions.append(publicLink);

    actions.append(createActionButton("Ẩn", `${path}/status`, "PATCH", {
        body: { status: "hidden" },
        success: "Đã ẩn hiện vật.",
    }));
}

if (artifact.status === "draft") {
    actions.append(createActionButton("Xóa bản nháp", path, "DELETE", {
        confirmMessage: `Xóa bản nháp "${artifact.name}"?`,
        success: "Đã xóa bản nháp.",
    }));
}
actionCell.append(actions);
row.append(actionCell);
        return row;
    }



function resetForm() {
    form.reset();
    imageUrl.required = true;
    delete form.dataset.artifactId;
    formTitle.textContent = "Thêm hiện vật";
    submitButton.textContent = "Lưu bản nháp";
    cancelEditButton.hidden = true;
}

function startEdit(artifact) {
    imageFile.value = "";
    imageUrl.required = true;
    form.dataset.artifactId = String(artifact.id);

    for (const [fieldName] of new FormData(form)) {
        form.elements.namedItem(fieldName).value = artifact[fieldName];
    }

    formTitle.textContent = `Sửa hiện vật: ${artifact.name}`;
    submitButton.textContent = "Lưu thay đổi";
    cancelEditButton.hidden = false;
    formMessage.textContent = "";
    form.elements.namedItem("name").focus();
}

function createActionButton(label, path, method, { body, confirmMessage, success }) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = method === "DELETE"
        ? "artifact-button artifact-button-danger"
        : "artifact-button";
    button.textContent = label;

    button.addEventListener("click", async () => {
        if (confirmMessage && !window.confirm(confirmMessage)) return;

        const options = { method };
        if (body !== undefined) {
            options.headers = { "Content-Type": "application/json" };
            options.body = JSON.stringify(body);
        }

        button.disabled = true;
        message.textContent = "Đang xử lý…";

        try {
            const response = await window.DongSonAuth.authenticatedFetch(path, options);
            if (!response.ok) {
                const result = await response.json().catch(() => ({}));
                const detail = typeof result.detail === "string"
                    ? result.detail
                    : result.message;
                throw new Error(detail || "Thao tác thất bại.");
            }

            if (method === "DELETE" && form.dataset.artifactId === path.split("/").pop()) {
                resetForm();
                formMessage.textContent = "";
            }

            await loadArtifacts();
            if (list.textContent.trim() || table.hidden) {
                formMessage.textContent = success;
            }
        } catch (error) {
            message.textContent = error.message;
        } finally {
            button.disabled = false;
        }
    });

    return button;
}
    async function loadArtifacts() {
        try {
            const response = await window.DongSonAuth.authenticatedFetch(adminPath);
            if (response.status === 401) {
                message.textContent = "Hãy đăng nhập để xem danh sách hiện vật.";
                return;
            }
            if (response.status === 403) {
                message.textContent = "Tài khoản này chưa có quyền quản lý hiện vật.";
                return;
            }
            if (!response.ok) throw new Error(`HTTP ${response.status}`);

            const artifacts = await response.json();
            list.replaceChildren(...artifacts.map(createRow));
            form.hidden = false;
            table.hidden = artifacts.length === 0;
            message.textContent = artifacts.length === 0 ? "Chưa có hiện vật." : "";
        } catch {
            message.textContent = "Không tải được danh sách hiện vật. Hãy tải lại trang để thử lại.";
        }
    }

    imageFile.addEventListener("change", () => {
        imageUrl.required = imageFile.files.length === 0;
        formMessage.textContent = "";
    });

   form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (submitButton.disabled) return;

    const artifactId = form.dataset.artifactId;
    const path = artifactId
        ? `${adminPath}/${encodeURIComponent(artifactId)}`
        : adminPath;
    const method = artifactId ? "PUT" : "POST";
    const payload = Object.fromEntries(new FormData(form));

    submitButton.disabled = true;
    cancelEditButton.disabled = true;
    imageFile.disabled = true;
    formMessage.textContent = "Đang lưu…";

    try {
        const file = imageFile.files[0];
        if (file) {
            if (file.size > 5 * 1024 * 1024) {
                throw new Error("Ảnh phải nhỏ hơn hoặc bằng 5 MB.");
            }
            formMessage.textContent = "Đang tải ảnh…";
            const upload = await window.DongSonAuth.authenticatedFetch(`${adminPath}/images`, {
                method: "POST",
                headers: { "Content-Type": "application/octet-stream" },
                body: file,
            });
            const result = await upload.json().catch(() => ({}));
            if (!upload.ok || !result.image_url) {
                throw new Error(result.detail || result.message || "Không tải được ảnh.");
            }
            payload.image_url = result.image_url;
            imageUrl.value = result.image_url;
            imageFile.value = "";
            imageUrl.required = true;
            formMessage.textContent = "Đang lưu…";
        }
        const response = await window.DongSonAuth.authenticatedFetch(path, {
            method,
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
        });

        if (!response.ok) {
            const result = await response.json().catch(() => ({}));
            const detail = typeof result.detail === "string"
                ? result.detail
                : result.message;
            throw new Error(detail || "Không lưu được hiện vật.");
        }

        resetForm();
        formMessage.textContent = artifactId
            ? "Đã lưu thay đổi."
            : "Đã lưu bản nháp.";
        await loadArtifacts();
    } catch (error) {
        formMessage.textContent = error.message;
    } finally {
        submitButton.disabled = false;
        cancelEditButton.disabled = false;
        imageFile.disabled = false;
    }
});
    cancelEditButton.addEventListener("click", () => {
    if (submitButton.disabled) return;

    resetForm();
    formMessage.textContent = "";
});
    loadArtifacts();
})();

(() => {
    const element = (id) => document.getElementById(id);
    const status = element("artifactDetailStatus");
    const body = element("artifactDetailBody");
    const slug = new URLSearchParams(location.search).get("id") ?? "ngoc-lu";
    const api = `${DongSonAuth.apiOrigin}/api/v1/artifacts`;

    function setText(id, value) {
        element(id).textContent = value ?? "";
    }

    function renderMap(coordinates, name) {
        const map = element("artifactMap");
        const mapLink = element("artifactMapLink");
        const [lat, lon] = Array.isArray(coordinates) ? coordinates : [];
        const available = Number.isFinite(lat) && Math.abs(lat) <= 90
            && Number.isFinite(lon) && Math.abs(lon) <= 180;
        map.closest("article").hidden = !available;
        mapLink.hidden = !available;
        if (!available) return;

        const delta = 0.12;
        const params = new URLSearchParams({
            bbox: [lon - delta, lat - delta, lon + delta, lat + delta].join(","),
            layer: "mapnik",
            marker: `${lat},${lon}`,
        });
        map.src = `https://www.openstreetmap.org/export/embed.html?${params}`;
        mapLink.href = `./Map.html?${new URLSearchParams({ lat, lon, artifact: name })}`;
    }

    function renderDetail(artifact) {
        const metadata = artifact.detail_metadata ?? {};
        document.title = `${artifact.name} · Đông Sơn`;
        setText("artifactTitle", artifact.name);
        setText("artifactType", artifact.artifact_type);
        setText("artifactSummary", metadata.summary);
        setText("artifactEra", artifact.era);
        setText("artifactFound", artifact.discovery_location);
        setText("artifactMuseum", metadata.museum);
        element("artifactMuseum").parentElement.hidden = !metadata.museum;
        setText("artifactDescription", artifact.description);

        const image = element("artifactImage");
        image.src = artifact.image_url.startsWith("/api/v1/artifacts/images/")
            ? DongSonAuth.apiOrigin + artifact.image_url
            : artifact.image_url;
        image.alt = artifact.name;

        const motifs = element("artifactMotifs");
        const motifItems = Array.isArray(metadata.motifs) ? metadata.motifs : [];
        for (const motif of motifItems) {
            const item = document.createElement("li");
            item.textContent = motif;
            motifs.append(item);
        }
        motifs.closest("article").hidden = !motifs.children.length;

        const questions = element("artifactQuestions");
        const questionItems = Array.isArray(metadata.questions) ? metadata.questions : [];
        for (const pair of questionItems) {
            if (!Array.isArray(pair) || pair.length < 2) continue;
            const details = document.createElement("details");
            const summary = document.createElement("summary");
            const answer = document.createElement("p");
            summary.textContent = pair[0];
            answer.textContent = pair[1];
            details.append(summary, answer);
            questions.append(details);
        }
        questions.closest("article").hidden = !questions.children.length;
        renderMap(metadata.coordinates, artifact.name);
    }

    async function loadNavigation() {
        const response = await fetch(api);
        if (!response.ok) return;
        const artifacts = await response.json();
        const navigation = element("artifactNavigation");
        for (const artifact of artifacts) {
            if (artifact.slug === slug) continue;
            const link = document.createElement("a");
            link.href = `?id=${encodeURIComponent(artifact.slug)}`;
            link.textContent = artifact.name;
            navigation.append(link);
        }
        navigation.closest("section").hidden = !navigation.children.length;
    }

    async function loadDetail() {
        try {
            const response = await fetch(`${api}/${encodeURIComponent(slug)}`);
            if (response.status === 404 || !slug) {
                status.textContent = "Không tìm thấy hiện vật.";
                return;
            }
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            renderDetail(await response.json());
            body.hidden = false;
            status.textContent = "";
            loadNavigation().catch(() => {});
        } catch {
            status.textContent = "Không tải được hiện vật. Hãy tải lại trang để thử lại.";
        }
    }

    loadDetail();
})();

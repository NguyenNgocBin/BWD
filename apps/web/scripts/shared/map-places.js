const DATA_URL = new URL("../../assets/data/map-places.json", import.meta.url);

export const CATEGORIES = {
    drum: "Trống đồng",
    museum: "Bảo tàng",
    site: "Di tích",
    island: "Biển đảo"
};

// Solid silhouettes remain readable at 20px. The drum follows map-drum-icon.png
// and the roof follows the stilt-house motif used on the home page.
const SYMBOLS = {
    drum: '<path fill-rule="evenodd" d="M2 5Q2 2 12 2t10 3c0 2.6-1.6 4.5-4.2 5.5v2a2.5 2.5 0 0 1-2.3 2.5q.2 3 3.5 5v1Q12 23 5 21v-1q3.3-2 3.5-5a2.5 2.5 0 0 1-2.3-2.5v-2Q2 9 2 5Zm1.6 0Q12 9 20.4 5Q12 6.4 3.6 5Zm4 6v1.5q0 .9 1 1v-2.2Zm8.8 0-1 .3v2.2q1-.1 1-1Z"/>',
    museum: '<path d="M1 8 12 2l11 6v1H1zm3 2.5h3V18H4zm6.5 0h3V18h-3zm6.5 0h3V18h-3zM2 19.5h20V22H2z"/>',
    site: '<path d="M1 15 4.4 6Q6 3 12 3t7.6 3L23 15l-4 1-2.5-8q-4.5-2-9 0L5 16zm6.8-5H10v6H7zm6.2 0h2.2l.8 6h-3zM3 17q9 2 18 0v2q-1 .4-3 .5V22h-2.5v-2h-7v2H6v-2.5q-2-.1-3-.5Z"/>',
    point: '<circle cx="12" cy="12" r="5"/>'
};

export function createPlaceIcon(place) {
    const symbol = Object.hasOwn(SYMBOLS, place.category) ? SYMBOLS[place.category] : SYMBOLS.point;
    return L.divIcon({
        className: "place-pin",
        html: `<svg width="32" height="40" viewBox="0 0 32 40" aria-hidden="true">
            <path d="M16 39C14 35 1 25 1 16a15 15 0 1 1 30 0c0 9-13 19-15 23Z"
                fill="currentColor" stroke="var(--text)" stroke-width="1.6" stroke-linejoin="round"/>
            <g transform="translate(6 6) scale(.8333)" fill="var(--gold-soft)">${symbol}</g>
        </svg>`,
        iconSize: [32, 40],
        iconAnchor: [16, 40],
        tooltipAnchor: [0, -24]
    });
}

export function validCoordinates(lat, lng) {
    // Giới hạn bản đồ Việt Nam, bao gồm hai quần đảo và vùng biển lân cận.
    return Number.isFinite(lat) && Number.isFinite(lng)
        && lat >= 6 && lat <= 24 && lng >= 101 && lng <= 118;
}

export async function loadPlaces() {
    const response = await fetch(DATA_URL, { cache: "no-cache" });
    if (!response.ok) throw new Error("Không đọc được dữ liệu bản đồ");
    const places = await response.json();
    if (!Array.isArray(places) || !places.length) throw new Error("Danh sách địa điểm trống");
    const ids = new Set();
    for (const place of places) {
        if (!place || !["id", "name", "address", "region", "description"].every(key =>
            typeof place[key] === "string" && place[key].trim())
            || !/^[a-z0-9-]+$/.test(place.id) || ids.has(place.id)
            || !Object.hasOwn(CATEGORIES, place.category)
            || !["region", "area", "building"].includes(place.precision)
            || (place.mapDisplay !== undefined && !["marker", "label"].includes(place.mapDisplay))
            || !validCoordinates(place.lat, place.lng)
            || (place.historicalAddress !== undefined &&
                (typeof place.historicalAddress !== "string" || !place.historicalAddress.trim()))
            || (place.image && !/^[\w.-]+\.(png|jpe?g|gif|webp)$/i.test(place.image))
            || (place.source && !/^https:\/\//.test(place.source))) {
            throw new Error("Địa điểm không hợp lệ: " + place?.id);
        }
        ids.add(place.id);
    }
    return places;
}

export function coordinates(place) {
    return [place.lat, place.lng].join(",");
}

export function placeZoom(place) {
    if (place.category === "island") return 7;
    return { region: 9, area: 12, building: 16 }[place.precision];
}

export function createBaseMap(container, options, error) {
    const map = L.map(container, { zoomControl: false, minZoom: 3, ...options });
    L.control.zoom({
        position: "topright",
        zoomInTitle: "Phóng to",
        zoomOutTitle: "Thu nhỏ",
        zoomInText: '<svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12h16M12 4v16" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
        zoomOutText: '<svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12h16" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>'
    }).addTo(map);
    const tiles = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
    }).addTo(map);
    if (error) {
        tiles.on("load", () => {
            error.hidden = Boolean(container.querySelector(".leaflet-tile-loaded"));
            error.textContent = "Không tải được bản đồ nền. Vui lòng kiểm tra kết nối mạng.";
        });
    }
    const observer = new ResizeObserver(() => {
        if (container.clientWidth) map.invalidateSize();
    });
    observer.observe(container);
    map.on("unload", () => observer.disconnect());
    return map;
}

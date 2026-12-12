"use strict";

const root = $("discover");
const USER = root.dataset.user;
const LEVEL = root.dataset.level;

let currentMood = "";
let currentExploration = 0.5;

const INPUT_LABELS = {
    content_similarity: "Taste match",
    social_signal: "Similar users",
    mood_match: "Mood match",
    novelty: "Novelty",
    popularity: "Popularity",
};

if (USER) init();

function init() {
    $("exploration").addEventListener("input", updateExplorationLabel);
    updateExplorationLabel();
    $("btn-recommend").addEventListener("click", loadRecommendations);
    $("btn-save-prefs").addEventListener("click", savePreferences);
    $("why-close").addEventListener("click", () => $("why-dialog").close());
}

function updateExplorationLabel() {
    const v = parseFloat($("exploration").value);
    const label = v < 0.3 ? "safe picks" : v > 0.7 ? "adventurous picks" : "balanced";
    $("exploration-label").textContent = `${v.toFixed(1)} — ${label}`;
}

// ---------------------------------------------------------------- preferences

async function savePreferences() {
    const res = await fetch("/api/users/me/preferences", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            exploration: parseFloat($("exploration").value),
            mood: $("mood").value || null,
        }),
    });
    $("prefs-status").textContent = res.ok ? "Saved ✓" : "Could not save";
    setTimeout(() => ($("prefs-status").textContent = ""), 2500);
}

// ------------------------------------------------------------ recommendations

async function loadRecommendations() {
    currentMood = $("mood").value;
    currentExploration = parseFloat($("exploration").value);

    const params = new URLSearchParams({ n: 10, exploration: currentExploration });
    if (currentMood) params.set("mood", currentMood);

    setLoading(true);
    try {
        const res = await fetch(`/api/recommend/${encodeURIComponent(USER)}?${params}`);
        const data = await res.json();
        if (!res.ok) { showError(data.detail || "Something went wrong."); return; }
        renderResults(data);
    } catch {
        showError("Network error — is the server running?");
    } finally {
        setLoading(false);
    }
}

function renderResults(data) {
    const meta = data.mood ? ` for mood: ${data.mood}` : "";
    $("results-meta").textContent = `(${data.count} tracks${meta})`;
    $("refresh-hint").hidden = true;

    const cards = $("cards");
    cards.innerHTML = "";
    data.recommendations.forEach(r => cards.appendChild(buildCard(r)));

    $("results").hidden = false;
    $("error").hidden = true;
}

function buildCard(r) {
    const card = document.createElement("div");
    card.className = "rec-card";

    const barsHTML = LEVEL === "expert" ? `
        <div class="inputs-grid">
            ${Object.entries(r.inputs).map(([name, value]) => `
                <div class="input-item">
                    <span class="input-label">${INPUT_LABELS[name]}</span>
                    <div class="input-bar" style="width:${pct(name, value)}%"></div>
                </div>`).join("")}
        </div>` : "";

    card.innerHTML = `
        <div class="rec-header">
            <div>
                <p class="rec-title">${r.rank}. ${esc(r.title)}</p>
                <p class="rec-artist">${esc(r.artist)}</p>
                <span class="rec-genre">${esc(r.genre)}</span>
            </div>
            <div style="text-align:right">
                <div class="rec-score">${r.score}</div>
                <span class="badge badge-${r.label}">${r.label}</span>
            </div>
        </div>
        <p class="rec-explanation">💡 ${esc(r.explanation)}</p>
        ${barsHTML}
        <div class="rec-actions">
            <button type="button" class="outline secondary small-btn why-btn">Why?</button>
            <div class="stars-slot"></div>
            <small class="muted rate-status"></small>
        </div>`;

    card.querySelector(".why-btn").addEventListener("click", () => openWhy(r));
    card.querySelector(".stars-slot").appendChild(
        buildStars(r.spotify_id, data => {
            card.querySelector(".rate-status").textContent =
                `Saved (${data.rating_count} ratings total)`;
            $("refresh-hint").hidden = false;
        })
    );
    return card;
}


function pct(name, value) {
    return Math.round((name === "popularity" ? value / 100 : value) * 100);
}

// --------------------------------------------------------------- "Why?" modal

async function openWhy(r) {
    $("why-title").textContent = `Why “${r.title}”?`;
    $("why-body").innerHTML = `<p aria-busy="true">Loading explanation…</p>`;
    $("why-dialog").showModal();

    const params = new URLSearchParams({ exploration: currentExploration });
    if (currentMood) params.set("mood", currentMood);

    try {
        const res = await fetch(
            `/api/recommend/${encodeURIComponent(USER)}/why/${encodeURIComponent(r.spotify_id)}?${params}`);
        if (!res.ok) throw new Error();
        $("why-body").innerHTML = renderWhy(await res.json());
    } catch {
        $("why-body").innerHTML = `<p class="error">Could not load the explanation.</p>`;
    }
}

function renderWhy(d) {
    const inputsHTML = Object.entries(d.inputs).map(([name, value]) => {
        const chips = Object.entries(d.fuzzified[name] || {})
            .map(([term, deg]) => `<span class="chip">${esc(term)} ${deg}</span>`)
            .join("");
        const shown = name === "popularity" ? `${value.toFixed(0)}/100` : value.toFixed(2);
        return `
            <div class="why-input">
                <div class="why-input-head">
                    <span>${INPUT_LABELS[name]}</span><strong>${shown}</strong>
                </div>
                <div class="input-bar" style="width:${pct(name, value)}%"></div>
                <div class="chips">${chips}</div>
            </div>`;
    }).join("");

    const rulesHTML = d.rules.map(rule => `
        <li>
            <strong>${rule.strength}</strong> — ${esc(rule.label || rule.text)}
            <small class="muted">${esc(rule.text)}</small>
        </li>`).join("");

    return `
        <p><strong>${esc(d.artist)}</strong> · ${esc(d.genre)}<br>
           Score <strong>${d.score}</strong> / 100
           <span class="badge badge-${d.label}">${d.label}</span></p>

        <h5>1. What the system measured</h5>
        <p><small class="muted">Chips show how strongly each value belongs to each fuzzy set.</small></p>
        ${inputsHTML}

        <h5>2. Rules that fired most strongly</h5>
        <ol class="why-rules">${rulesHTML}</ol>

        <h5>3. From rules to a score</h5>
        <p><small class="muted">The blue area combines all fired rules.
           The red line is its centre of gravity: the final score.</small></p>
        ${defuzzSvg(d.curve, d.centroid)}`;
}

function defuzzSvg(curve, centroid) {
    const W = 400, H = 110, pad = 10, n = curve.length;
    const pts = curve.map((y, i) => `${(i / (n - 1)) * W},${H - y * (H - pad)}`).join(" ");
    const cx = (centroid / 100) * W;
    return `
        <svg viewBox="-10 0 ${W + 20} ${H + 18}" width="100%" role="img"
             aria-label="Aggregated fuzzy output with centroid at ${centroid}">
            <polygon points="0,${H} ${pts} ${W},${H}"
                     style="fill:var(--pico-primary);opacity:.35"/>
            <polyline points="${pts}"
                      style="fill:none;stroke:var(--pico-primary);stroke-width:1.5"/>
            <line x1="${cx}" x2="${cx}" y1="0" y2="${H}"
                  style="stroke:#dc2626;stroke-width:2"/>
            <text x="${cx}" y="${H + 14}" text-anchor="middle" font-size="11"
                  style="fill:currentColor">${centroid}</text>
            <text x="0" y="${H + 14}" font-size="10" style="fill:currentColor">0</text>
            <text x="${W}" y="${H + 14}" text-anchor="end" font-size="10"
                  style="fill:currentColor">100</text>
        </svg>`;
}

// ------------------------------------------------------------------ UI state

function setLoading(on) {
    $("loading").hidden = !on;
    $("btn-recommend").disabled = on;
    if (on) { $("results").hidden = true; $("error").hidden = true; }
}

function showError(msg) {
    $("error").textContent = msg;
    $("error").hidden = false;
}
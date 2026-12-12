"use strict";

const $ = id => document.getElementById(id);

function esc(str) {
    return String(str)
        .replace(/&/g, "&amp;").replace(/</g, "&lt;")
        .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

async function rateTrack(spotifyId, score) {
    const res = await fetch("/api/ratings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ spotify_id: spotifyId, score }),
    });
    if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || "Could not save rating");
    }
    return res.json();
}

function buildStars(spotifyId, onRated) {
    const wrap = document.createElement("div");
    wrap.className = "stars";
    wrap.setAttribute("role", "group");
    wrap.setAttribute("aria-label", "Rate this track");

    const paint = value => wrap.querySelectorAll(".star").forEach(s =>
        s.classList.toggle("on", Number(s.dataset.value) <= value));

    for (let i = 1; i <= 5; i++) {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "star";
        b.textContent = "★";
        b.dataset.value = i;
        b.setAttribute("aria-label", `${i} out of 5`);
        b.addEventListener("click", async () => {
            try {
                const data = await rateTrack(spotifyId, i);
                paint(i);
                onRated && onRated(data, i);
            } catch (e) {
                alert(e.message);
            }
        });
        wrap.appendChild(b);
    }
    return wrap;
}
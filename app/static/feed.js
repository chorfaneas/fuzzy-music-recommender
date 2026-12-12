"use strict";

document.querySelectorAll(".time-ago").forEach(el => {
    const mins = Math.floor((Date.now() - new Date(el.dataset.time)) / 60000);
    el.textContent =
        mins < 1 ? "just now" :
            mins < 60 ? `${mins}m ago` :
                mins < 1440 ? `${Math.floor(mins / 60)}h ago` :
                    `${Math.floor(mins / 1440)}d ago`;
});


const contentArea = document.getElementById("post-content");
const charCount = document.getElementById("char-count");
contentArea.addEventListener("input", () => {
    charCount.textContent = `${500 - contentArea.value.length} characters remaining`;
});


let searchTimer = null;
let selectedTrackId = null;

const trackQuery = document.getElementById("track-query");
const suggestions = document.getElementById("track-suggestions");
const selectedTrack = document.getElementById("selected-track");
const selectedName = document.getElementById("selected-track-name");
const trackIdField = document.getElementById("track-id-field");
const clearTrackBtn = document.getElementById("clear-track");

trackQuery.addEventListener("input", () => {
    clearTimeout(searchTimer);
    const q = trackQuery.value.trim();
    if (q.length < 2) { suggestions.hidden = true; return; }

    searchTimer = setTimeout(async () => {
        const res = await fetch(`/api/tracks/search?q=${encodeURIComponent(q)}`);
        const tracks = await res.json();

        if (!tracks.length) { suggestions.hidden = true; return; }

        suggestions.innerHTML = tracks.map(t => `
            <div class="suggestion-item"
                 data-id="${t.id}"
                 data-title="${esc(t.title)}"
                 data-artist="${esc(t.artist)}">
                <strong>${esc(t.title)}</strong> — ${esc(t.artist)}
                <small>${esc(t.genre)}</small>
            </div>`).join("");

        suggestions.querySelectorAll(".suggestion-item").forEach(item => {
            item.addEventListener("click", () => {
                selectedTrackId = item.dataset.id;
                trackIdField.value = selectedTrackId;
                selectedName.textContent = `${item.dataset.title} — ${item.dataset.artist}`;
                selectedTrack.hidden = false;
                trackQuery.value = "";
                suggestions.hidden = true;
            });
        });
        suggestions.hidden = false;
    }, 300);
});

clearTrackBtn.addEventListener("click", () => {
    selectedTrackId = null;
    trackIdField.value = "";
    selectedTrack.hidden = true;
});

document.addEventListener("click", e => {
    if (!e.target.closest(".track-search")) suggestions.hidden = true;
});


document.getElementById("post-btn").addEventListener("click", async () => {
    const content = contentArea.value.trim();
    if (!content) { alert("Write something first!"); return; }

    const body = new URLSearchParams({ content });
    if (trackIdField.value) body.append("track_id", trackIdField.value);

    const res = await fetch("/api/posts", { method: "POST", body });
    if (!res.ok) {
        const err = await res.json();
        alert(err.detail || "Could not post.");
        return;
    }

    const post = await res.json();
    document.getElementById("feed-posts")
        .insertAdjacentHTML("afterbegin", buildPostCard(post));


    contentArea.value = "";
    charCount.textContent = "500 characters remaining";
    selectedTrackId = null;
    trackIdField.value = "";
    selectedTrack.hidden = true;
});

function buildPostCard(post) {
    const trackHTML = post.track ? `
        <div class="post-track">
            🎵 <strong>${esc(post.track.title)}</strong>
            — ${esc(post.track.artist)}
            <span class="genre-badge">${esc(post.track.genre)}</span>
        </div>` : "";

    return `
        <article class="post-card">
            <header class="post-header">
                <div class="post-avatar">${esc(post.username[0].toUpperCase())}</div>
                <div>
                    <strong>${esc(post.display_name)}</strong>
                    <small class="muted"> @${esc(post.username)}</small>
                </div>
            </header>
            <p class="post-content">${esc(post.content)}</p>
            ${trackHTML}
            <footer class="post-footer">
                <button class="like-btn" data-post-id="${post.id}"
                        onclick="toggleLike(this)">
                    ❤️ <span class="like-count">0</span>
                </button>
                <small class="muted">just now</small>
            </footer>
        </article>`;
}


async function toggleLike(btn) {
    const res = await fetch(`/api/posts/${btn.dataset.postId}/like`,
        { method: "POST" });
    if (!res.ok) return;
    const data = await res.json();
    btn.classList.toggle("liked", data.liked);
    btn.querySelector(".like-count").textContent = data.count;
}


async function toggleFollow(btn) {
    const username = btn.dataset.username;
    const res = await fetch(`/api/users/${username}/follow`, { method: "POST" });
    if (!res.ok) return;
    const data = await res.json();

    document.querySelectorAll(`.follow-btn[data-username="${username}"]`)
        .forEach(b => {
            b.textContent = data.following ? "Unfollow" : "Follow";
            b.classList.toggle("following", data.following);
        });
}


document.getElementById("load-recs-btn").addEventListener("click", async () => {
    const res = await fetch(`/api/recommend/${CURRENT_USER}?n=5`);
    if (!res.ok) return;
    const data = await res.json();

    document.getElementById("sidebar-recs").innerHTML =
        data.recommendations.map(r => `
            <div class="sidebar-rec">
                <div>
                    <strong>${esc(r.title)}</strong>
                    <small>${esc(r.artist)}</small>
                </div>
                <span class="badge badge-${r.label}">${r.score}</span>
            </div>`).join("");

    document.getElementById("load-recs-btn").hidden = true;
});


function esc(str) {
    return String(str)
        .replace(/&/g, "&amp;").replace(/</g, "&lt;")
        .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}
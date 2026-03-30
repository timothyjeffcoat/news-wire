(function () {
    "use strict";

    const ROTATION_DELAY = 8000;
    const REFRESH_DELAY = 60000;

    const state = {
        articles: [],
        social: [],
        stats: {},
        currentSite: "",
        currentIndex: 0,
        paused: false,
        rotationTimer: null,
        refreshTimer: null,
    };

    // --- DOM refs ---
    const cardContainer = document.getElementById("card-container");
    const headlineList = document.getElementById("headline-list");
    const tickerTrack = document.getElementById("ticker-track");
    const statsOverlay = document.getElementById("stats-overlay");
    const btnPause = document.getElementById("btn-pause");
    const btnFullscreen = document.getElementById("btn-fullscreen");

    // --- Data fetching ---
    function fetchData() {
        const url = state.currentSite
            ? "/api/articles?site=" + encodeURIComponent(state.currentSite) + "&limit=100"
            : "/api/articles?limit=100";

        fetch(url)
            .then(r => r.json())
            .then(data => {
                state.articles = data.articles || [];
                state.social = data.social || [];
                state.stats = data.stats || {};

                if (state.currentIndex >= state.articles.length) {
                    state.currentIndex = 0;
                }

                renderHeadlines();
                rebuildTicker();
                updateStats();

                if (state.articles.length > 0 && !state.paused) {
                    renderCard(state.articles[state.currentIndex]);
                }
            })
            .catch(err => console.error("Fetch failed:", err));
    }

    // --- Card rendering ---
    function renderCard(article) {
        const existing = cardContainer.querySelector(".article-card");

        const card = document.createElement("div");
        card.className = "article-card entering";

        const siteLabel = article.site_id || "";
        const summary = article.summary || "";
        const summaryClass = summary ? "" : " unavailable";
        const summaryText = summary || statusText(article.fetch_status);
        const strategy = article.summary_strategy || "";
        const timeAgo = formatTimeAgo(article.first_seen);

        card.innerHTML =
            '<div class="card-site">' + esc(siteLabel) + '</div>' +
            '<div class="card-title"><a href="' + esc(article.url) + '" target="_blank" rel="noopener">' + esc(article.title) + '</a></div>' +
            '<div class="card-meta">' +
                '<span class="card-domain">' + esc(article.domain) + '</span>' +
                (strategy ? '<span class="card-strategy">' + esc(strategy) + '</span>' : '') +
            '</div>' +
            '<div class="card-summary' + summaryClass + '">' + esc(summaryText) + '</div>' +
            '<div class="card-time">' + esc(timeAgo) + '</div>';

        const counter = document.createElement("div");
        counter.className = "card-counter";
        counter.textContent = (state.currentIndex + 1) + " / " + state.articles.length;
        cardContainer.appendChild(counter);

        if (existing) {
            existing.className = "article-card exiting";
            existing.addEventListener("transitionend", function () {
                existing.remove();
            });
        }

        // Remove old counter
        const oldCounter = cardContainer.querySelector(".card-counter:not(:last-child)");
        if (oldCounter) oldCounter.remove();

        cardContainer.appendChild(card);
        requestAnimationFrame(function () {
            requestAnimationFrame(function () {
                card.className = "article-card visible";
            });
        });

        highlightHeadline(state.currentIndex);
    }

    function statusText(status) {
        if (status === "pending") return "Summary pending...";
        if (status === "skipped") return "Source does not allow automated access";
        return "Summary unavailable";
    }

    // --- Headlines sidebar ---
    function renderHeadlines() {
        headlineList.innerHTML = "";
        var max = Math.min(state.articles.length, 80);
        for (var i = 0; i < max; i++) {
            var a = state.articles[i];
            var li = document.createElement("li");
            li.textContent = a.title;
            li.dataset.index = i;

            var domSpan = document.createElement("span");
            domSpan.className = "headline-domain";
            domSpan.textContent = a.domain;
            li.appendChild(domSpan);

            li.addEventListener("click", onHeadlineClick);
            headlineList.appendChild(li);
        }
    }

    function highlightHeadline(index) {
        var items = headlineList.querySelectorAll("li");
        items.forEach(function (li) { li.classList.remove("active"); });
        if (items[index]) {
            items[index].classList.add("active");
            items[index].scrollIntoView({ block: "nearest", behavior: "smooth" });
        }
    }

    function onHeadlineClick(e) {
        var idx = parseInt(e.currentTarget.dataset.index, 10);
        state.currentIndex = idx;
        renderCard(state.articles[idx]);
        resetRotation();
    }

    // --- Ticker ---
    function rebuildTicker() {
        var items = [];

        // Mix social + recent article titles
        var socialSlice = state.social.slice(0, 20);
        var articleSlice = state.articles.slice(0, 20);

        socialSlice.forEach(function (s) {
            items.push(s.title);
        });
        articleSlice.forEach(function (a) {
            items.push(a.title);
        });

        if (items.length === 0) {
            tickerTrack.innerHTML = "";
            return;
        }

        // Build one set
        var html = "";
        items.forEach(function (text) {
            html += '<span class="ticker-item"><span class="ticker-dot"></span>' + esc(truncate(text, 80)) + '</span>';
        });

        // Duplicate for seamless loop
        tickerTrack.innerHTML = html + html;

        // Set animation duration based on content (~50px/s)
        var width = tickerTrack.scrollWidth / 2;
        var duration = Math.max(width / 50, 30);
        tickerTrack.style.setProperty("--ticker-duration", duration + "s");

        if (state.paused) {
            tickerTrack.classList.add("paused");
        }
    }

    // --- Stats ---
    function updateStats() {
        var s = state.stats;
        statsOverlay.textContent =
            (s.summarized || 0) + " summarized | " +
            (s.pending || 0) + " pending | " +
            (s.articles || 0) + " total";
    }

    // --- Rotation ---
    function rotateNext() {
        if (state.articles.length === 0) return;
        state.currentIndex = (state.currentIndex + 1) % state.articles.length;
        renderCard(state.articles[state.currentIndex]);
    }

    function startRotation() {
        stopRotation();
        state.rotationTimer = setInterval(rotateNext, ROTATION_DELAY);
    }

    function stopRotation() {
        if (state.rotationTimer) {
            clearInterval(state.rotationTimer);
            state.rotationTimer = null;
        }
    }

    function resetRotation() {
        if (!state.paused) {
            startRotation();
        }
    }

    // --- Controls ---
    function togglePause() {
        state.paused = !state.paused;

        if (state.paused) {
            stopRotation();
            tickerTrack.classList.add("paused");
            btnPause.textContent = "\u25B6"; // play
            showPauseIndicator();
        } else {
            startRotation();
            tickerTrack.classList.remove("paused");
            btnPause.textContent = "\u23F8"; // pause
            hidePauseIndicator();
        }
    }

    function showPauseIndicator() {
        var el = document.querySelector(".pause-indicator");
        if (!el) {
            el = document.createElement("div");
            el.className = "pause-indicator";
            el.textContent = "\u23F8";
            document.body.appendChild(el);
        }
    }

    function hidePauseIndicator() {
        var el = document.querySelector(".pause-indicator");
        if (el) el.remove();
    }

    function toggleFullscreen() {
        if (!document.fullscreenElement) {
            document.documentElement.requestFullscreen();
            document.body.classList.add("fullscreen");
        } else {
            document.exitFullscreen();
            document.body.classList.remove("fullscreen");
        }
    }

    function switchChannel(siteId) {
        state.currentSite = siteId;
        state.currentIndex = 0;

        document.querySelectorAll(".channel-tab").forEach(function (tab) {
            tab.classList.toggle("active", tab.dataset.site === siteId);
        });

        // Show loading
        cardContainer.innerHTML = '<div class="loading-msg">Loading...</div>';
        fetchData();
        resetRotation();
    }

    // --- Utilities ---
    function esc(str) {
        var el = document.createElement("span");
        el.textContent = str || "";
        return el.innerHTML;
    }

    function truncate(str, max) {
        if (!str) return "";
        return str.length > max ? str.substring(0, max) + "..." : str;
    }

    function formatTimeAgo(dateStr) {
        if (!dateStr) return "";
        // SQLite CURRENT_TIMESTAMP is UTC, format: YYYY-MM-DD HH:MM:SS
        var d = new Date(dateStr.replace(" ", "T") + "Z");
        var now = new Date();
        var diff = Math.floor((now - d) / 1000);

        if (diff < 60) return diff + "s ago";
        if (diff < 3600) return Math.floor(diff / 60) + "m ago";
        if (diff < 86400) return Math.floor(diff / 3600) + "h ago";
        return Math.floor(diff / 86400) + "d ago";
    }

    // --- Keyboard ---
    document.addEventListener("keydown", function (e) {
        if (e.key === " " || e.key === "p") {
            e.preventDefault();
            togglePause();
        } else if (e.key === "ArrowRight" || e.key === "j") {
            state.currentIndex = (state.currentIndex + 1) % state.articles.length;
            renderCard(state.articles[state.currentIndex]);
            resetRotation();
        } else if (e.key === "ArrowLeft" || e.key === "k") {
            state.currentIndex = (state.currentIndex - 1 + state.articles.length) % state.articles.length;
            renderCard(state.articles[state.currentIndex]);
            resetRotation();
        } else if (e.key === "f") {
            toggleFullscreen();
        }
    });

    // Pause when tab hidden
    document.addEventListener("visibilitychange", function () {
        if (document.hidden && !state.paused) {
            stopRotation();
        } else if (!document.hidden && !state.paused) {
            startRotation();
        }
    });

    // --- Init ---
    function init() {
        // Channel tabs
        document.querySelectorAll(".channel-tab").forEach(function (tab) {
            tab.addEventListener("click", function () {
                switchChannel(tab.dataset.site);
            });
        });

        btnPause.addEventListener("click", togglePause);
        btnFullscreen.addEventListener("click", toggleFullscreen);

        // Initial load
        cardContainer.innerHTML = '<div class="loading-msg">Connecting to News Wire...</div>';
        fetchData();
        startRotation();

        // Periodic refresh
        state.refreshTimer = setInterval(fetchData, REFRESH_DELAY);
    }

    document.addEventListener("DOMContentLoaded", init);
})();

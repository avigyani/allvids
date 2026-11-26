/* Video Downloader frontend — talks to the Flask backend on the same origin.
   API: POST /api/info {url} and GET /api/download?url=...&format=mp4|mp3|avi|webm
*/
(function () {
  "use strict";

  var urlInput = document.getElementById("url-input");
  var infoBtn = document.getElementById("info-btn");
  var statusEl = document.getElementById("status");
  var errorEl = document.getElementById("error");
  var resultEl = document.getElementById("result");
  var thumbEl = document.getElementById("result-thumb");
  var titleEl = document.getElementById("result-title");
  var metaEl = document.getElementById("result-meta");
  var downloadBtn = document.getElementById("download-btn");

  function setStatus(text) {
    statusEl.textContent = text || "";
  }

  function showError(text) {
    errorEl.textContent = text;
    errorEl.hidden = false;
  }

  function clearMessages() {
    errorEl.hidden = true;
    errorEl.textContent = "";
    setStatus("");
  }

  function selectedFormat() {
    var checked = document.querySelector('input[name="format"]:checked');
    return checked ? checked.value : "mp4";
  }

  function formatDuration(seconds) {
    if (!seconds && seconds !== 0) return "";
    var m = Math.floor(seconds / 60);
    var s = Math.floor(seconds % 60);
    return m + ":" + (s < 10 ? "0" : "") + s;
  }

  function updateDownloadLink() {
    var url = urlInput.value.trim();
    var fmt = selectedFormat();
    downloadBtn.href =
      "/api/download?url=" + encodeURIComponent(url) +
      "&format=" + encodeURIComponent(fmt);
    downloadBtn.textContent = "Download " + fmt.toUpperCase();
  }

  function getInfo() {
    var url = urlInput.value.trim();
    if (!url) {
      showError("Paste a video link first.");
      urlInput.focus();
      return;
    }
    clearMessages();
    resultEl.hidden = true;
    infoBtn.disabled = true;
    infoBtn.textContent = "Checking…";
    setStatus("Fetching video details…");

    fetch("/api/info", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url: url }),
    })
      .then(function (resp) {
        return resp.json().then(function (data) {
          return { ok: resp.ok, data: data };
        });
      })
      .then(function (result) {
        if (!result.ok) {
          showError(result.data.error || "Could not fetch that video.");
          setStatus("");
          return;
        }
        var info = result.data;
        titleEl.textContent = info.title || "Video";
        var bits = [];
        if (info.uploader) bits.push(info.uploader);
        if (info.duration) bits.push(formatDuration(info.duration));
        if (info.extractor) bits.push(info.extractor);
        metaEl.textContent = bits.join(" · ");
        if (info.thumbnail) {
          thumbEl.src = info.thumbnail;
          thumbEl.hidden = false;
        } else {
          thumbEl.hidden = true;
        }
        updateDownloadLink();
        resultEl.hidden = false;
        setStatus("Ready — pick a format and tap Download.");
      })
      .catch(function () {
        showError("The server could not be reached. Please try again.");
        setStatus("");
      })
      .finally(function () {
        infoBtn.disabled = false;
        infoBtn.textContent = "Get video";
      });
  }

  infoBtn.addEventListener("click", getInfo);
  urlInput.addEventListener("keydown", function (e) {
    if (e.key === "Enter") getInfo();
  });
  document.querySelectorAll('input[name="format"]').forEach(function (radio) {
    radio.addEventListener("change", function () {
      if (!resultEl.hidden) updateDownloadLink();
    });
  });
  downloadBtn.addEventListener("click", function () {
    setStatus("Your download should start shortly…");
  });
})();

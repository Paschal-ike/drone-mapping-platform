(function () {
  function getCookie(name) {
    const match = document.cookie.match(new RegExp("(^|;\\s*)" + name + "=([^;]*)"));
    return match ? decodeURIComponent(match[2]) : null;
  }

  function formatBytes(bytes) {
    if (bytes < 1024) return bytes + " B";
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
    if (bytes < 1024 * 1024 * 1024) return (bytes / (1024 * 1024)).toFixed(1) + " MB";
    return (bytes / (1024 * 1024 * 1024)).toFixed(2) + " GB";
  }

  document.addEventListener("DOMContentLoaded", () => {
    const input = document.getElementById("archive-input");
    if (!input) return;

    const panel = document.getElementById("archive-import-panel");
    const bar = document.getElementById("archive-import-bar");
    const statusEl = document.getElementById("archive-import-status");
    const uploadUrl = input.dataset.uploadUrl;

    function setFailed(message) {
      bar.className = "progress-bar bg-danger";
      bar.style.width = "100%";
      statusEl.textContent = message;
      statusEl.classList.add("text-danger");
    }

    // The upload itself reports real byte-level progress (XMLHttpRequest,
    // not fetch() -- fetch has no upload-progress event). Once the browser
    // finishes sending the file, the server is scanning it asynchronously;
    // that phase has no byte count to show, so the bar switches to an
    // indeterminate striped animation until the job polls done.
    function uploadArchive(file) {
      return new Promise((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        xhr.open("POST", uploadUrl);
        xhr.setRequestHeader("X-CSRFToken", getCookie("csrftoken"));

        xhr.upload.addEventListener("progress", (e) => {
          if (!e.lengthComputable) return;
          const pct = Math.round((e.loaded / e.total) * 100);
          bar.className = "progress-bar";
          bar.style.width = pct + "%";
          statusEl.textContent = `Uploading ${file.name}… ${pct}% (${formatBytes(e.loaded)} / ${formatBytes(e.total)})`;
        });

        xhr.addEventListener("load", () => {
          let data = {};
          try {
            data = JSON.parse(xhr.responseText);
          } catch (err) {
            /* handled by the status check below */
          }
          if (xhr.status === 202) {
            resolve(data);
          } else {
            reject(new Error(data.error || "Upload failed."));
          }
        });

        xhr.addEventListener("error", () => reject(new Error("Network error while uploading archive.")));

        const formData = new FormData();
        formData.append("file", file);
        xhr.send(formData);
      });
    }

    async function pollStatus(statusUrl) {
      let res;
      try {
        res = await fetch(statusUrl);
      } catch (err) {
        setFailed("Network error while checking import progress.");
        return;
      }
      const data = await res.json().catch(() => ({}));

      if (data.status === "succeeded") {
        bar.className = "progress-bar bg-success";
        bar.style.width = "100%";
        let msg = `Done: ${data.files_kept} file${data.files_kept === 1 ? "" : "s"} kept, ${data.files_skipped} skipped (of ${data.files_scanned} scanned).`;
        if (data.tile_pyramid_found) {
          msg += " A tile pyramid was found and will be used for the 2D map.";
        }
        statusEl.textContent = msg;
        statusEl.classList.remove("text-danger");
        setTimeout(() => location.reload(), 1500);
        return;
      }

      if (data.status === "failed") {
        setFailed(data.error_message || "Archive import failed.");
        return;
      }

      statusEl.textContent = data.status === "running" ? "Scanning archive for deliverables…" : "Queued…";
      setTimeout(() => pollStatus(statusUrl), 2000);
    }

    input.addEventListener("change", async () => {
      const file = input.files[0];
      if (!file) return;

      panel.classList.remove("d-none");
      bar.className = "progress-bar";
      bar.style.width = "0%";
      statusEl.textContent = `Uploading ${file.name}… 0%`;
      statusEl.classList.remove("text-danger");

      let data;
      try {
        data = await uploadArchive(file);
      } catch (err) {
        setFailed(err.message);
        return;
      }

      bar.className = "progress-bar progress-bar-striped progress-bar-animated";
      bar.style.width = "100%";
      statusEl.textContent = "Scanning archive for deliverables…";
      pollStatus(data.status_url);
    });
  });
})();

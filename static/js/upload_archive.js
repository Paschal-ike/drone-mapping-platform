(function () {
  function getCookie(name) {
    const match = document.cookie.match(new RegExp("(^|;\\s*)" + name + "=([^;]*)"));
    return match ? decodeURIComponent(match[2]) : null;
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
      statusEl.textContent = message;
      statusEl.classList.add("text-danger");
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
      bar.className = "progress-bar progress-bar-striped progress-bar-animated";
      bar.style.width = "100%";
      statusEl.textContent = `Uploading ${file.name}…`;
      statusEl.classList.remove("text-danger");

      const formData = new FormData();
      formData.append("file", file);

      let response;
      try {
        response = await fetch(uploadUrl, {
          method: "POST",
          headers: { "X-CSRFToken": getCookie("csrftoken") },
          body: formData,
        });
      } catch (err) {
        setFailed("Network error while uploading archive.");
        return;
      }

      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        setFailed(data.error || "Upload failed.");
        return;
      }

      statusEl.textContent = "Scanning archive for deliverables…";
      pollStatus(data.status_url);
    });
  });
})();

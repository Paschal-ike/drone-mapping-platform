(function () {
  const CONCURRENCY = 3;

  function getCookie(name) {
    const match = document.cookie.match(new RegExp("(^|;\\s*)" + name + "=([^;]*)"));
    return match ? decodeURIComponent(match[2]) : null;
  }

  function formatBytes(bytes) {
    if (bytes < 1024) return bytes + " B";
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
    return (bytes / (1024 * 1024)).toFixed(1) + " MB";
  }

  // Mirrors uploads.validators.classify_and_verify's glTF check server-side
  // -- lets a large source folder's non-model .json files (mission configs,
  // 3D Tiles tilesets, per-tile fragments, etc.) get skipped before they
  // ever hit the network, rather than spending upload attempts (and rate
  // limit budget) on files that could never be accepted.
  function looksLikeGltfJson(file) {
    return file
      .text()
      .then((text) => {
        const data = JSON.parse(text);
        const version = data && data.asset && String(data.asset.version || "");
        return version.startsWith("2");
      })
      .catch(() => false);
  }

  // Resolves to "success" | "skipped" | "failed" so the caller can decide
  // whether to keep the row visible (skipped rows are removed -- they were
  // never a deliverable we wanted, just noise from a large source folder).
  function uploadOne(uploadUrl, file, row) {
    return new Promise((resolve) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", uploadUrl);
      xhr.setRequestHeader("X-CSRFToken", getCookie("csrftoken"));

      xhr.upload.addEventListener("progress", (e) => {
        if (e.lengthComputable) {
          const pct = Math.round((e.loaded / e.total) * 100);
          row.bar.style.width = pct + "%";
        }
      });

      xhr.addEventListener("load", () => {
        const path = file.webkitRelativePath || file.name;

        if (xhr.status === 201) {
          const data = JSON.parse(xhr.responseText);
          row.bar.classList.remove("bg-primary");
          row.bar.classList.add(data.is_duplicate ? "bg-warning" : "bg-success");
          row.bar.style.width = "100%";
          row.status.textContent = data.is_duplicate ? "Duplicate" : "Uploaded";
          row.status.className = "badge " + (data.is_duplicate ? "text-bg-warning" : "text-bg-success");
          resolve("success");
          return;
        }

        if (xhr.status === 400) {
          // Expected/benign: not a valid orthomosaic or 3D model (e.g. an
          // unrelated .json swept up from the source folder). Not worth a
          // permanent row in a folder that may have hundreds of these --
          // log it and drop the row instead.
          let reason = "Rejected";
          try {
            reason = JSON.parse(xhr.responseText).error || reason;
          } catch (err) {
            /* keep default reason */
          }
          console.info(`Skipped "${path}": ${reason}`);
          resolve("skipped");
          return;
        }

        // Anything else (429 rate-limited, 5xx, etc.) is unexpected and
        // needs the user's attention, so it stays visible.
        let reason = xhr.status === 429 ? "Rate limited -- try again shortly" : "Failed";
        try {
          reason = JSON.parse(xhr.responseText).error || reason;
        } catch (err) {
          /* keep status-based reason for a non-JSON response body */
        }
        row.bar.classList.remove("bg-primary");
        row.bar.classList.add("bg-danger");
        row.status.textContent = reason;
        row.status.className = "badge text-bg-danger";
        resolve("failed");
      });

      xhr.addEventListener("error", () => {
        row.bar.classList.add("bg-danger");
        row.status.textContent = "Network error";
        row.status.className = "badge text-bg-danger";
        resolve("failed");
      });

      const formData = new FormData();
      formData.append("file", file);
      xhr.send(formData);
    });
  }

  async function runQueue(uploadUrl, files, rows) {
    const outcomes = new Array(files.length);
    let index = 0;
    async function worker() {
      while (index < files.length) {
        const current = index++;
        outcomes[current] = await uploadOne(uploadUrl, files[current], rows[current]);
      }
    }
    const workers = Array.from({ length: Math.min(CONCURRENCY, files.length) }, worker);
    await Promise.all(workers);
    return outcomes;
  }

  function addRow(tbody, file) {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${file.webkitRelativePath || file.name}</td>
      <td>${formatBytes(file.size)}</td>
      <td style="width: 30%;">
        <div class="progress" style="height: 6px;">
          <div class="progress-bar bg-primary" style="width: 0%;"></div>
        </div>
      </td>
      <td><span class="badge text-bg-secondary">Queued</span></td>
    `;
    tbody.appendChild(tr);
    return {
      row: tr,
      bar: tr.querySelector(".progress-bar"),
      status: tr.querySelector(".badge"),
    };
  }

  document.addEventListener("DOMContentLoaded", () => {
    const input = document.getElementById("folder-input");
    const tbody = document.getElementById("upload-progress-body");
    const panel = document.getElementById("upload-progress-panel");
    if (!input) return;

    const uploadUrl = input.dataset.uploadUrl;
    const allowedExtensions = (input.dataset.allowedExtensions || "").split(",").filter(Boolean);

    input.addEventListener("change", async () => {
      const allFiles = Array.from(input.files);
      const extFiltered = allFiles.filter((f) => {
        const ext = "." + f.name.split(".").pop().toLowerCase();
        return allowedExtensions.length === 0 || allowedExtensions.includes(ext);
      });
      if (extFiltered.length === 0) return;

      // For .json specifically, check the content looks like an actual
      // glTF model before ever attempting an upload -- a "3D" export
      // folder can easily contain hundreds of unrelated .json files
      // (mission configs, 3D Tiles tilesets, per-tile fragments) that
      // would otherwise burn through the per-minute upload rate limit
      // without ever having a chance of being accepted.
      let preSkipped = 0;
      const files = [];
      for (const f of extFiltered) {
        if (f.name.toLowerCase().endsWith(".json") && !(await looksLikeGltfJson(f))) {
          console.info(`Skipped "${f.webkitRelativePath || f.name}": doesn't look like a glTF 3D model.`);
          preSkipped += 1;
          continue;
        }
        files.push(f);
      }

      panel.classList.remove("d-none");
      tbody.innerHTML = "";

      if (files.length === 0) {
        const row = document.createElement("tr");
        row.innerHTML = `<td colspan="4" class="text-muted small">${preSkipped} file${preSkipped === 1 ? "" : "s"} skipped (not a valid orthomosaic or 3D model) -- see browser console for details. Nothing left to upload.</td>`;
        tbody.appendChild(row);
        return;
      }

      const rows = files.map((f) => addRow(tbody, f));
      const outcomes = await runQueue(uploadUrl, files, rows);

      let skipped = preSkipped;
      rows.forEach((row, i) => {
        if (outcomes[i] === "skipped") {
          row.row.remove();
          skipped += 1;
        }
      });

      if (skipped > 0) {
        const summaryRow = document.createElement("tr");
        summaryRow.innerHTML = `<td colspan="4" class="text-muted small">${skipped} file${skipped === 1 ? "" : "s"} skipped (not a valid orthomosaic or 3D model) -- see browser console for details.</td>`;
        tbody.appendChild(summaryRow);
      }
    });
  });
})();

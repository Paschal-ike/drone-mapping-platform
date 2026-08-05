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
        let data = {};
        try {
          data = JSON.parse(xhr.responseText);
        } catch (err) {
          /* ignore parse errors, handled by status check below */
        }
        if (xhr.status === 201) {
          row.bar.classList.remove("bg-primary");
          row.bar.classList.add(data.is_duplicate ? "bg-warning" : "bg-success");
          row.bar.style.width = "100%";
          row.status.textContent = data.is_duplicate ? "Duplicate" : "Uploaded";
          row.status.className = "badge " + (data.is_duplicate ? "text-bg-warning" : "text-bg-success");
        } else {
          row.bar.classList.remove("bg-primary");
          row.bar.classList.add("bg-danger");
          row.status.textContent = data.error || "Failed";
          row.status.className = "badge text-bg-danger";
        }
        resolve();
      });

      xhr.addEventListener("error", () => {
        row.bar.classList.add("bg-danger");
        row.status.textContent = "Network error";
        row.status.className = "badge text-bg-danger";
        resolve();
      });

      const formData = new FormData();
      formData.append("file", file);
      xhr.send(formData);
    });
  }

  async function runQueue(uploadUrl, files, rows) {
    let index = 0;
    async function worker() {
      while (index < files.length) {
        const current = index++;
        await uploadOne(uploadUrl, files[current], rows[current]);
      }
    }
    const workers = Array.from({ length: Math.min(CONCURRENCY, files.length) }, worker);
    await Promise.all(workers);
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
      const files = allFiles.filter((f) => {
        const ext = "." + f.name.split(".").pop().toLowerCase();
        return allowedExtensions.length === 0 || allowedExtensions.includes(ext);
      });
      if (files.length === 0) return;

      panel.classList.remove("d-none");
      tbody.innerHTML = "";
      const rows = files.map((f) => addRow(tbody, f));
      await runQueue(uploadUrl, files, rows);
    });
  });
})();

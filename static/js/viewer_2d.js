(function () {
  function getCookie(name) {
    const match = document.cookie.match(new RegExp("(^|;\\s*)" + name + "=([^;]*)"));
    return match ? decodeURIComponent(match[2]) : null;
  }

  function typeLabel(measurementType) {
    return { distance: "Distance", area: "Area", point: "Point" }[measurementType] || measurementType;
  }

  document.addEventListener("DOMContentLoaded", () => {
    const mapEl = document.getElementById("map");
    if (!mapEl) return;

    const config = document.getElementById("viewer-config").dataset;
    const bounds = JSON.parse(document.getElementById("bounds-data").textContent);
    const initialMeasurements = JSON.parse(document.getElementById("measurements-data").textContent);
    const canSave = config.canSave === "1";
    const createUrl = config.measurementCreateUrl;

    const latLngBounds = L.latLngBounds(
      [bounds.south, bounds.west],
      [bounds.north, bounds.east]
    );

    const map = L.map("map");

    const osmLayer = L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 22,
    }).addTo(map);

    // A harvested tile pyramid (see uploads.archive) stays sharp at any
    // zoom level; fall back to the single flat orthomosaic image for
    // surveys that don't have one (e.g. uploaded a raw .tif directly
    // rather than through the archive-import flow).
    const orthoLayer = config.tileUrlTemplate
      ? L.tileLayer(config.tileUrlTemplate, {
          minZoom: 0,
          maxNativeZoom: parseInt(config.tileMaxZoom, 10),
          maxZoom: parseInt(config.tileMaxZoom, 10) + 3,
          bounds: latLngBounds,
          opacity: 0.9,
        }).addTo(map)
      : L.imageOverlay(config.orthomosaicUrl, latLngBounds, { opacity: 0.9 }).addTo(map);
    map.fitBounds(latLngBounds);

    const measurementsLayer = L.featureGroup().addTo(map);

    L.control
      .layers(
        { OpenStreetMap: osmLayer },
        { Orthomosaic: orthoLayer, Measurements: measurementsLayer }
      )
      .addTo(map);

    const tbody = document.getElementById("measurements-body");
    const emptyRow = document.getElementById("measurements-empty-row");

    function popupContent(m) {
      const valueText = m.value !== null ? `${m.value} ${m.unit}` : "";
      return `<strong>${m.label || typeLabel(m.measurement_type)}</strong><br>${valueText}`;
    }

    function addRow(m, layer) {
      if (emptyRow) emptyRow.remove();
      const tr = document.createElement("tr");
      tr.dataset.id = m.id;
      tr.innerHTML = `
        <td>${m.label || "—"}</td>
        <td>${typeLabel(m.measurement_type)}</td>
        <td>${m.value !== null ? m.value + " " + m.unit : "—"}</td>
        <td class="text-muted small">${m.created_by}</td>
        <td></td>
      `;
      if (canSave) {
        const btn = document.createElement("button");
        btn.className = "btn btn-sm btn-outline-danger";
        btn.innerHTML = '<i class="bi bi-trash"></i>';
        btn.addEventListener("click", () => deleteMeasurement(m.id, tr, layer));
        tr.lastElementChild.appendChild(btn);
      }
      tbody.appendChild(tr);
    }

    function renderMeasurement(m) {
      const layer = L.geoJSON(m.geometry).addTo(measurementsLayer);
      layer.bindPopup(popupContent(m));
      addRow(m, layer);
      return layer;
    }

    initialMeasurements.forEach(renderMeasurement);

    async function deleteMeasurement(id, row, layer) {
      if (!confirm("Delete this measurement?")) return;
      const res = await fetch(`/measurements/${id}/delete/`, {
        method: "DELETE",
        headers: { "X-CSRFToken": getCookie("csrftoken") },
      });
      if (res.ok) {
        measurementsLayer.removeLayer(layer);
        row.remove();
        if (!tbody.children.length) {
          tbody.innerHTML =
            '<tr id="measurements-empty-row"><td colspan="5" class="text-center text-muted py-3">No measurements yet — draw on the map to add one.</td></tr>';
        }
      } else {
        const data = await res.json().catch(() => ({}));
        alert(data.error || "Could not delete measurement.");
      }
    }

    if (!canSave) return;

    const drawnItems = new L.FeatureGroup().addTo(map);
    const drawControl = new L.Control.Draw({
      draw: {
        polygon: { showArea: false },
        polyline: true,
        marker: true,
        circle: false,
        circlemarker: false,
        rectangle: false,
      },
      edit: false,
    });
    map.addControl(drawControl);

    const TYPE_BY_LAYER = { polyline: "distance", polygon: "area", marker: "point" };

    map.on(L.Draw.Event.CREATED, async (event) => {
      const measurementType = TYPE_BY_LAYER[event.layerType];
      if (!measurementType) return;

      const label = prompt("Label for this measurement (optional):") || "";
      const geometry = event.layer.toGeoJSON().geometry;

      const res = await fetch(createUrl, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRFToken": getCookie("csrftoken") },
        body: JSON.stringify({ measurement_type: measurementType, label, geometry }),
      });
      const data = await res.json();
      if (res.ok) {
        renderMeasurement(data);
      } else {
        alert(data.error || "Could not save measurement.");
      }
    });
  });
})();

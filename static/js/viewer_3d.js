import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

document.addEventListener("DOMContentLoaded", () => {
  const container = document.getElementById("viewer3d-container");
  if (!container) return;

  const config = document.getElementById("viewer3d-config").dataset;
  const statusEl = document.getElementById("viewer3d-status");
  const statsEl = document.getElementById("viewer3d-stats");

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x14181d);

  // Aspect is a placeholder -- corrected by the ResizeObserver below before
  // the first frame renders. Reading container.clientWidth/Height here
  // synchronously is unreliable: on first load the container can still be
  // 0x0 (layout not settled yet -- a stylesheet still loading, a web font
  // reflow, etc.), producing a broken/invisible render that only "fixes
  // itself" if something coincidentally fires a window resize event later
  // (e.g. opening DevTools, which is why that appears to "fix" it).
  const camera = new THREE.PerspectiveCamera(50, 1, 0.01, 1000);
  camera.position.set(3, 3, 3);

  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(window.devicePixelRatio);
  container.appendChild(renderer.domElement);

  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;

  scene.add(new THREE.AmbientLight(0xffffff, 0.7));
  const dirLight = new THREE.DirectionalLight(0xffffff, 0.9);
  dirLight.position.set(5, 10, 7);
  scene.add(dirLight);
  scene.add(new THREE.GridHelper(10, 10, 0x444444, 0x2a2a2a));

  // Fires immediately with the container's real current size as soon as
  // observe() is called (even if nothing has "changed" yet), and again for
  // any future size change -- window resize, fullscreen toggle, or a late
  // layout settle -- unlike a window "resize" listener, which only catches
  // the window itself resizing.
  const resizeObserver = new ResizeObserver((entries) => {
    const { width, height } = entries[0].contentRect;
    if (width === 0 || height === 0) return;
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    renderer.setSize(width, height);
  });
  resizeObserver.observe(container);

  function frameObject(object) {
    const box = new THREE.Box3().setFromObject(object);
    const size = box.getSize(new THREE.Vector3());
    const center = box.getCenter(new THREE.Vector3());
    const maxDim = Math.max(size.x, size.y, size.z) || 1;

    // Re-center the model itself at the origin -- don't just move the
    // camera to a huge offset. This is what actually fixes precision loss
    // with real-world/georeferenced coordinates.
    object.position.sub(center);

    camera.position.set(maxDim, maxDim, maxDim);
    camera.near = maxDim / 100;
    camera.far = maxDim * 100;
    camera.updateProjectionMatrix();

    controls.target.set(0, 0, 0);
    controls.minDistance = maxDim * 0.05;
    controls.maxDistance = maxDim * 20;
    controls.update();
  }

  const loader = new GLTFLoader();
  loader.load(
    config.modelUrl,
    (gltf) => {
      const model = gltf.scene;
      scene.add(model);
      frameObject(model);

      let meshes = 0;
      let vertices = 0;
      let triangles = 0;
      model.traverse((obj) => {
        if (obj.isMesh) {
          meshes += 1;
          const geometry = obj.geometry;
          const positionCount = geometry.attributes.position ? geometry.attributes.position.count : 0;
          vertices += positionCount;
          triangles += geometry.index ? geometry.index.count / 3 : positionCount / 3;
        }
      });

      if (statusEl) statusEl.remove();
      if (statsEl) {
        statsEl.textContent = `${meshes} mesh${meshes === 1 ? "" : "es"} · ${vertices} vertices · ${Math.round(triangles)} triangles`;
      }
    },
    undefined,
    (error) => {
      if (statusEl) {
        statusEl.textContent = "Failed to load 3D model.";
        statusEl.classList.add("text-danger");
      }
      console.error("GLTFLoader error:", error);
    }
  );

  const fullscreenBtn = document.getElementById("viewer3d-fullscreen");
  if (fullscreenBtn) {
    fullscreenBtn.addEventListener("click", () => {
      if (!document.fullscreenElement) {
        container.requestFullscreen().catch(() => {});
      } else {
        document.exitFullscreen();
      }
    });
  }

  function animate() {
    requestAnimationFrame(animate);
    controls.update();
    renderer.render(scene, camera);
  }
  animate();
});

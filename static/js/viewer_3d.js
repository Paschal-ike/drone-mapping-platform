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

  const camera = new THREE.PerspectiveCamera(50, container.clientWidth / container.clientHeight, 0.01, 1000);
  camera.position.set(3, 3, 3);

  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setSize(container.clientWidth, container.clientHeight);
  renderer.setPixelRatio(window.devicePixelRatio);
  container.appendChild(renderer.domElement);

  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;

  scene.add(new THREE.AmbientLight(0xffffff, 0.7));
  const dirLight = new THREE.DirectionalLight(0xffffff, 0.9);
  dirLight.position.set(5, 10, 7);
  scene.add(dirLight);
  scene.add(new THREE.GridHelper(10, 10, 0x444444, 0x2a2a2a));

  function frameObject(object) {
    const box = new THREE.Box3().setFromObject(object);
    const size = box.getSize(new THREE.Vector3());
    const center = box.getCenter(new THREE.Vector3());
    const maxDim = Math.max(size.x, size.y, size.z) || 1;
    camera.position.copy(center).add(new THREE.Vector3(maxDim, maxDim, maxDim));
    // near/1000 rather than /100: a near-clip plane scaled too coarsely to
    // an elongated model's largest dimension stops the camera from getting
    // close enough to see fine detail long before OrbitControls' own zoom
    // limit would -- the model just clips out of view instead.
    camera.near = maxDim / 1000;
    camera.far = maxDim * 100;
    camera.updateProjectionMatrix();
    controls.target.copy(center);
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

  function handleResize() {
    camera.aspect = container.clientWidth / container.clientHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(container.clientWidth, container.clientHeight);
  }
  window.addEventListener("resize", handleResize);
  container.addEventListener("fullscreenchange", handleResize);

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

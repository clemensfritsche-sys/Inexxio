/** Der Betrachter selbst – eine eigene Datei, damit three.js erst beim Klick lädt (scripts/model.ts). Gezeichnet wird nur, wenn sich etwas bewegt. */
import { AmbientLight, Box3, Color, DirectionalLight, Mesh, MeshStandardMaterial, PerspectiveCamera, Scene, Vector3, WebGLRenderer } from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';

export async function show(host: HTMLElement, url: string): Promise<void> {
  const { scene: model } = await new GLTFLoader().loadAsync(url);
  const scene = new Scene();
  model.traverse((o) => {
    if (!(o instanceof Mesh)) return;
    if (!o.geometry.getAttribute('normal')) o.geometry.computeVertexNormals();
    o.material = new MeshStandardMaterial({ color: new Color(0xc9ccd1), metalness: 0.15, roughness: 0.6, flatShading: true });
  });
  const box = new Box3().setFromObject(model);
  const size = box.getSize(new Vector3()).length() || 1;
  model.position.sub(box.getCenter(new Vector3()));
  const sun = new DirectionalLight(0xffffff, 2.4);
  sun.position.set(1, 1.6, 1.2);
  scene.add(model, new AmbientLight(0xffffff, 1.6), sun);

  const camera = new PerspectiveCamera(32, 1, size / 200, size * 20);
  camera.position.set(size * 1.1, size * 0.8, size * 1.4);
  const renderer = new WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  const draw = () => renderer.render(scene, camera);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enablePan = false;
  controls.minDistance = size * 0.4;
  controls.maxDistance = size * 4;
  controls.addEventListener('change', draw);
  const fit = () => {
    const { clientWidth: w, clientHeight: h } = host;
    if (!w || !h) return;
    renderer.setSize(w, h);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    draw();
  };
  new ResizeObserver(fit).observe(host);
  host.replaceChildren(renderer.domElement);
  fit();
}

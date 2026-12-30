/**
 * ►►► **Die Szene eines 3D-Modells** – Körper, Masse, Drehen, Anklicken (Three.js). ◄◄◄
 * Ohne React: `mount` gibt die Handgriffe zurück, die `components/erp/model-view` braucht –
 * wiederverwendbar an jeder Stelle (auch später auf der Website). Navigation wie im CAD:
 * `lib/model-controls`.
 * Ein Mass ist anklickbar über eine unsichtbare Hülle um seine Grafik (Linien sind zu dünn,
 * um sie zu treffen); bei mehreren Treffern gewinnt die kleinste Hülle.
 */
import type { ModelDim } from '@/types';
import type { Body } from '@/lib/model';

type Colors = { body: string; edge: string; dim: string; pick: string; bg: string };
export type Scene = {
  body: (b: Body) => { x: number; y: number; z: number };
  dims: (list: ModelDim[], marks: ModelDim[]) => void;
  mark: (chosen: string | null) => void;
  /** Masse und Hinweise ein- oder ausblenden – ausgeblendet sind sie auch nicht anklickbar. */
  showDims: (on: boolean) => void;
  /** Das ganze Modell wieder mittig ins Bild (auch Doppelklick). */
  fit: () => void;
  dispose: () => void;
};

export async function mount(el: HTMLElement, colors: Colors,
                            onPick: (id: string) => void): Promise<Scene> {
  const THREE = await import('three');
  const { cadControls } = await import('@/lib/model-controls');
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  // Die Fläche füllt den Rahmen – sonst zeigt ein Retina-Bildschirm (doppelte Pixel) sie doppelt
  // so gross und der Rahmen schneidet das Modell ab (`setSize(…, false)` setzt keine Grösse).
  Object.assign(renderer.domElement.style, { display: 'block', width: '100%', height: '100%' });
  el.appendChild(renderer.domElement);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(35, 1, 0.1, 1e6);
  camera.up.set(0, 0, 1);
  const sky = new THREE.HemisphereLight(0xffffff, 0x8a8f98, 2.2);
  scene.add(sky);
  const sun = new THREE.DirectionalLight(0xffffff, 1.4);
  scene.add(sun);
  const world = new THREE.Group();
  const annotations = new THREE.Group();
  scene.add(world, annotations);
  const hits: { id: string; box: InstanceType<typeof THREE.Mesh>; volume: number }[] = [];
  const looks = new Map<string, { mats: InstanceType<typeof THREE.LineBasicMaterial | typeof THREE.MeshBasicMaterial>[] }>();

  const size = () => {
    const w = el.clientWidth || 300;
    const h = el.clientHeight || 225;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  };
  const ro = new ResizeObserver(size);
  ro.observe(el);
  size();
  let frame = 0;
  const loop = () => { frame = requestAnimationFrame(loop); sun.position.copy(camera.position); renderer.render(scene, camera); };
  loop();

  /** **Einpassen**: die Mitte des Hüllquaders in die Bildmitte, das ganze Modell im Bild. Beim
   *  Laden schräg von vorn oben; danach behält es die Blickrichtung (wie «Zoom to fit» im CAD). */
  const frameAll = (keepView = false) => {
    const box = new THREE.Box3().setFromObject(world.children.length ? world : annotations);
    if (box.isEmpty()) return { x: 0, y: 0, z: 0 };
    const s = box.getSize(new THREE.Vector3());
    const c = box.getCenter(new THREE.Vector3());
    const r = Math.max(s.length() / 2, 1);
    // so weit weg, dass die Hüllkugel in die engere Richtung passt (Hochformat am Handy)
    const half = Math.min(camera.fov / 2, (Math.atan(Math.tan((camera.fov * Math.PI) / 360) * camera.aspect) * 180) / Math.PI);
    const dist = (r / Math.sin((half * Math.PI) / 180)) * 1.05;
    if (keepView) {
      const back = new THREE.Vector3(0, 0, 1).applyQuaternion(camera.quaternion);
      camera.position.copy(c).addScaledVector(back, dist);
    } else {
      camera.position.copy(c).add(new THREE.Vector3(1, -1.4, 0.9).normalize().multiplyScalar(dist));
      camera.lookAt(c);
    }
    camera.near = r / 100; camera.far = r * 100;
    camera.updateProjectionMatrix();
    return { x: s.x, y: s.y, z: s.z };
  };

  const click = clicker(THREE, renderer.domElement, camera, hits, (id) => { if (annotations.visible) onPick(id); });
  // Drehen um den angefassten Punkt: der Strahl trifft den Körper (nur Flächen, keine Kanten)
  const ray = new THREE.Raycaster();
  const hit = (x: number, y: number) => {
    const r = renderer.domElement.getBoundingClientRect();
    ray.setFromCamera(new THREE.Vector2(((x - r.left) / r.width) * 2 - 1, -((y - r.top) / r.height) * 2 + 1), camera);
    const faces = world.children.filter((o) => (o as { isMesh?: boolean }).isMesh);
    return ray.intersectObjects(faces, false)[0]?.point ?? null;
  };
  const middle = () => new THREE.Box3().setFromObject(world.children.length ? world : annotations)
    .getCenter(new THREE.Vector3());
  // Neben dem Körper: der Punkt auf dem Strahl, der so tief liegt wie die Mitte des Modells
  const aim = (x: number, y: number) => {
    const found = hit(x, y);
    if (found) return found;
    const forward = new THREE.Vector3(0, 0, -1).applyQuaternion(camera.quaternion);
    const plane = new THREE.Plane().setFromNormalAndCoplanarPoint(forward, middle());
    return ray.ray.intersectPlane(plane, new THREE.Vector3()) ?? middle();
  };
  const release = cadControls(THREE, renderer.domElement, camera, hit, middle, aim);
  const refit = () => { frameAll(true); };
  renderer.domElement.addEventListener('dblclick', refit);

  return {
    body(b) {
      // Mit Farben mehr Licht von überall, sonst ist Weiss grau
      if (b.some((m) => m.color)) { sky.groundColor.set(0xe0e3e8); sky.intensity = 2.6; }
      // Je Farbe aus dem CAD EIN Material; ein Teil ohne Farbe bekommt die des Hauses
      const mats = new Map<string, InstanceType<typeof THREE.MeshStandardMaterial>>();
      const look = (c: Body[number]['color']) => {
        const key = c?.join() ?? '';
        const mat = mats.get(key) ?? new THREE.MeshStandardMaterial({ color: c ? new THREE.Color(...c) : colors.body,
          metalness: 0.15, roughness: 0.75, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1 });
        mats.set(key, mat);
        return mat;
      };
      for (const m of b) {
        const g = new THREE.BufferGeometry();
        g.setAttribute('position', new THREE.BufferAttribute(m.position, 3));
        if (m.normal) g.setAttribute('normal', new THREE.BufferAttribute(m.normal, 3));
        g.setIndex(new THREE.BufferAttribute(m.index, 1));
        if (!m.normal) g.computeVertexNormals();
        world.add(new THREE.Mesh(g, look(m.color)));
        world.add(new THREE.LineSegments(new THREE.EdgesGeometry(g, 30),
          new THREE.LineBasicMaterial({ color: colors.edge })));
      }
      return frameAll();
    },
    dims(list, marks) {
      for (const d of [...list, ...marks]) {
        const mats = draw(THREE, annotations, d, colors.dim);
        looks.set(d.id, { mats });
        const box = new THREE.Box3();
        const pts = [...(d.lines ?? []), ...(d.tris ?? [])];
        for (let i = 0; i + 2 < pts.length; i += 3) box.expandByPoint(new THREE.Vector3(pts[i], pts[i + 1], pts[i + 2]));
        if (box.isEmpty() || !list.includes(d)) continue;
        box.expandByScalar(1.5);
        const s = box.getSize(new THREE.Vector3());
        const hull = new THREE.Mesh(new THREE.BoxGeometry(s.x, s.y, s.z), new THREE.MeshBasicMaterial({ visible: false }));
        hull.position.copy(box.getCenter(new THREE.Vector3()));
        annotations.add(hull);
        hits.push({ id: d.id, box: hull, volume: s.x * s.y * s.z });
      }
      if (!world.children.length) frameAll();
    },
    mark(chosen) {
      looks.forEach(({ mats }, id) => {
        const c = id === chosen ? colors.pick : colors.dim;
        mats.forEach((m) => m.color.set(c));
      });
    },
    showDims(on) { annotations.visible = on; },
    fit: refit,
    dispose() {
      cancelAnimationFrame(frame);
      ro.disconnect();
      click();
      release();
      renderer.domElement.removeEventListener('dblclick', refit);
      scene.traverse((o) => {
        const m = o as { geometry?: { dispose(): void }; material?: { dispose(): void } };
        m.geometry?.dispose(); m.material?.dispose();
      });
      renderer.dispose();
      renderer.domElement.remove();
    },
  };
}

type Three = typeof import('three');

/** Die Grafik eines Masses: Linien und Textflächen, beide in seiner Farbe. */
function draw(THREE: Three, into: InstanceType<Three['Group']>, d: ModelDim, color: string) {
  const mats: (InstanceType<Three['LineBasicMaterial']> | InstanceType<Three['MeshBasicMaterial']>)[] = [];
  if (d.lines?.length) {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(d.lines, 3));
    const m = new THREE.LineBasicMaterial({ color, depthTest: false });
    const o = new THREE.LineSegments(g, m);
    o.renderOrder = 2;
    into.add(o); mats.push(m);
  }
  if (d.tris?.length) {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(d.tris, 3));
    const m = new THREE.MeshBasicMaterial({ color, side: THREE.DoubleSide, depthTest: false });
    const o = new THREE.Mesh(g, m);
    o.renderOrder = 2;
    into.add(o); mats.push(m);
  }
  return mats;
}

/** Klick (nicht Ziehen) auf ein Mass → `onPick`. Gibt das Abmelden zurück. */
function clicker(THREE: Three, dom: HTMLElement, camera: InstanceType<Three['PerspectiveCamera']>,
                 hits: { id: string; box: InstanceType<Three['Mesh']>; volume: number }[],
                 onPick: (id: string) => void) {
  const ray = new THREE.Raycaster();
  let down: { x: number; y: number } | null = null;
  const press = (e: PointerEvent) => { down = { x: e.clientX, y: e.clientY }; };
  const release = (e: PointerEvent) => {
    if (!down || Math.hypot(e.clientX - down.x, e.clientY - down.y) > 5) { down = null; return; }
    down = null;
    const r = dom.getBoundingClientRect();
    ray.setFromCamera(new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1,
      -((e.clientY - r.top) / r.height) * 2 + 1), camera);
    const found = hits.filter((h) => ray.intersectObject(h.box).length > 0)
      .sort((a, b) => a.volume - b.volume)[0];
    if (found) onPick(found.id);
  };
  dom.addEventListener('pointerdown', press);
  dom.addEventListener('pointerup', release);
  return () => { dom.removeEventListener('pointerdown', press); dom.removeEventListener('pointerup', release); };
}

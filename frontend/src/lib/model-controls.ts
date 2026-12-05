/**
 * ►►► **Drehen, Schieben, Zoomen – wie im CAD** (Onshape). ◄◄◄
 *
 * - **Drehen** (linke Maustaste, ein Finger): um den Punkt, den man auf dem Körper anfasst – nicht
 *   um einen festen Ursprung. Daneben (ins Leere) dreht es um die Mitte des Modells. Hochachse ist Z.
 * - **Schieben** (rechte oder mittlere Taste, Shift + links, zwei Finger): das Modell folgt der Hand.
 * - **Zoomen** (Rad, zwei Finger auseinander): zum Punkt unter dem Zeiger hin – auch neben dem Körper
 *   (dann auf der Höhe der Modellmitte), nie zu einem festen Ursprung.
 * Kein Nachlaufen: das Bild steht, sobald die Hand steht. Gibt das Abmelden zurück.
 */
type Three = typeof import('three');
type V3 = InstanceType<Three['Vector3']>;

export function cadControls(THREE: Three, dom: HTMLElement, camera: InstanceType<Three['PerspectiveCamera']>,
                            hit: (x: number, y: number) => V3 | null, center: () => V3,
                            aim: (x: number, y: number) => V3) {
  const pointers = new Map<number, { x: number; y: number }>();
  let mode: 'rotate' | 'pan' | null = null;
  let pivot: V3 = new THREE.Vector3();
  let pinch = 0;
  const up = new THREE.Vector3(0, 0, 1);

  const rotate = (dx: number, dy: number) => {
    const k = Math.PI / Math.max(dom.clientHeight, 200);
    const right = new THREE.Vector3(1, 0, 0).applyQuaternion(camera.quaternion);
    const q = new THREE.Quaternion().setFromAxisAngle(up, -dx * k)
      .multiply(new THREE.Quaternion().setFromAxisAngle(right, -dy * k));
    camera.position.sub(pivot).applyQuaternion(q).add(pivot);
    camera.quaternion.premultiply(q);
  };
  const pan = (dx: number, dy: number) => {
    const dist = camera.position.distanceTo(pivot);
    const s = (2 * dist * Math.tan((camera.fov * Math.PI) / 360)) / Math.max(dom.clientHeight, 1);
    const right = new THREE.Vector3(1, 0, 0).applyQuaternion(camera.quaternion).multiplyScalar(-dx * s);
    const top = new THREE.Vector3(0, 1, 0).applyQuaternion(camera.quaternion).multiplyScalar(dy * s);
    camera.position.add(right).add(top);
    pivot.add(right).add(top);
  };
  const zoom = (x: number, y: number, factor: number) => {
    const towards = aim(x, y);
    const next = camera.position.clone().lerp(towards, 1 - factor);
    if (next.distanceTo(towards) > camera.near * 2) camera.position.copy(next);
  };

  const down = (e: PointerEvent) => {
    dom.setPointerCapture(e.pointerId);
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pointers.size === 2) { mode = 'pan'; pinch = spread(); return; }
    mode = e.button === 1 || e.button === 2 || e.shiftKey ? 'pan' : 'rotate';
    pivot = mode === 'rotate' ? (hit(e.clientX, e.clientY) ?? center()) : aim(e.clientX, e.clientY);
  };
  const move = (e: PointerEvent) => {
    const last = pointers.get(e.pointerId);
    if (!last || !mode) return;
    const dx = e.clientX - last.x;
    const dy = e.clientY - last.y;
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pointers.size === 2) {
      const now = spread();
      const mid = middle();
      if (pinch > 0 && now > 0) zoom(mid.x, mid.y, pinch / now);
      pinch = now;
      pan(dx / 2, dy / 2);
      return;
    }
    if (mode === 'rotate') rotate(dx, dy); else pan(dx, dy);
  };
  const lift = (e: PointerEvent) => {
    pointers.delete(e.pointerId);
    if (pointers.size === 0) mode = null;
    else if (pointers.size === 1) { mode = 'rotate'; pinch = 0; }
  };
  const wheel = (e: WheelEvent) => {
    e.preventDefault();
    zoom(e.clientX, e.clientY, Math.pow(0.999, -e.deltaY));
  };
  const spread = () => {
    const [a, b] = [...pointers.values()];
    return a && b ? Math.hypot(a.x - b.x, a.y - b.y) : 0;
  };
  const middle = () => {
    const [a, b] = [...pointers.values()];
    return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
  };
  const menu = (e: Event) => e.preventDefault();

  dom.addEventListener('pointerdown', down);
  dom.addEventListener('pointermove', move);
  dom.addEventListener('pointerup', lift);
  dom.addEventListener('pointercancel', lift);
  dom.addEventListener('wheel', wheel, { passive: false });
  dom.addEventListener('contextmenu', menu);
  return () => {
    dom.removeEventListener('pointerdown', down);
    dom.removeEventListener('pointermove', move);
    dom.removeEventListener('pointerup', lift);
    dom.removeEventListener('pointercancel', lift);
    dom.removeEventListener('wheel', wheel);
    dom.removeEventListener('contextmenu', menu);
  };
}

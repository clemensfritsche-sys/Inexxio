/**
 * ►►► **Das 3D-Modell (STEP) im Browser** – Körper aus OpenCascade, Masse vom Server. ◄◄◄
 *
 * Der Körper (B-Rep → Dreiecke) entsteht hier mit OpenCascade (`occt-import-js`, ~8 MB, erst
 * geladen, wenn jemand ein Modell öffnet – `scripts/vendor-occt.mjs`). Die Masse und ihre Grafik
 * liest der Server (`domain/step`, `GET …/documents/{nr}/model`) – EIN Leser, nie ein zweiter
 * hier. Alles in mm. Three.js kommt ebenso erst mit dem ersten Modell (`import()`).
 */
import { formatQuantityNumber } from '@/lib/utils';

/** Wo OpenCascade liegt – die Version im Namen (Cache); derselbe Name in `scripts/vendor-occt.mjs`. */
const OCCT = '/vendor/occt-import-js-0.0.23/';
const STEP_MIME = 'model/step';

/** Ist das ein 3D-Modell? Gespeichert sagt es die Sorte, im Entwurf der Name der Datei. */
export const isStep = (mime: string, filename?: string | null) =>
  mime === STEP_MIME || /\.(step|stp)$/i.test(filename ?? '');

type OcctMesh = {
  attributes: { position: { array: number[] }; normal?: { array: number[] } };
  index: { array: number[] };
  color?: [number, number, number];
};
type Occt = { ReadStepFile: (buf: Uint8Array, params: unknown) => { success: boolean; meshes: OcctMesh[] } };

let occt: Promise<Occt> | null = null;
function loadOcct(): Promise<Occt> {
  if (occt) return occt;
  occt = new Promise<Occt>((resolve, reject) => {
    const w = window as unknown as { occtimportjs?: (o: unknown) => Promise<Occt> };
    const start = () => w.occtimportjs!({ locateFile: (f: string) => OCCT + f }).then(resolve, reject);
    if (w.occtimportjs) { start(); return; }
    const s = document.createElement('script');
    s.src = `${OCCT}occt-import-js.js`;
    s.async = true;
    s.onload = start;
    s.onerror = () => reject(new Error('OpenCascade lässt sich nicht laden'));
    document.head.appendChild(s);
  }).catch((e) => { occt = null; throw e; });
  return occt;
}

/** `color`: die Farbe des Teils aus dem CAD, linear (so gibt sie OpenCascade, so will sie Three.js); `null` = keine gesetzt. */
export type Body = { position: Float32Array; normal: Float32Array | null; index: Uint32Array;
  color: [number, number, number] | null }[];

/** **Der Körper** – je Fläche des Modells ein Netz aus Dreiecken, in mm. */
export async function readBody(bytes: ArrayBuffer, linearDeflection = 0.001, angularDeflection = 0.5): Promise<Body> {
  const lib = await loadOcct();
  const out = lib.ReadStepFile(new Uint8Array(bytes), {
    linearUnit: 'millimeter', linearDeflectionType: 'bounding_box_ratio',
    linearDeflection, angularDeflection,
  });
  if (!out.success) throw new Error('Die Datei lässt sich nicht als Körper lesen');
  return out.meshes.map((m) => ({
    position: new Float32Array(m.attributes.position.array),
    normal: m.attributes.normal ? new Float32Array(m.attributes.normal.array) : null,
    index: new Uint32Array(m.index.array),
    color: m.color ?? null,
  }));
}

/** So viel darf ein Modell auf der Website wiegen (`services/sales.MODEL_MAX`). */
const GLB_MAX = 1_500_000;

/**
 * ►► **Das grobe Modell für Website und Geräteseite** ◄◄ – nur die Hülle aus Dreiecken als GLB: keine Masse, keine Namen, kein STEP.
 * Zuerst fein, dann immer gröber, bis es ins Handynetz passt. Im STEP zeigt z nach oben, im GLB y, und dort sind es Meter.
 */
export async function toWebModel(bytes: ArrayBuffer): Promise<{ file: Blob; body: Body }> {
  for (const [linear, angular] of [[0.003, 0.5], [0.008, 0.8], [0.02, 1.1], [0.05, 1.5]]) {
    // Ohne Farben: die Ansicht vor dem Freigeben zeigt, was hinausgeht (`toGlb` schreibt nur die Form)
    const body = (await readBody(bytes, linear, angular)).map((m) => ({ ...m, color: null }));
    const file = await toGlb(body);
    if (file.size <= GLB_MAX) return { file, body };
  }
  throw new Error('Das Modell ist auch grob gerechnet zu gross für das Handynetz. Bitte in Onshape vereinfachen');
}

/** Dreiecke → GLB, alles in EINEM Netz, gemeinsame Ecken nur einmal. */
export async function toGlb(body: Body): Promise<Blob> {
  const THREE = await import('three');
  const { mergeGeometries, mergeVertices } = await import('three/examples/jsm/utils/BufferGeometryUtils.js');
  const { GLTFExporter } = await import('three/examples/jsm/exporters/GLTFExporter.js');
  const parts = body.map((m) => {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(m.position, 3));
    g.setIndex(new THREE.BufferAttribute(m.index, 1));
    return g;
  });
  const whole = mergeVertices(mergeGeometries(parts), 0.01);
  whole.rotateX(-Math.PI / 2).scale(0.001, 0.001, 0.001);
  const out = await new GLTFExporter().parseAsync(new THREE.Mesh(whole, new THREE.MeshStandardMaterial()), { binary: true });
  return new Blob([out as ArrayBuffer], { type: 'model/gltf-binary' });
}

/** «120 × 80 × 15 mm» – das Hüllmass aus dem Körper. */
export function envelope(size: { x: number; y: number; z: number }): string {
  const n = (v: number) => formatQuantityNumber(Math.round(v * 10) / 10, 1);
  return `${n(size.x)} × ${n(size.y)} × ${n(size.z)} mm`;
}

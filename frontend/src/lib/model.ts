/**
 * ►►► **Das 3D-Modell (STEP) im Browser** – Körper aus OpenCascade, Masse vom Server. ◄◄◄
 *
 * Der Körper (B-Rep → Dreiecke) entsteht hier mit OpenCascade (`occt-import-js`, ~8 MB, erst
 * geladen, wenn jemand ein Modell öffnet – `scripts/vendor-occt.mjs`). Die Masse und ihre Grafik
 * liest der Server (`domain/step`, `GET …/documents/{nr}/model`) – EIN Leser, nie ein zweiter
 * hier. Alles in mm. Three.js kommt ebenso erst mit dem ersten Modell (`import()`).
 */
import { formatQuantityNumber } from '@/lib/utils';
import { ISO_2768_M } from '@/lib/vocab';

/** Wo OpenCascade liegt – die Version im Namen (Cache); derselbe Name in `scripts/vendor-occt.mjs`. */
export const OCCT = '/vendor/occt-import-js-0.0.23/';
export const STEP_MIME = 'model/step';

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

export type Body = { position: Float32Array; normal: Float32Array | null; index: Uint32Array }[];

/** **Der Körper** – je Fläche des Modells ein Netz aus Dreiecken, in mm. */
export async function readBody(bytes: ArrayBuffer): Promise<Body> {
  const lib = await loadOcct();
  const out = lib.ReadStepFile(new Uint8Array(bytes), {
    linearUnit: 'millimeter', linearDeflectionType: 'bounding_box_ratio',
    linearDeflection: 0.001, angularDeflection: 0.5,
  });
  if (!out.success) throw new Error('Die Datei lässt sich nicht als Körper lesen');
  return out.meshes.map((m) => ({
    position: new Float32Array(m.attributes.position.array),
    normal: m.attributes.normal ? new Float32Array(m.attributes.normal.array) : null,
    index: new Uint32Array(m.index.array),
  }));
}

/** «120 × 80 × 15 mm» – das Hüllmass aus dem Körper. */
export function envelope(size: { x: number; y: number; z: number }): string {
  const n = (v: number) => formatQuantityNumber(Math.round(v * 10) / 10, 1);
  return `${n(size.x)} × ${n(size.y)} × ${n(size.z)} mm`;
}


/** ± nach ISO 2768-m (Tabelle vom Server, `domain/step.ISO_2768_M`) – über 4000 mm die letzte Stufe. */
export function generalTolerance(value: number): number {
  const row = ISO_2768_M.find(([upto]) => Math.abs(value) <= upto) ?? ISO_2768_M[ISO_2768_M.length - 1];
  return row[1];
}

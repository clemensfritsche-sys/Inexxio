/**
 * ►►► Ein 3D-Modell auf der Website (components/Model3d). ◄◄◄ Es ist die grobe Hülle, die das ERP aus dem STEP rechnet und ein
 * Mensch freigibt. three.js lädt erst beim Klick; scheitert etwas, bleibt das Bild stehen und der Knopf sagt es.
 */
export function initModel(root: ParentNode, url: string | null): void {
  const box = root.querySelector<HTMLElement>('[data-model]');
  if (!box) return;
  box.hidden = !url;
  if (!url) return;
  const view = box.querySelector<HTMLElement>('[data-model-view]')!;
  const button = box.querySelector<HTMLButtonElement>('[data-model-open]')!;
  const word = button.querySelector('span')!;
  let ready = false;
  button.addEventListener('click', async () => {
    if (!view.hidden) { view.hidden = true; button.setAttribute('aria-pressed', 'false'); word.textContent = button.dataset.open ?? ''; return; }
    button.disabled = true;
    view.hidden = false;
    try {
      if (!ready) { await (await import('./model-view')).show(view, url); ready = true; }
      button.setAttribute('aria-pressed', 'true');
      word.textContent = button.dataset.close ?? '';
    } catch {
      view.hidden = true;
      word.textContent = box.dataset.failed ?? '';
    } finally { button.disabled = false; }
  });
}

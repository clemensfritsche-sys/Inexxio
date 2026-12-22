/** ►► **Eine Datei vom Server auf dem Gerät speichern** ◄◄ – unter ihrem Namen, sonst unter `fallback`. */
export function saveFile(file: Blob, fallback: string): void {
  const url = URL.createObjectURL(file);
  const a = document.createElement('a');
  a.href = url;
  a.download = file instanceof File ? file.name : fallback;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

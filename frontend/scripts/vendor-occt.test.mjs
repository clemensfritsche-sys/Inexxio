import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

// Der Betrachter lädt OpenCascade unter dem Namen, den der Build ablegt – stehen zwei
// verschiedene da, sähe niemand den Körper eines 3D-Modells.
test('Betrachter und Build nennen denselben OpenCascade-Ordner', () => {
  const name = (src) => src.match(/OCCT = '([^']+)'/)?.[1];
  const script = name(readFileSync(new URL('./vendor-occt.mjs', import.meta.url), 'utf8'));
  const lib = name(readFileSync(new URL('../src/lib/model.ts', import.meta.url), 'utf8'));
  assert.ok(script && script === lib, `${script} ≠ ${lib}`);
  const pkg = JSON.parse(readFileSync(new URL('../package.json', import.meta.url), 'utf8'));
  assert.ok(script.includes(pkg.dependencies['occt-import-js']), 'Version im Namen = Version im Paket');
});

/**
 * **Ein Link führt nur ins Web** – `http://` oder `https://`, sonst ist es Text. Ein
 * `javascript:`- oder `data:`-Wert liefe als Link beim Klick im ERP (`detail-frame.ReadField`).
 */
export function webHref(value: string | null | undefined): string | null {
  const v = value?.trim();
  return v && /^https?:\/\/[^\s/]/i.test(v) ? v : null;
}

/** Eine Telefonnummer als Link – ohne die Abstände, die sie nur lesbar machen. */
export const telHref = (phone: string): string => `tel:${phone.replace(/[^\d+]/g, '')}`;

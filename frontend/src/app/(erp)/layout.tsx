import type { Viewport } from 'next';
import { ErpShell } from '@/components/erp/erp-shell';

/** Bis unter die Ränder des Geräts – erst so sagt der Browser, wie gross sie sind (`env(safe-area-inset-*)`, U58). */
export const viewport: Viewport = { width: 'device-width', initialScale: 1, viewportFit: 'cover' };

export default function ERPLayout({ children }: { children: React.ReactNode }) {
  // Um alles – auch um die Anmeldung und das Laden: `.erp-root` sagt dem Stylesheet, dass hier das ERP ist (kein Fuss).
  return <div className="erp-root"><ErpShell>{children}</ErpShell></div>;
}

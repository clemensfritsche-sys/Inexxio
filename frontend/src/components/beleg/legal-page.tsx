'use client';

import { useEffect, useState } from 'react';
import { api, assetUrl } from '@/lib/api';
import { currentLang, useT, type T } from '@/lib/lang';
import { Paper, StageWord } from './paper';
import css from './beleg.module.css';

type LegalKind = 'agb' | 'datenschutz' | 'impressum';

/** Das grosse Wort und der Name des Papiers je Rechtstext. */
const words = (t: T): Record<LegalKind, { word: string; label: string }> => ({
  agb: { word: t('AGB'), label: t('Allgemeine Geschäftsbedingungen') },
  datenschutz: { word: t('Datenschutz'), label: t('Datenschutzerklärung') },
  impressum: { word: t('Impressum'), label: t('Impressum') },
});

/**
 * ►►► **Ein Rechtstext als A4-Dokument** – AGB, Datenschutz, Impressum: dieselbe Seite,
 * dieselbe Vorlage wie jeder Beleg, so wie der Server sie rendert
 * (`GET /public/legal/{kind}`). ◄◄◄
 *
 * AGB und Datenschutz sind Dokumente der Gesellschaft (die AGB die der Gesellschaft zum Land
 * des Besuchers); Name, Anschrift und Kontakt setzt das ERP ein. Das Papier ist in A4-Seiten geteilt – der Download ergibt genau
 * diese Seiten.
 *
 * **In einer anderen Sprache** (`?lang=`) steht die Übersetzung da, wenn es die genau dieses Texts gibt (`legal.translation`);
 * massgebend ist der deutsche Text, ein Klick zeigt ihn. Gibt es keine, sagt die Seite das und zeigt Deutsch.
 */
export function LegalPage({ kind }: { kind: LegalKind }) {
  const t = useT();
  const [text, setText] = useState<Awaited<ReturnType<typeof api.publicLegal>> | null>(null);
  const [failed, setFailed] = useState(false);
  /** Der deutsche Text, obwohl die Seite eine andere Sprache spricht. */
  const [german, setGerman] = useState(false);
  const { word, label } = words(t)[kind];
  const html = text?.html ?? null;
  const url = text?.url ?? null;

  useEffect(() => {
    let dead = false;
    api.publicLegal(kind, german ? 'de' : currentLang())
      .then((a) => { if (!dead) { setText(a); setFailed(false); } })
      .catch(() => { if (!dead) setFailed(true); });
    return () => { dead = true; };
  }, [kind, german]);

  return (
    <div className={`${css.page} ${html || url ? '' : css.loading}`}>
      <StageWord word={text?.word ?? word} />
      {text && currentLang() !== 'de' && (
        <div className={css.acts}>
          {german || text.language !== 'de'
            ? <button type="button" className={css.link} onClick={() => setGerman(!german)}>
              {german ? t('Übersetzung zeigen') : t('Deutsche Fassung zeigen, sie ist massgebend')}</button>
            : <span className={css.ask}>{t('Diesen Text gibt es zurzeit nur auf Deutsch.')}</span>}
        </div>
      )}
      {html && <Paper html={html} label={label} />}
      {/* Ein Rechtstext, der kein Text aus der Vorlage ist (ein PDF), steht, wie er ist. */}
      {!html && url && (
        <div className={css.wrap}>
          <iframe title={label} src={assetUrl(url)}
            style={{ width: '100%', aspectRatio: '210 / 297', border: '1px solid var(--border-1)', background: '#fff' }} />
        </div>
      )}
      {failed && (
        <div className={css.wrap}>
          <div className={css.note} role="alert">
            <h2 className={css.noteTitle}>{t('{label} lässt sich gerade nicht laden.', { label })}</h2>
            <p className={css.noteText}>{t('Bitte laden Sie die Seite in einem Moment neu.')}</p>
          </div>
        </div>
      )}
    </div>
  );
}

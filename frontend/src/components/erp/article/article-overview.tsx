'use client';

import { Boxes, Layers, LayoutDashboard, ShieldCheck, Truck } from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import type { ArticleForm } from '@/lib/article-draft';
import { qk } from '@/lib/queries';
import { formatQuantityNumber } from '@/lib/utils';
import { ARTICLE_WORDS } from '@/lib/vocab';
import { NOTHING } from '@/lib/when';
import { WORDS } from '@/lib/words';
import type { Article, Stock } from '@/types';
import { Card } from '@/components/erp/detail-frame';
import { ObjId } from '@/components/erp/obj-id';
import { Jump } from '@/components/erp/overview-ui';
import { Skeleton } from '@/components/erp/skeleton';

/** So viele Striche hat ein Anteil. */
const TICKS = 40;
const qty = (v: string | number) => formatQuantityNumber(Number(v), 3);

/**
 * ►►► **Der Anfang der Seite eines Artikels – die schwarze Kachel** (Kachelseite). ◄◄◄ Wie viel frei bei uns liegt, welche
 * Fassung gilt, wie nah der Mindestbestand ist. **Nur Auskunft**: jede Zahl kommt aus der Abfrage des Abschnitts «Bestand»
 * bzw. vom Artikel, ein Klick springt dorthin.
 */
export function ArticleOverview({ article }: { article: Article }) {
  const id = article.object_id;
  const { data: s, error } = useQuery({
    queryKey: qk.stock(id), queryFn: ({ signal }) => api.articleStock(id, { signal }), meta: { what: 'Bestand' },
  });
  const supply = useQuery({
    queryKey: qk.supply(id), queryFn: ({ signal }) => api.articleSupply(id, { signal }), meta: { what: 'Ware fehlt' },
  }).data;
  const coming = (supply?.coming ?? []).reduce((n, c) => n + Number(c.quantity), 0);
  const valid = article.versions.find((v) => v.version_nr === article.version_nr);
  const count = article.versions.length;
  return (
    <Card title="Überblick" icon={LayoutDashboard} jump dark>
      <div className="erp-duo">
        {s
          ? <div><span className="erp-big">{qty(s.free)}</span><span className="erp-lab">{s.unit} frei bei uns</span></div>
          : error ? <span className="erp-lab">{error.message}</span> : <Skeleton lines={2} />}
        <div><span className="erp-big">{valid?.n ?? NOTHING}</span>
          <span className="erp-lab">{valid ? `gültige ${WORDS.version}` : `keine gültige ${WORDS.version}`}</span></div>
      </div>
      {s && <Level s={s} />}
      <Lineage article={article} />
      <div className="erp-goes">
        {s && <Jump icon={Boxes} to="bestand" value={String(s.pieces.length)} word={s.pieces.length === 1 ? 'Stück' : 'Stücke'} />}
        {coming > 0 && <Jump icon={Truck} to="bestand" value={qty(coming)} word={`${supply?.unit ?? ''} unterwegs`} />}
        <Jump icon={Layers} to="fassungen" value={String(count)} word={count === 1 ? WORDS.version : `${WORDS.version}en`} />
        {coming === 0 && <Jump icon={ShieldCheck} to="stammdaten" value={article.warranty_months ? String(article.warranty_months) : 'Keine'}
          word={article.warranty_months ? 'Monate Garantie' : 'Garantie'} />}
      </div>
    </Card>
  );
}

/** Wie nah der Bestand am Mindestbestand ist – nur, wo einer gesetzt ist. */
function Level({ s }: { s: Stock }) {
  const min = Number(s.min_stock ?? 0);
  if (!(min > 0)) return null;
  const on = Math.round(Math.min(1, Number(s.free) / min) * TICKS);
  return (
    <div>
      <div className="erp-ticks" aria-hidden>{Array.from({ length: TICKS }, (_, i) => <i key={i} className={i < on ? 'is-on' : undefined} />)}</div>
      <span className="erp-lab">{s.below ? 'Unter' : 'Über'} dem Mindestbestand von {qty(min)} {s.unit}</span>
    </div>
  );
}

/** «Ersetzt …» und «Ersetzt durch …» (R20) – der Weg zum Vorgänger und Nachfolger. */
function Lineage({ article }: { article: Article }) {
  if (!article.replaces && !article.replaced_by) return null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6, fontSize: 14, color: 'var(--fg-2)' }}>
      {article.replaced_by && (
        <span>Ersetzt durch <ObjId value={article.replaced_by.object_id} /> {article.replaced_by.name}</span>
      )}
      {article.replaces && <span>Ersetzt <ObjId value={article.replaces.object_id} /> {article.replaces.name}</span>}
    </div>
  );
}

const W = ARTICLE_WORDS.fields;

/**
 * ►► **Vor der ersten Fassung** – die schwarze Kachel sagt, was noch fehlt, statt leerer Zahlen: der Name, die drei
 * Pflichtwahlen (R9), bei Stück das 3D-Modell, dann die Freigabe. Dieselbe Kachel im Entwurf (`form` fehlt: es gibt den Artikel noch nicht). ◄◄
 */
export function ArticleStart({ article, name, form }: { article?: Article; name: string; form?: ArticleForm }) {
  const steps: [string, boolean][] = [
    [form ? 'Name' : 'Name und Anlegen', !!form && !!name.trim()],
    [W.trace, form?.trace != null], [W.safety, form?.safety != null], [W.maturity, form?.maturity != null],
    ...(!form || form.unit in ARTICLE_WORDS.body ? [[W.step, form?.step != null] as [string, boolean]] : []),
    [`${WORDS.version} 1 freigeben`, false],
  ];
  const now = steps.findIndex(([, done]) => !done);
  return (
    <Card title="Überblick" icon={LayoutDashboard} dark>
      <span className="erp-lab">Gültig ist der Artikel mit der ersten {WORDS.version}.</span>
      {article && <Lineage article={article} />}
      <ol className="erp-steps">
        {steps.map(([word, done], i) => (
          <li key={word} className={done ? 'is-done' : i === now ? 'is-now' : undefined} aria-current={i === now ? 'step' : undefined}>
            <u>{i + 1}</u>{word}</li>))}
      </ol>
    </Card>
  );
}

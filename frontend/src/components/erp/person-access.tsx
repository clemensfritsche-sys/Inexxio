'use client';

/**
 * ►►► **Der Zugang einer Person – EIN Bauteil für Konto und ERP** (wie `AddressBook`). ◄◄◄
 *
 * Ihre **Passkeys** (Name, hinzugefügt, zuletzt benutzt, «Entfernen») und ihre **Verbindungen mit
 * Claude** (Client, erlaubt, zuletzt benutzt, «Trennen»). Dieselben Dienste dahinter
 * (`services/passkey`, `services/mcp`); `owner`: `null` = die eigene Person (Konto), sonst ihre
 * Objektnummer (ERP – nur sie selbst und der Admin, `policy` «person.access»).
 *
 * **Einen Passkey einrichten** und **Claude verbinden** kann nur die Person selbst, auf ihrem Gerät
 * bzw. in ihrem Claude – darum stehen diese Wege nur im Konto (`owner === null`); das ERP sagt es.
 *
 * **Überall abmelden** (`SignOutEverywhere`, `services/sessions`) beendet jede Anmeldung und jede Verbindung mit
 * Claude; Passkeys bleiben, darum verlangt der Dialog, unbekannte zuerst zu entfernen.
 *
 * **Offen** ist eine Verbindung, solange sie nicht getrennt und zuletzt vor höchstens 30 Tagen
 * benutzt ist (`mcp._OPEN`) – was älter ist, steht nicht mehr da.
 */

import { useEffect, useState, type ElementType, type ReactNode } from 'react';
import { Fingerprint, LogOut, Plus, Sparkles, Trash2, Unlink } from 'lucide-react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { registerPasskey, passkeySupported, isPasskeyCancellation } from '@/lib/passkey';
import { day, when } from '@/lib/when';
import { useT, withLang } from '@/lib/lang';
import { errorText, useAction } from '@/lib/use-action';
import type { McpGrant, Passkey } from '@/types';
import { SEP } from '@/lib/words';
import { Dialog } from '@/components/erp/controls';

interface Props {
  /** `null` = die eigene Person (Konto), sonst ihre Objektnummer (ERP). */
  owner: number | null;
}

const keyOf = (owner: number | null, what: 'passkeys' | 'mcp') =>
  owner == null ? ['me', what] as const : qk.access(owner, what);

/** Eine Zeile als graue Karte (Gestaltung des Kontos, auch im ERP): Symbol, Wort, Angaben – und
 *  die eine Aktion. */
function Row({ icon: Icon, tag, title, meta, action, onAct, actIcon: ActIcon }: {
  icon: ElementType; tag: string; title: ReactNode; meta: string; action: string;
  onAct: () => void; actIcon: ElementType;
}) {
  return (
    <div className="kt-card">
      <span className="kt-card-ic is-red"><Icon aria-hidden /></span>
      <div style={{ flex: 1, minWidth: 0 }}>
        <span className="kt-card-tag">{tag}</span>
        <div className="kt-card-text">{title}<small>{meta}</small></div>
      </div>
      <button type="button" className="kt-round" onClick={onAct} aria-label={action} data-tip={action}>
        <ActIcon size={16} />
      </button>
    </div>
  );
}

/** ►► **Die Passkeys einer Person.** ◄◄ Im Konto dazu «Passkey hinzufügen» (nur auf dem eigenen Gerät). */
export function PasskeyList({ owner }: Props) {
  const qc = useQueryClient();
  const key = keyOf(owner, 'passkeys');
  const query = useQuery({ queryKey: key, queryFn: () => api.listPasskeys(owner), meta: { what: 'Passkeys' } });
  const passkeys: Passkey[] = query.data ?? [];
  const setPasskeys = (next: (rows: Passkey[]) => Passkey[]) =>
    qc.setQueryData<Passkey[]>(key, (rows = []) => next(rows));
  const [supported, setSupported] = useState(true);
  const t = useT();
  const { busy: adding, error, setError, run } = useAction(t('Passkey konnte nicht hinzugefügt werden.'));
  useEffect(() => { setSupported(passkeySupported()); }, []);

  async function add() {
    if (adding) return;
    await run(async () => {
      const created = await registerPasskey();       // Name vergibt der Server (durchnummeriert)
      setPasskeys((rows) => [created, ...rows]);
    }, (err) => { if (isPasskeyCancellation(err)) setError(null); });   // Abbruch ist kein Fehler
  }

  async function remove(id: number) {
    setError(null);
    const before = passkeys;
    setPasskeys((rows) => rows.filter((p) => p.id !== id));
    try {
      await api.deletePasskey(owner, id);
    } catch (err: unknown) {
      setPasskeys(() => before);
      setError(errorText(err, t('Passkey konnte nicht entfernt werden.')));
    }
  }

  const self = owner == null;
  const empty = !query.isPending && passkeys.length === 0;
  return (
    <>
      {error && <p className="kt-note is-error">{error}</p>}
      {query.isPending ? <p className="kt-note">{t('Passkeys werden geladen…')}</p>
        : empty ? (
          <div className="kt-card">
            <span className="kt-card-ic is-red"><Fingerprint aria-hidden /></span>
            <div className="kt-card-text" style={{ flex: 1 }}>
              {t('Noch kein Passkey')}
              <small>{t('Melden Sie sich mit Face ID, Touch ID oder Windows Hello an – ohne E-Mail-Link. Ein Passkey verlässt Ihr Gerät nie.')}</small>
            </div>
          </div>
        )
        : passkeys.map((pk) => (
          <Row key={pk.id} icon={Fingerprint}
            tag={pk.backed_up ? t('Passkey, synchronisiert') : 'Passkey'} title={pk.device_name || 'Passkey'}
            // Ein Tag – in jeder Sprache des Kontos lesbar.
            meta={t('Hinzugefügt am {tag}', { tag: day(pk.created_at) })
              + (pk.last_used_at ? `${SEP}${t('zuletzt benutzt am {tag}', { tag: day(pk.last_used_at) })}` : '')}
            action={t('Passkey entfernen')} actIcon={Trash2} onAct={() => void remove(pk.id)} />
        ))}
      {!self ? (
        <p className="kt-note">Einen Passkey richtet die Person selbst im Konto ein – auf ihrem Gerät, das ihn nie verlässt.</p>
      ) : !supported ? (
        <p className="kt-note">{t('Dieser Browser unterstützt keine Passkeys. Bitte einen aktuellen Browser verwenden.')}</p>
      ) : empty ? (
        <button type="button" className="kt-pill" onClick={add} disabled={adding} style={{ alignSelf: 'flex-start' }}>
          <Fingerprint size={16} aria-hidden />{adding ? t('Wird erstellt…') : t('Passkey einrichten')}
        </button>
      ) : !query.isPending && (
        <button type="button" className="kt-add" onClick={add} disabled={adding}>
          <Plus size={16} aria-hidden />{adding ? t('Wird erstellt…') : t('Passkey hinzufügen')}
        </button>
      )}
    </>
  );
}

/** ►► **Die Verbindungen einer Person mit Claude** – je erlaubtem Client eine, mit «Trennen». ◄◄
 *  Im Konto (`self`) davor die Adresse, mit der man Claude verbindet. Gelesen wird immer am
 *  Datensatz der Person (`owner` = ihre Objektnummer), auch im Konto. */
export function ClaudeList({ owner, self = false }: { owner: number; self?: boolean }) {
  const qc = useQueryClient();
  const key = qk.access(owner, 'mcp');
  const grants: McpGrant[] = useQuery({
    queryKey: key, queryFn: () => api.mcpGrants(owner), meta: { what: 'Verbindungen mit Claude' },
  }).data ?? [];
  const [error, setError] = useState('');

  const cut = async (id: number) => {
    setError('');
    try { qc.setQueryData(key, await api.revokeMcpGrant(owner, id)); } catch (e) { setError(errorText(e)); }
  };

  return (
    <>
      {self && (
        <div className="kt-card">
          <span className="kt-card-ic"><Sparkles aria-hidden /></span>
          <div className="kt-card-text" style={{ flex: 1, minWidth: 0 }}>
            Claude mit dem ERP verbinden
            <small>In Claude unter Connectors «Eigenen Connector hinzufügen» mit dieser Adresse: <code>{`${window.location.origin}/api/v1/mcp`}</code></small>
          </div>
        </div>
      )}
      {error && <p className="kt-note is-error">{error}</p>}
      {grants.map((g) => (
        <Row key={g.id} icon={Sparkles} tag="Verbunden" title={g.client}
          meta={`Erlaubt ${when(g.at)}${SEP}zuletzt benutzt ${when(g.used)}`}
          action="Trennen" actIcon={Unlink} onAct={() => void cut(g.id)} />
      ))}
      {!self && grants.length === 0 && <p className="kt-note">Kein Claude verbunden.</p>}
    </>
  );
}

/** ►► **Überall abmelden** ◄◄ – mit einem Dialog, der sagt, was endet und was bleibt. Im Konto ist die Person danach
 *  auch hier abgemeldet; im ERP merkt es das betroffene Gerät bei seiner nächsten Anfrage. */
export function SignOutEverywhere({ owner, staff }: Props & {
  /** Personal: dann gibt es Verbindungen mit Claude. */
  staff: boolean;
}) {
  const [asking, setAsking] = useState(false);
  const [done, setDone] = useState(false);
  const { busy, error, setError, run } = useAction();
  const t = useT();
  const self = owner == null;

  const signOut = () => run(async () => {
    await api.signOutEverywhere(owner);
    if (self) { window.location.assign(withLang('/abmelden')); return; }
    setAsking(false);
    setDone(true);
  });

  return (
    <>
      <button type="button" className="kt-pill kt-pill--ghost" style={{ alignSelf: 'flex-start' }}
        onClick={() => { setDone(false); setError(null); setAsking(true); }}>
        <LogOut size={16} aria-hidden />{t('Überall abmelden')}
      </button>
      {done && <p className="kt-note is-ok">Überall abgemeldet.</p>}
      {asking && (
        <Dialog icon={LogOut} title={t('Überall abmelden')} width={460} onClose={() => setAsking(false)}>
          <p className="kt-note">
            {self ? t('Jedes Gerät muss sich neu anmelden, auch dieses.') : 'Jedes Gerät dieser Person muss sich neu anmelden.'}
            {staff && ' Verbindungen mit Claude werden getrennt.'}
          </p>
          <p className="kt-note">
            <strong>{t('Passkeys bleiben gültig.')}</strong>{' '}
            {t('Steht in der Liste ein Passkey, den Sie nicht kennen, entfernen Sie ihn zuerst.')}
          </p>
          {error && <p className="kt-note is-error">{error}</p>}
          <button type="button" className="kt-pill" disabled={busy} onClick={() => void signOut()}>
            {t('Überall abmelden')}
          </button>
        </Dialog>
      )}
    </>
  );
}

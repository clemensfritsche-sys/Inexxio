import type { components, paths } from '@/types/api';
import type { UserProfile } from '@/types';
import type { Lang } from '@/lib/lang';
import type {
  PublicKeyCredentialCreationOptionsJSON,
  PublicKeyCredentialRequestOptionsJSON,
  RegistrationResponseJSON,
  AuthenticationResponseJSON,
} from '@simplewebauthn/browser';
import { DATA_CHANGED } from '@/lib/feed';
import { outlives } from '@/lib/leaving';

/** **Eine Abweisung des Servers** – überall dieselbe Form (`domain/errors`): der Satz
 *  (`message`), die Art oder ein eigener Code (`code`: `invalid` · `forbidden` · `not_found` ·
 *  `conflict` · `stale` …) und, wo es eines betrifft, das Feld. */
export class ApiError extends Error {
  status: number;
  code: string;
  field?: string;
  /** **Je Feld der Satz des Servers** (`{feld: satz}`) – das Formular schreibt ihn ans Feld. */
  fields?: Record<string, string>;
  constructor(message: string, status: number, code = '', field?: string,
              fields?: Record<string, string>) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.field = field;
    this.fields = fields;
  }
}

/** **Der Code einer Anmeldung, die nicht mehr gilt** (`core/auth.LOGIN_AGAIN`: abgelaufen oder
 *  überall abgemeldet) – nur eine neue Anmeldung hilft. */
const LOGIN_AGAIN = 'login_again';

export const loginEnded = (e: unknown): boolean => e instanceof ApiError && e.code === LOGIN_AGAIN;

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

/** **«Gibt es das?» – 404 ist Nein, alles andere ein Fehler**, der weitergereicht wird
 *  (ein Ausfall ist nicht «nicht im ERP»). */
export function absentOn404(e: unknown): false {
  if (e instanceof ApiError && e.status === 404) return false;
  throw e;
}

/** Wie lange ein abgerufenes eigenes Profil für weitere Fragen gilt (`ApiClient.getMe`). */
const ME_TTL = 10_000;

/** **Eine Datei des Servers** (`/api/v1/…`, z. B. ein Dokument oder sein Vorschaubild) –
 *  im Betrieb dieselbe Herkunft, lokal das Backend. Die eine Stelle, die die Basis kennt. */
export function assetUrl(path: string): string {
  return path.startsWith('/api/') ? `${API_BASE}${path}` : path;
}

/** Das Signal, mit dem React Query eine überholte Anfrage abbricht. */
export interface Req { signal?: AbortSignal }

function aborted(options: RequestInit): boolean {
  return !!options.signal?.aborted;
}

/** **Kein Netz ist eine eigene Art Fehler** (`code: 'offline'`, Status 0) – die Oberfläche fragt
 *  `e.code === 'offline'`, nie den Wortlaut. */
function offline(): ApiError {
  return new ApiError('Keine Verbindung zum Server', 0, 'offline');
}

/** Keine Antwort auf etwas, das anlegt: vielleicht ist es schon gespeichert. */
function unsure(status = 0): ApiError {
  return new ApiError('Keine Antwort vom Server. Bitte zuerst nachsehen, ob es schon gespeichert ist, dann noch einmal.', status, 'unsure');
}

/** `fetch`, dessen Netzfehler `offline()` ist; ein Abbruch bleibt ein Abbruch. */
async function reach(url: string, init: RequestInit): Promise<Response> {
  try {
    return await fetch(url, init);
  } catch (e) {
    if (aborted(init)) throw e;
    throw offline();
  }
}

/**
 * **«Ich habe Daten geändert» – an EINER Stelle gesagt**: nach jeder erfolgreichen Anfrage,
 * die kein GET ist. Der Feed (`lib/feed.ts`) invalidiert, was der **Pfad** betrifft.
 */
export function notifyDataChanged(path: string) {
  if (typeof window === 'undefined') return;
  window.dispatchEvent(new CustomEvent(DATA_CHANGED, { detail: { path } }));
}

// ─── Die Routen des Backends als Typen (`types/api.ts`, generiert aus `openapi.json`) ──────
// Pfad, Methode, Pfad-Parameter, Query, Rumpf und Antwort jeder Anfrage prüft der Compiler
// gegen das Backend: ein Pfad, den es nicht gibt, ist ein Typfehler.

type Method = 'get' | 'post' | 'put' | 'patch' | 'delete';
/** Die Handlung `M` an Pfad `P`, wie das Backend sie beschreibt (`never`, wenn es sie nicht gibt). */
type Op<M extends Method, P extends keyof paths> = Exclude<paths[P][M], undefined>;
/** Jeder Pfad, den es mit Methode `M` gibt. */
type Route<M extends Method> = { [P in keyof paths]: [Op<M, P>] extends [never] ? never : P }[keyof paths];

type Params<O> = O extends { parameters: infer X } ? X : never;
type PathArg<O> = Params<O> extends { path: infer X } ? { path: X } : { path?: never };
type QueryArg<O> = Params<O> extends { query: infer Q } ? { query: Q }
  : Params<O> extends { query?: infer Q } ? ([NonNullable<Q>] extends [never] ? { query?: never } : { query?: Q })
  : { query?: never };
type Json<X> = X extends { content: { 'application/json': infer T } } ? T : never;
type BodyOf<O> = O extends { requestBody?: infer R } ? Json<NonNullable<R>> : never;
type BodyArg<O> = [BodyOf<O>] extends [never] ? { body?: never } : { body: BodyOf<O> };
type Args<O> = PathArg<O> & QueryArg<O> & BodyArg<O>;
/** Die Antwort im Erfolg (200 · 201; 204 = nichts). */
type Ok<O> = O extends { responses: infer R }
  ? R extends { 200: infer X } ? Json<X> : R extends { 201: infer X } ? Json<X> : R extends { 204: unknown } ? void : never
  : never;

/** Was `M` an `P` als JSON-Rumpf nimmt bzw. im Erfolg antwortet – für Parameter und Felder. */
type In<M extends Method, P extends Route<M>> = BodyOf<Op<M, P>>;

/** Was sich an einem Stück ändern lässt – was fehlt, bleibt. */
export type PieceUpdate = Partial<In<'patch', '/api/v1/erp/pieces/{object_id}'>>;
type Res<M extends Method, P extends Route<M>> = Narrowed<Ok<Op<M, P>>>;

/** **Was `types/index.ts` enger fasst als das Backend** (die Rolle einer Person – dort
 *  `string`) – verengt an dieser einen Stelle. */
type Narrowed<T> = T extends components['schemas']['UserProfileResponse'] ? UserProfile
  : T extends (infer E)[] ? Narrowed<E>[] : T;

type Loose = { path?: Record<string, unknown>; query?: Record<string, unknown>; body?: unknown };

/** **Die Adresse einer Anfrage**: `{name}` aus `path` (kodiert), dazu die Query – leere Werte
 *  (`undefined`, `null`) fallen weg, eine Liste wird je Wert wiederholt (`status=a&status=b`). */
function fill(route: string, args: Loose = {}): string {
  const url = route.replace(/\{(\w+)\}/g, (_, name: string) => {
    const v = args.path?.[name];
    if (v == null) throw new Error(`Pfad-Parameter «${name}» fehlt: ${route}`);
    return encodeURIComponent(String(v));
  });
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(args.query ?? {})) {
    for (const x of Array.isArray(v) ? v : [v]) if (x != null) q.append(k, String(x));
  }
  const qs = q.toString();
  return qs ? `${url}?${qs}` : url;
}

/** Eine Datei vom Server **mit ihrem Namen** (`Content-Disposition`), sonst ein blosser Blob –
 *  so behält eine Datei aus dem Korb (Gespräch, Claude über MCP) im Entwurf ihren Namen. */
async function named(response: Response): Promise<Blob> {
  const blob = await response.blob();
  const m = /filename\*=UTF-8''([^;]+)/i.exec(response.headers.get('Content-Disposition') || '');
  if (!m) return blob;
  try { return new File([blob], decodeURIComponent(m[1]), { type: blob.type }); } catch { return blob; }
}

class ApiClient {
  /**
   * **Jede Methode ist an ihren Client gebunden**: als Wert weitergereicht
   * (`search={api.searchPeople}`) behält sie ihr `this`. Über den Prototyp, nicht über
   * eine Namensliste – die vergässe den nächsten Endpunkt.
   */
  constructor() {
    const proto = Object.getPrototypeOf(this) as object;
    for (const name of Object.getOwnPropertyNames(proto)) {
      if (name === 'constructor') continue;
      // Über den Deskriptor: ein Getter würde beim blossen Lesen ausgeführt.
      const desc = Object.getOwnPropertyDescriptor(proto, name);
      if (typeof desc?.value === 'function') {
        (this as unknown as Record<string, unknown>)[name] = desc.value.bind(this);
      }
    }
  }

  /**
   * **Woher der Token kommt** – je Anfrage gefragt, registriert von `lib/firebase.ts` (so
   * bleibt `api.ts` frei von Firebase). `force` erzwingt einen frischen (nach einem 401);
   * ohne Anmeldung `null`, die Anfrage geht ohne Token.
   */
  private tokenProvider: ((force: boolean) => Promise<string | null>) | null = null;

  setTokenProvider(fn: (force: boolean) => Promise<string | null>) {
    this.tokenProvider = fn;
  }

  /** **Die Anmeldung gilt nicht mehr** – was dann geschieht, registriert `lib/firebase.ts`
   *  (abmelden); gerufen für jeden Weg zum Server, der eine Abweisung liest (`apiError`). */
  private onLoginEnded: (() => void) | null = null;

  setLoginEnded(fn: () => void) {
    this.onLoginEnded = fn;
  }

  /**
   * **Das eigene Profil – EIN Abruf für alle, die es gleichzeitig fragen**, gehalten für
   * `ME_TTL`; jede schreibende Anfrage und `forgetMe` verwerfen es, ein Fehler wird nicht gehalten.
   */
  private me: { at: number; promise: Promise<Res<'get', '/api/v1/auth/me'>> } | null = null;

  /** Das gehaltene Profil verwerfen – beim Abmelden und bei jedem Wechsel der Person. */
  forgetMe() {
    this.me = null;
  }

  // Bei 502/503/504 und einer abgerissenen Verbindung weiss niemand, ob der Server schon gespeichert hat (er kann danach
  // gestorben sein). Ein `POST` legt etwas an und geht darum **nie von selbst ein zweites Mal** hinaus (sonst stünde es
  // doppelt da) – ausser der Wisch, der seinen Schlüssel trägt. Setzen und Entfernen (`PATCH`, `PUT`, `DELETE`) bewirkt zweimal dasselbe.
  // Direkt am Dienst (`base`) arbeitet die KI minutenlang: dort wird nichts still wiederholt.
  private async request<T>(path: string, options: RequestInit = {}, as: 'json' | 'blob' = 'json', base = API_BASE): Promise<T> {
    // Eine Datei geht als `FormData` – den Typ samt Grenze setzt dann der Browser selbst.
    const headers: Record<string, string> = {
      ...(options.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...((options.headers as Record<string, string>) || {}),
    };
    const token = this.tokenProvider ? await this.tokenProvider(false).catch(() => null) : null;
    if (token) headers['Authorization'] = `Bearer ${token}`;

    const method = (options.method ?? 'GET').toUpperCase();
    const idempotent = method === 'GET' || method === 'HEAD';
    const MAX_ATTEMPTS = 3;
    const again = base === API_BASE && method !== 'POST';
    let lastError: Error = offline();
    let refreshed = false;   // Token-Erneuerung: höchstens EINMAL je Anfrage

    for (let attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
      let response: Response;
      try {
        response = await fetch(`${base}${path}`,
          { ...options, headers, ...(outlives(method, options.body) && { keepalive: true }) });
      } catch (e) {
        if (aborted(options)) throw e;
        lastError = again ? offline() : unsure();
        if (again && attempt < MAX_ATTEMPTS) { await this.backoff(attempt); continue; }
        throw lastError;
      }

      if (response.ok) {
        if (!idempotent) { this.forgetMe(); notifyDataChanged(path); }
        if (response.status === 204) return {} as T;
        return (as === 'blob' ? named(response) : response.json()) as Promise<T>;
      }

      // 401 = Token abgelaufen: EINMAL einen frischen holen und dieselbe Anfrage wiederholen.
      if (response.status === 401 && !refreshed && this.tokenProvider) {
        refreshed = true;
        const fresh = await this.tokenProvider(true).catch(() => null);
        if (fresh) {
          headers['Authorization'] = `Bearer ${fresh}`;
          continue;   // zählt als Versuch – kein Backoff nötig, der Server war erreichbar
        }
      }

      const retriable = response.status === 502 || response.status === 503
        || (idempotent && response.status >= 500);
      if (again && retriable && attempt < MAX_ATTEMPTS && !aborted(options)) {
        lastError = new Error(`Server nicht erreichbar (HTTP ${response.status})`);
        await this.backoff(attempt);
        continue;
      }
      const said = await this.apiError(response);
      throw !again && (retriable || response.status === 504) && !said.code ? unsure(response.status) : said;
    }
    throw lastError;
  }

  /** Die Abweisung des Servers: `{detail, code, field?}` – sonst der HTTP-Status als Satz. */
  private async apiError(response: Response): Promise<ApiError> {
    const body = (await response.clone().json().catch(() => null)) as
      { detail?: unknown; code?: unknown; field?: unknown; fields?: unknown } | null;
    const fields = body?.fields && typeof body.fields === 'object'
      ? Object.fromEntries(Object.entries(body.fields as Record<string, unknown>)
        .filter((e): e is [string, string] => typeof e[1] === 'string'))
      : undefined;
    const error = new ApiError(await this.errorMessage(response), response.status,
      typeof body?.code === 'string' ? body.code : '',
      typeof body?.field === 'string' ? body.field : undefined, fields);
    if (loginEnded(error)) this.onLoginEnded?.();
    return error;
  }

  private backoff(attempt: number): Promise<void> {
    return new Promise((resolve) => setTimeout(resolve, attempt === 1 ? 500 : 1200));
  }

  // Bevorzugt das JSON-`detail` der API, sonst der HTTP-Status.
  private async errorMessage(response: Response): Promise<string> {
    const body = (await response.clone().json().catch(() => null)) as
      { detail?: unknown; error?: string } | null;
    const detail = body?.detail;
    if (typeof detail === 'string' && detail) return detail;
    if (body?.error) return body.error;
    return response.status >= 500
      ? `Server nicht erreichbar (HTTP ${response.status})`
      : `HTTP ${response.status}`;
  }

  /**
   * ►►► **Die eine getippte Anfrage** ◄◄◄ – Methode und Pfad wie im Backend (`'/api/v1/x/{id}'`),
   * dazu Pfad-Parameter, Query und JSON-Rumpf; die Antwort ist der Typ, den das Backend nennt.
   * Ohne Rumpf geht ein schreibender Aufruf mit `{}` hinaus.
   */
  private call<M extends Method, P extends Route<M>>(
    method: M, route: P,
    ...[args, req]: {} extends Args<Op<M, P>>
      ? [args?: Args<Op<M, P>>, req?: Req] : [args: Args<Op<M, P>>, req?: Req]
  ): Promise<Res<M, P>> {
    const a = (args ?? {}) as Loose;
    const body = a.body !== undefined ? JSON.stringify(a.body)
      : method === 'get' || method === 'delete' ? undefined : '{}';
    return this.request(fill(route, a), { method: method.toUpperCase(), body, signal: req?.signal });
  }

  /** **Eine Datei hochladen** (multipart) – dieselbe Anfrage, der Rumpf ist ein `FormData`. */
  private upload<P extends Route<'post'>>(route: P, form: FormData, path?: Record<string, unknown>,
                                          req: Req = {}): Promise<Res<'post', P>> {
    return this.request(fill(route, { path }), { method: 'POST', body: form, signal: req.signal });
  }

  // ─── Auth / Profile ────────────────────────────────────────────────────────

  getMe() {
    if (this.me && Date.now() - this.me.at < ME_TTL) return this.me.promise;
    const entry = { at: Date.now(), promise: this.call('get', '/api/v1/auth/me') };
    this.me = entry;
    entry.promise.catch(() => { if (this.me === entry) this.me = null; });
    return entry.promise;
  }

  updateMe(body: In<'patch', '/api/v1/auth/me'>) {
    return this.call('patch', '/api/v1/auth/me', { body });
  }

  /** Darf die Anmelde-E-Mail auf diese Adresse wechseln? Wirft den Grund (409), sonst nichts. */
  async checkMyEmail(email: string): Promise<void> {
    await this.call('post', '/api/v1/auth/me/email-check', { body: { email } });
  }

  // ─── Meine Unterschrift – hinterlegt, ersetzt, entfernt nur von der Person selbst ──

  mySignature() {
    return this.call('get', '/api/v1/auth/me/signature');
  }

  keepMySignature(image: string) {
    return this.call('put', '/api/v1/auth/me/signature', { body: { image } });
  }

  async forgetMySignature(): Promise<void> {
    await this.call('delete', '/api/v1/auth/me/signature');
  }

  // ─── Das Adressbuch – im Konto die eigene Person, im ERP ein Datensatz ──────
  // `services/address_book`; die Antwort ist jedes Mal der ganze Benutzer.
  // `owner`: `null` = die eigene Person (Konto), sonst die Objektnummer (ERP).

  addAddress(owner: number | null, body: In<'post', '/api/v1/auth/me/addresses'>) {
    return owner == null
      ? this.call('post', '/api/v1/auth/me/addresses', { body })
      : this.call('post', '/api/v1/erp/records/{object_id}/addresses', { path: { object_id: owner }, body });
  }

  changeAddress(owner: number | null, id: number, body: In<'patch', '/api/v1/auth/me/addresses/{address_id}'>) {
    return owner == null
      ? this.call('patch', '/api/v1/auth/me/addresses/{address_id}', { path: { address_id: id }, body })
      : this.call('patch', '/api/v1/erp/records/{object_id}/addresses/{address_id}',
        { path: { object_id: owner, address_id: id }, body });
  }

  removeAddress(owner: number | null, id: number) {
    return owner == null
      ? this.call('delete', '/api/v1/auth/me/addresses/{address_id}', { path: { address_id: id } })
      : this.call('delete', '/api/v1/erp/records/{object_id}/addresses/{address_id}',
        { path: { object_id: owner, address_id: id } });
  }

  // ─── Passkeys (WebAuthn/FIDO2) ──────────────────────────────────────────────
  // Registrierung/Verwaltung setzen eine Anmeldung voraus; die Anmeldung per
  // Passkey selbst ist unauthentifiziert und liefert einen Firebase Custom Token.
  // Die Optionen beschreibt das Backend nur als Objekt – ihre Form ist die von WebAuthn.
  passkeyRegisterOptions(): Promise<PublicKeyCredentialCreationOptionsJSON> {
    return this.call('post', '/api/v1/auth/passkeys/register/options') as Promise<never>;
  }

  passkeyRegisterVerify(credential: RegistrationResponseJSON, deviceName?: string) {
    return this.call('post', '/api/v1/auth/passkeys/register/verify',
      { body: { credential: { ...credential }, device_name: deviceName ?? null } });
  }

  // ─── Der Zugang einer Person – im Konto die eigene, im ERP ein Datensatz ─────
  // Dieselben Dienste (`passkey`, `mcp`); im ERP nur die Person selbst und der Admin
  // (`policy` «person.access», `routers/access.py`). `owner`: `null` = die eigene Person.

  listPasskeys(owner: number | null = null) {
    return owner == null
      ? this.call('get', '/api/v1/auth/passkeys')
      : this.call('get', '/api/v1/erp/records/{object_id}/passkeys', { path: { object_id: owner } });
  }

  deletePasskey(owner: number | null, id: number) {
    return owner == null
      ? this.call('delete', '/api/v1/auth/passkeys/{passkey_id}', { path: { passkey_id: id } })
      : this.call('delete', '/api/v1/erp/records/{object_id}/passkeys/{passkey_id}',
        { path: { object_id: owner, passkey_id: id } });
  }

  /** Überall abmelden: jede Anmeldung und jede Verbindung mit Claude endet, Passkeys bleiben. */
  signOutEverywhere(owner: number | null) {
    return owner == null
      ? this.call('post', '/api/v1/auth/me/sign-out')
      : this.call('post', '/api/v1/erp/records/{object_id}/sign-out', { path: { object_id: owner } });
  }

  /** Die E-Mail einer Person, die sich noch nie angemeldet hat (nur der Admin, `may_email`). */
  changeContactEmail(objectId: number, email: string) {
    return this.call('post', '/api/v1/erp/records/{object_id}/email', { path: { object_id: objectId }, body: { email } });
  }

  /** Die offenen Verbindungen mit Claude (zuletzt benutzt vor höchstens 30 Tagen) – auch im
   *  Konto über den eigenen Datensatz (`policy` «person.access» lässt sie selbst zu). */
  mcpGrants(owner: number) {
    return this.call('get', '/api/v1/erp/records/{object_id}/mcp', { path: { object_id: owner } });
  }

  /** Eine Verbindung trennen – die Antwort sind die übrigen. */
  revokeMcpGrant(owner: number, id: number) {
    return this.call('post', '/api/v1/erp/records/{object_id}/mcp/{grant_id}/revoke',
      { path: { object_id: owner, grant_id: id } });
  }

  /** Den Anmeldelink im Kleid des Hauses schicken lassen; `sent=false` → über Firebase schicken. */
  sendLoginLink(email: string, lang: In<'post', '/api/v1/auth/link'>['lang']) {
    return this.call('post', '/api/v1/auth/link', { body: { email, lang } });
  }

  passkeyLoginOptions(): Promise<PublicKeyCredentialRequestOptionsJSON> {
    return this.call('post', '/api/v1/auth/passkeys/login/options') as Promise<never>;
  }

  passkeyLoginVerify(credential: AuthenticationResponseJSON) {
    return this.call('post', '/api/v1/auth/passkeys/login/verify', { body: { credential: { ...credential } } });
  }

  // ─── Öffentlich: die Seite eines Dokuments (`/dokument?t=…`) und die AGB (`/agb`) ──
  // Ohne Anmeldung: der unerratbare Link IST die Berechtigung (`routers/public_documents.py`). Ist
  // jemand angemeldet, reist sein Token mit – die Routen fragen nicht danach.

  /** **Die Seite einer Mail über ihren Link** – ihre Dokumente, je mit Papier, Weg und Handlungen. */
  publicDocument(token: string) {
    return this.call('get', '/api/v1/public/document/{token}', { path: { token } });
  }

  signDocument(token: string, nr: number, image: string) {
    return this.call('post', '/api/v1/public/document/{token}/{nr}/sign', { path: { token, nr }, body: { image } });
  }

  /** **Ich unterschreibe meinen Block gleich im ERP** – nur die Person selbst. */
  signMyBlock(nr: number, image: string) {
    return this.call('post', '/api/v1/auth/me/documents/{object_id}/sign', { path: { object_id: nr }, body: { image } });
  }

  declineDocument(token: string, nr: number, reason: string) {
    return this.call('post', '/api/v1/public/document/{token}/{nr}/decline', { path: { token, nr }, body: { reason } });
  }

  // ─── Claude (MCP): verbinden und trennen (`routers/mcp.py`) ─────────────────

  /** Welcher Claude-Client verbunden werden will (Seite `/erp/verbinden`). */
  mcpRequest(r: string) {
    return this.call('get', '/api/v1/mcp/oauth/request', { query: { r } });
  }

  /** Erlauben oder ablehnen – die Antwort ist die Adresse zurück zum Client. */
  mcpApprove(r: string, allow: boolean) {
    return this.call('post', '/api/v1/mcp/oauth/approve', { body: { r, allow } });
  }

  /** **Ein Rechtstext, wie er heute gilt** (AGB · Datenschutz · Impressum) – als A4-Dokument, in der Sprache
   *  der Seite, wenn es die Übersetzung gibt (`lang` der Antwort sagt es). */
  publicLegal(kind: 'agb' | 'datenschutz' | 'impressum', lang: string) {
    return this.call('get', '/api/v1/public/legal/{kind}', { path: { kind }, query: { lang } });
  }

  /** **Ein Papier als PDF, bereit zum Öffnen** (`pdf_url`) – erst geholt: scheitert es, ist es ein Fehler wie jeder
   *  andere. Zurück kommt die Adresse, unter der der Browser die Datei gleich noch einmal bekommt und selbst ablegt. */
  async readyPdf(url: string): Promise<string> {
    const at = assetUrl(url);
    const response = await reach(at, {});
    if (!response.ok) throw new ApiError('PDF nicht erstellt', response.status);
    await response.arrayBuffer();
    return at;
  }

  // ─── Öffentliche Einstellungen ─────────────────────────────────────────────

  /** Der Google-Maps-Schlüssel der Adress-Suche – aus der Deploy-Konfiguration, `null` ohne.
   *  (Die Route nennt keine Antwortform – darum hier die eine Angabe von Hand.) */
  getMapsKey(): Promise<string | null> {
    return this.call('get', '/api/v1/admin/settings/public')
      .then((s) => (s as { google_maps_api_key?: string | null }).google_maps_api_key || null);
  }

  // ─── Admin: Unternehmen (Gesellschaften) ───────────────────────────────────
  // Eigene anlegen/ändern nur Admin, fremde jedes Personal; Feldnamen wie im Backend.

  getCompanies() {
    return this.call('get', '/api/v1/admin/companies');
  }

  getCompany(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/admin/companies/{object_id}', { path: { object_id: objectId } }, req);
  }

  /** Eine Firma anlegen – Name und Rechtsform sind Pflicht; ``is_own`` setzt nur ein Admin. */
  createCompany(body: In<'post', '/api/v1/admin/companies'>) {
    return this.call('post', '/api/v1/admin/companies', { body });
  }

  /** **Welche Firma ist gemeint?** – Vorschläge für das **Personal** (die Tür lässt nur
   *  Personal durch: Kunden nennen ihre Firma über die UID, sie suchen sie nicht). */
  searchCompanies(search: string) {
    return this.call('get', '/api/v1/erp/companies', { query: { search } });
  }

  updateCompany(objectId: number, body: In<'patch', '/api/v1/admin/companies/{object_id}'>) {
    return this.call('patch', '/api/v1/admin/companies/{object_id}', { path: { object_id: objectId }, body });
  }

  /** Diese Gesellschaft zum **Betreiber der Website** machen – genau EINE trägt den Titel. */
  setCompanyOperator(objectId: number) {
    return this.call('post', '/api/v1/admin/companies/{object_id}/operator', { path: { object_id: objectId } });
  }

  /** Ein Unternehmen **schliessen** (Soft-Delete; `reopenCompany` macht es rückgängig). */
  deactivateCompany(objectId: number) {
    return this.call('delete', '/api/v1/admin/companies/{object_id}', { path: { object_id: objectId } });
  }

  reopenCompany(objectId: number) {
    return this.call('post', '/api/v1/admin/companies/{object_id}/reopen', { path: { object_id: objectId } });
  }

  // ─── Gebiete (Weltkarte: welche Gesellschaft fakturiert welche Region) ─────────
  getTerritories() {
    return this.call('get', '/api/v1/admin/territories');
  }

  /** `area` = Regions-Code («EUR») ODER ISO-2-Land als Ausnahme («LI»); `null` bzw. die
   *  ohnehin zuständige Gesellschaft = Standard wiederherstellen. */
  assignTerritory(area: string, companyObjectId: number | null) {
    return this.call('put', '/api/v1/admin/territories/{area}',
      { path: { area }, body: { company_object_id: companyObjectId } });
  }

  // ─── ERP Records ──────────────────────────────────────────────────────────

  getErpRecords() {
    return this.call('get', '/api/v1/erp/records');
  }

  /** Eine Person anlegen – Vorname, Nachname, E-Mail, Rolle; Nummer und Anmeldekonto sofort. */
  createErpRecord(body: In<'post', '/api/v1/erp/records'>) {
    return this.call('post', '/api/v1/erp/records', { body });
  }

  updateErpRecord(objectId: number, body: In<'patch', '/api/v1/erp/records/{object_id}'>) {
    return this.call('patch', '/api/v1/erp/records/{object_id}', { path: { object_id: objectId }, body });
  }

  // ─── Dokumente, Personen, Verlauf, Nachrichten, Aufgaben ────────────────────

  /** **Ein Anhang einer Nachricht als Datei** – für den Entwurf eines Dokuments. */
  async messageAttachment(messageId: number, index: number, name: string): Promise<File> {
    const route: Route<'get'> = '/api/v1/erp/messages/{message_id}/attachments/{index}';
    const blob = await this.request<Blob>(fill(route, { path: { message_id: messageId, index } }), {}, 'blob');
    return new File([blob], name, { type: blob.type });
  }

  /** **Eine Runde Verfassen** – gespeichert wird nichts. */
  composeDocument(turns: In<'post', '/api/v1/erp/documents/compose'>['turns'],
                  current: In<'post', '/api/v1/erp/documents/compose'>['current'],
                  signers?: number[], contract?: number,
                  reference?: In<'post', '/api/v1/erp/documents/compose'>['reference'],
                  machine?: In<'post', '/api/v1/erp/documents/compose'>['machine'],
                  more: Pick<In<'post', '/api/v1/erp/documents/compose'>, 'language' | 'refs' | 'translate'> = {}) {
    const body: In<'post', '/api/v1/erp/documents/compose'> = { turns, current, signers, contract, reference, machine, ...more };
    // Ein Papier für die Maschine und eine Übersetzung dauern ein, zwei Minuten: direkt am Dienst, nicht durch das Hosting (60 s).
    if ((machine || more.translate) && turns?.length) {
      return this.talkDoor().then((base) => this.request<Res<'post', '/api/v1/erp/documents/compose'>>(
        '/api/v1/erp/documents/compose', { method: 'POST', body: JSON.stringify(body) }, 'json', base));
    }
    return this.call('post', '/api/v1/erp/documents/compose', { body });
  }

  /** «Aus Vorlage»: AGB oder Datenschutz einer eigenen Gesellschaft (nur Admin). */
  legalFromTemplate(company: number, kind: 'agb' | 'datenschutz') {
    return this.call('post', '/api/v1/erp/documents/template', { body: { company, kind } });
  }

  /**
   * **Personen suchen** – Nummer, Firma, Name oder E-Mail, ohne Rollenfilter
   * (`people.search`, die eine Personensuche). Empfänger einer Nachricht, wer im Schloss
   * steht, wer unterschreibt.
   */
  searchPeople(search?: string, limit = 20, staff = false) {
    return this.call('get', '/api/v1/erp/people',
      { query: { limit, search: search?.trim() || undefined, staff: staff || undefined } });
  }

  /** **Der Verlauf eines Datensatzes** – eine Seite, die neuesten zuerst; `before` ist der
   *  Cursor der vorigen Seite, `kind` der Filter (`services/history`). */
  history(objectId: number, before?: string, kind?: 'message' | 'document' | 'change' | null, req?: Req) {
    return this.call('get', '/api/v1/erp/history/{object_id}',
      { path: { object_id: objectId }, query: { before: before || undefined, kind: kind ?? undefined } }, req);
  }

  /** Eine Nachricht anlegen. `proposal`: der Vorschlag, aus dem sie kommt – im selben Schritt erledigt, nie doppelt. */
  createMessage(body: In<'post', '/api/v1/erp/messages'>, proposal?: number) {
    return this.call('post', '/api/v1/erp/messages', { body, query: { proposal } });
  }

  /** Den Text einer Mail entwerfen lassen (KI) – nichts gespeichert, nichts gesendet. */
  writeMail(body: In<'post', '/api/v1/erp/messages/write'>) {
    return this.call('post', '/api/v1/erp/messages/write', { body });
  }

  /** Die Mail, wie sie hinausginge – nichts gespeichert, nichts gesendet. */
  previewMessage(body: In<'post', '/api/v1/erp/messages/preview'>) {
    return this.call('post', '/api/v1/erp/messages/preview', { body });
  }

  /** Meine Aufgabe und jede, die ich nehmen kann – die Liste im Feed, die roten Zeichen und «Jetzt» (`now`). */
  tasks() {
    return this.call('get', '/api/v1/erp/tasks');
  }

  /** Eine Aufgabe nehmen – sie ersetzt meine bisherige (`tasks.take`). */
  takeTask(key: string) {
    return this.call('post', '/api/v1/erp/tasks/{key}/take', { path: { key } });
  }

  // ─── Phase 5 · Der Assistent: Gespräch, Handgriff, Angeheftet (docs/konzept/phase5-bauplan.md) ──
  /** Wo das Gespräch live läuft – die direkte Adresse des Dienstes (einmal gefragt; leer = hier). */
  private door: Promise<string> | null = null;

  private talkDoor(): Promise<string> {
    this.door ??= this.call('get', '/api/v1/erp/assistant/door').then(
      (d) => d.url || API_BASE,
      (e: unknown) => { this.door = null; throw e; });
    return this.door;
  }

  /**
   * ►►► **Dem Assistenten etwas sagen – die Antwort kommt live** (wie bei Claude). ◄◄◄ Ohne `talk`
   * beginnt ein Gespräch (am offenen Datensatz `hint`); ohne Text, aber mit `talk`, antwortet die KI
   * auf das, was dasteht. Je Zeile des Streams:
   * `onTalk` (das Gespräch – sofort mit der Nachricht, am Ende mit der Antwort), `onStep` (was die KI
   * gerade tut), `onText` (ein Stück ihrer Antwort, Wort für Wort). Läuft direkt am
   * Dienst – ohne die 60 s des Hostings; begrenzt durch Schritte, Deckel und «Stopp».
   * Von Hand, weil die Antwort ein NDJSON-Stream ist; der Rumpf ist trotzdem getippt.
   */
  async say(text: string, opts: {
    talk?: number | null; hint?: number | null; files?: In<'post', '/api/v1/erp/assistant/talks'>['files'];
    onTalk?: (t: Talk) => void; onStep?: (step: string) => void; onText?: (piece: string) => void;
    signal?: AbortSignal;
  } = {}): Promise<Talk> {
    const path: Route<'post'> = '/api/v1/erp/assistant/talks';
    const payload: In<'post', '/api/v1/erp/assistant/talks'> = {
      text, ...(opts.talk ? { talk: opts.talk } : {}), ...(opts.hint ? { hint_object_id: opts.hint } : {}),
      ...(opts.files?.length ? { files: opts.files } : {}),
    };
    const body = JSON.stringify(payload);
    const base = await this.talkDoor();
    let res: Response | null = null;
    for (const force of [false, true]) {
      const token = this.tokenProvider ? await this.tokenProvider(force).catch(() => null) : null;
      res = await reach(`${base}${path}`, {
        method: 'POST', body, signal: opts.signal,
        headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      });
      if (res.status !== 401 || !this.tokenProvider) break;
    }
    if (!res || !res.ok || !res.body) throw res ? await this.apiError(res) : offline();
    notifyDataChanged(path);
    let last: Talk | null = null;
    for await (const line of ndjson(res.body)) {
      const item = line as { talk?: Talk; step?: string; text?: string; error?: string };
      if (item.talk) { last = item.talk; opts.onTalk?.(item.talk); }
      if (item.step) opts.onStep?.(item.step);
      if (item.text) opts.onText?.(item.text);
      if (item.error) throw new Error(item.error);
    }
    notifyDataChanged(path);
    if (!last) throw new Error('Die Verbindung riss ab – deine Nachricht ist gespeichert.');
    return last;
  }

  /** **Stopp** – die KI hält vor ihrem nächsten Schritt an; was sie vorbereitete, bleibt. */
  stopTalk(id: number) {
    return this.call('post', '/api/v1/erp/assistant/talks/{talk_id}/stop', { path: { talk_id: id } });
  }

  /** Meine Gespräche – die offenen (die Zahl am «+»), dann die der letzten Tage. */
  talks(req?: Req) {
    return this.call('get', '/api/v1/erp/assistant/talks', {}, req);
  }

  /** Ein Gespräch (nur, wer es führt, und der Admin). */
  talk(id: number, req?: Req) {
    return this.call('get', '/api/v1/erp/assistant/talks/{talk_id}', { path: { talk_id: id } }, req);
  }

  /** Eine Datei (Foto, PDF) ins Gespräch – sie liegt im Korb, bis sie ein Dokument wird. Mehrere
   *  gescannte Seiten werden dort EIN PDF (dieselbe Stelle wie die Freigabe eines Dokuments). */
  addTalkFile(parts: Blob[], name: string) {
    const form = new FormData();
    parts.forEach((p, i) => form.append('files', p, parts.length > 1 ? `seite-${i + 1}.jpg` : name));
    return this.upload('/api/v1/erp/assistant/files', form);
  }

  /** Eine Datei aus dem Gespräch (im Korb) – für den Dokument-Entwurf. */
  attachmentBlob(token: string): Promise<Blob> {
    const route: Route<'get'> = '/api/v1/attachments/{token}';
    return this.request<Blob>(fill(route, { path: { token } }), {}, 'blob');
  }

  /** Ein Vorschlag – für «Entwurf öffnen» über die Adresse (`?neu=…&handgriff=…`). */
  getHandgriff(id: number) {
    return this.call('get', '/api/v1/erp/assistant/handgriffe/{handgriff_id}', { path: { handgriff_id: id } });
  }

  /** **Übernehmen** – genau einmal, mit meinen Rechten, durch die echte Route (am Datensatz). */
  runHandgriff(id: number, rev: number) {
    return this.call('post', '/api/v1/erp/assistant/handgriffe/{handgriff_id}/run', { path: { handgriff_id: id }, body: { rev } });
  }

  /** **Weg** – der Handgriff geschieht nicht. */
  dropHandgriff(id: number) {
    return this.call('post', '/api/v1/erp/assistant/handgriffe/{handgriff_id}/drop', { path: { handgriff_id: id } });
  }

  /** **Von Hand erledigt** (Entwurf freigegeben, Datei abgelegt) – `result` = was entstand. */
  handgriffDone(id: number, result: number | null) {
    return this.call('post', '/api/v1/erp/assistant/handgriffe/{handgriff_id}/done',
      { path: { handgriff_id: id }, body: { result } });
  }

  /** Meine offenen Vorschläge an einem Datensatz. */
  pins(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/assistant/pins/{object_id}', { path: { object_id: objectId } }, req);
  }

  // ─── Diktieren (`lib/dictation`, Server: `services/dictation`) ─────────────
  /** **Die Leitung fürs Diktat** – ein WebSocket direkt am Dienst (das Hosting reicht keinen durch); wer spricht, sagt
   *  die erste Nachricht: das Token steht nie in der Adresse. */
  async dictationLine(): Promise<WebSocket> {
    const path: Route<'post'> = '/api/v1/erp/dictation';
    const [base, token] = await Promise.all([this.talkDoor(), this.tokenProvider?.(false) ?? null]);
    const line = new WebSocket(`${(base || window.location.origin).replace(/^http/, 'ws')}${path}/live`);
    line.binaryType = 'arraybuffer';
    await new Promise<void>((resolve, reject) => {
      line.onopen = () => resolve();
      line.onerror = () => reject(new Error('Keine Verbindung zum Mitschreiben.'));
    });
    line.send(JSON.stringify({ token }));
    return line;
  }

  /** **Eine Aufnahme am Stück abschreiben** – eine Tondatei, oder ein Diktat, dessen Leitung abriss. Direkt am Dienst:
   *  eine lange Datei braucht mehr als die 60 s des Hostings. */
  async transcribe(audio: Blob, name: string, seconds = 0): Promise<string> {
    const form = new FormData();
    form.append('file', audio, name);
    form.append('seconds', String(Math.round(seconds)));
    const path: Route<'post'> = '/api/v1/erp/dictation';
    const out = await this.request<Res<'post', '/api/v1/erp/dictation'>>(
      path, { method: 'POST', body: form }, 'json', await this.talkDoor());
    return out.text;
  }

  // ─── Website-Statistik ─────────────────────────────────────────────────────
  /** **Die Statistik der Website** für 7, 30, 90 oder 365 Tage bis heute (`services/site_stats`). */
  siteStats(days: number, req?: Req) {
    return this.call('get', '/api/v1/erp/site-stats', { query: { days } }, req);
  }

  // ─── Zeiterfassung ─────────────────────────────────────────────────────────
  // Jede Schreib-Route antwortet mit der neuen Ansicht des gezeigten Monats (`month`,
  // «2026-10»; leer = der aktuelle).

  timeView(person: number, month?: string, req: Req = {}) {
    return this.call('get', '/api/v1/erp/time/{object_id}',
      { path: { object_id: person }, query: { month: month || undefined } }, req);
  }

  /** Ein Wisch – nie von selbst wiederholt: ohne Antwort sagt `lib/swipe`, was gilt. */
  timeSwipe(person: number, direction: 'in' | 'out', key: string, month?: string, req: Req = {}) {
    return this.call('post', '/api/v1/erp/time/{object_id}/swipe',
      { path: { object_id: person }, query: { month: month || undefined }, body: { direction, key } }, req);
  }

  /** Zeit einem Auftrag zuordnen (`task_time.assign`) – nur die eigene, gestempelte, 7 Tage. */
  assignWork(person: number, body: In<'post', '/api/v1/erp/time/{object_id}/work'>, month?: string) {
    return this.call('post', '/api/v1/erp/time/{object_id}/work',
      { path: { object_id: person }, query: { month: month || undefined }, body });
  }

  timeEntry(person: number, body: In<'post', '/api/v1/erp/time/{object_id}/entries'>, month?: string) {
    return this.call('post', '/api/v1/erp/time/{object_id}/entries',
      { path: { object_id: person }, query: { month: month || undefined }, body });
  }

  /** Was ein Eintrag bewirken würde – dieselbe Regel wie beim Speichern, ohne zu schreiben. */
  timePreview(person: number, body: In<'post', '/api/v1/erp/time/{object_id}/entries/preview'>, req?: Req) {
    return this.call('post', '/api/v1/erp/time/{object_id}/entries/preview',
      { path: { object_id: person }, body }, req);
  }

  timeContract(person: number, body: In<'post', '/api/v1/erp/time/{object_id}/contracts'>, month?: string) {
    return this.call('post', '/api/v1/erp/time/{object_id}/contracts',
      { path: { object_id: person }, query: { month: month || undefined }, body });
  }

  // ─── Lohn (Durchlauf 1) ────────────────────────────────────────────────────
  // Jede Schreib-Route antwortet mit der neuen Ansicht.

  /** Die Personalangaben einer Person – nur sie selbst und der Admin. */
  staffFacts(person: number, req?: Req) {
    return this.call('get', '/api/v1/erp/records/{object_id}/staff-facts', { path: { object_id: person } }, req);
  }

  /** Eine Angabe melden (die Person) bzw. bestätigt eintragen (der Admin). */
  writeStaffFact(person: number, body: In<'post', '/api/v1/erp/records/{object_id}/staff-facts'>) {
    return this.call('post', '/api/v1/erp/records/{object_id}/staff-facts', { path: { object_id: person }, body });
  }

  /** Eine gemeldete Angabe bestätigen, wie sie ist (nur Admin). */
  confirmStaffFact(person: number, factId: number) {
    return this.call('post', '/api/v1/erp/records/{object_id}/staff-facts/{fact_id}/confirm',
      { path: { object_id: person, fact_id: factId } });
  }

  /** Meine Personalangaben (Konto). */
  myStaffFacts(req?: Req) {
    return this.call('get', '/api/v1/auth/me/staff-facts', {}, req);
  }

  /** Eine meiner Angaben melden (Konto) – sie gilt mit der Bestätigung des Admins. */
  reportStaffFact(body: In<'post', '/api/v1/auth/me/staff-facts'>) {
    return this.call('post', '/api/v1/auth/me/staff-facts', { body });
  }

  /** Die Sätze einer eigenen Gesellschaft je Stichtag (nur Admin). */
  payRates(company: number, req?: Req) {
    return this.call('get', '/api/v1/erp/pay/companies/{object_id}/rates', { path: { object_id: company } }, req);
  }

  /** Neue Sätze ab dem 1. eines Monats – der ganze Satz. */
  addPayRates(company: number, body: In<'post', '/api/v1/erp/pay/companies/{object_id}/rates'>) {
    return this.call('post', '/api/v1/erp/pay/companies/{object_id}/rates', { path: { object_id: company }, body });
  }

  // ─── Lohn (Durchlauf 2a): der Lohnlauf ─────────────────────────────────────

  /** Der Lohnlauf eines Monats (JJJJ-MM): je Person die Vorschau oder ihr Halt – speichert nichts. */
  payRun(company: number, month: string, req?: Req) {
    return this.call('get', '/api/v1/erp/pay/companies/{object_id}/runs/{month}',
      { path: { object_id: company, month } }, req);
  }

  /** Die gezeigten Abrechnungen freigeben – je Person die Prüfsumme der Vorschau (409, wenn geändert). */
  releasePayRun(company: number, month: string, people: Record<number, string>) {
    return this.call('post', '/api/v1/erp/pay/companies/{object_id}/runs/{month}/release',
      { path: { object_id: company, month }, body: { people } });
  }

  /** Ein Nachlauf, den das ERP nie auszahlt, ist von Hand geregelt – genau dieser Unterschied (`people[].settle`). */
  settleLate(company: number, month: string, person: number, digest: string, reason: string) {
    return this.call('post', '/api/v1/erp/pay/companies/{object_id}/runs/{month}/late/{person}/settle',
      { path: { object_id: company, month, person }, body: { digest, reason } });
  }

  /** Die Zahlungsdatei (pain.001) eines Monats – ein Dokument an der Gesellschaft. */
  payFile(company: number, month: string) {
    return this.call('post', '/api/v1/erp/pay/companies/{object_id}/runs/{month}/file',
      { path: { object_id: company, month } });
  }

  /** Der Zahlungsauftrag des Monats für die zweite Person (E7, Tor T11) – ein Papier, das sie unterschreibt. */
  payOrder(company: number, month: string) {
    return this.call('post', '/api/v1/erp/pay/companies/{object_id}/runs/{month}/order',
      { path: { object_id: company, month } });
  }

  /** Die zweite Person der Lohnzahlungen setzen – leer: die Zahlungsdatei entsteht allein. */
  setPayChecker(company: number, person: number | null) {
    return this.call('put', '/api/v1/erp/pay/companies/{object_id}/checker',
      { path: { object_id: company }, body: { person } });
  }

  /** Die jüngste Zahlungsdatei des Monats ist ausgeführt. */
  payPaid(company: number, month: string, day: string, msgId: string) {
    return this.call('post', '/api/v1/erp/pay/companies/{object_id}/runs/{month}/paid',
      { path: { object_id: company, month }, body: { day, msg_id: msgId } });
  }

  /** Die Abrechnung der Quellensteuer eines Kantons für die Periode, in die `month` fällt. */
  payQst(company: number, body: In<'post', '/api/v1/erp/pay/companies/{object_id}/qst'>) {
    return this.call('post', '/api/v1/erp/pay/companies/{object_id}/qst', { path: { object_id: company }, body });
  }

  /** Das AHV-Akonto einer Periode (JJJJ-MM oder JJJJ-Qn) ist bezahlt – mit dem Betrag der Akontorechnung;
   *  `correction`: der gemeldete Betrag war falsch, dieser ersetzt ihn. */
  payAkonto(company: number, period: string, amount: string, correction: boolean) {
    return this.call('post', '/api/v1/erp/pay/companies/{object_id}/akonto',
      { path: { object_id: company }, body: { period, amount, correction } });
  }

  /** Die Lohnzahlungen einer Gesellschaft je Monat. */
  payPayments(company: number, req?: Req) {
    return this.call('get', '/api/v1/erp/pay/companies/{object_id}/payments', { path: { object_id: company } }, req);
  }

  /** Die Lohnabrechnungen und Zeilen von Hand einer Person – sie selbst und der Admin. */
  personPay(person: number, req?: Req) {
    return this.call('get', '/api/v1/erp/records/{object_id}/pay', { path: { object_id: person } }, req);
  }

  /** Meine Lohnabrechnungen (Konto). */
  myPay(req?: Req) {
    return this.call('get', '/api/v1/auth/me/pay', {}, req);
  }

  /** Eine Zeile von Hand für Person und Monat (nur Admin). */
  addPayLine(person: number, body: In<'post', '/api/v1/erp/records/{object_id}/pay/lines'>) {
    return this.call('post', '/api/v1/erp/records/{object_id}/pay/lines', { path: { object_id: person }, body });
  }

  /** Eine Zeile von Hand zurücknehmen – eine Gegenzeile (nur Admin). */
  voidPayLine(person: number, lineId: number, reason: string) {
    return this.call('post', '/api/v1/erp/records/{object_id}/pay/lines/{line_id}/void',
      { path: { object_id: person, line_id: lineId }, body: { reason } });
  }

  /** Eine Spesenquittung bestätigen – Betrag CHF, Art, Tag, Wort (nur Admin); kommt mit der nächsten
   *  Abrechnung nach Netto. */
  confirmExpense(person: number, document: number,
    body: In<'post', '/api/v1/erp/records/{object_id}/pay/expenses/{document}/confirm'>) {
    return this.call('post', '/api/v1/erp/records/{object_id}/pay/expenses/{document}/confirm',
      { path: { object_id: person, document }, body });
  }

  // ─── Lohn (Durchlauf 3): Austritt und Jahresende ───────────────────────────

  /** Eine Kündigung prüfen, ohne sie zu speichern: Austrittstag Schritt für Schritt (nur Admin). */
  noticePreview(person: number, body: In<'post', '/api/v1/erp/records/{object_id}/staff-facts/notice/preview'>, req?: Req) {
    return this.call('post', '/api/v1/erp/records/{object_id}/staff-facts/notice/preview',
      { path: { object_id: person }, body }, req);
  }

  /** Das Papier «Abredeversicherung» zum Austritt ablegen (nur Admin). */
  payUvg(person: number) {
    return this.call('post', '/api/v1/erp/records/{object_id}/pay/uvg', { path: { object_id: person } });
  }

  /** Der Lohnausweis eines Jahres, wie er jetzt wäre – speichert nichts (nur Admin). */
  payCertificate(person: number, company: number, year: string, req?: Req) {
    return this.call('get', '/api/v1/erp/records/{object_id}/pay/certificates/{company}/{year}',
      { path: { object_id: person, company, year } }, req);
  }

  /** Den Lohnausweis freigeben – mit der Prüfsumme der Vorschau (409 not_filed · correction · stale · released). */
  releaseCertificate(person: number, company: number, year: string, checksum: string) {
    return this.call('post', '/api/v1/erp/records/{object_id}/pay/certificates/{company}/{year}/release',
      { path: { object_id: person, company, year }, body: { checksum } });
  }

  /** Eine Jahresliste (ahv · suva · pk), wie sie jetzt wäre – speichert nichts (nur Admin). */
  payYearList(company: number, year: string, kind: string, req?: Req) {
    return this.call('get', '/api/v1/erp/pay/companies/{object_id}/years/{year}/{kind}',
      { path: { object_id: company, year, kind } }, req);
  }

  /** Eine Jahresliste freigeben – bei der Suva auf Wunsch mit eigener erwarteter Lohnsumme. */
  releaseYearList(company: number, year: string, kind: string, checksum: string, expected?: string | null) {
    return this.call('post', '/api/v1/erp/pay/companies/{object_id}/years/{year}/{kind}/release',
      { path: { object_id: company, year, kind }, body: { checksum, expected: expected ?? null } });
  }

  companyTime(company: number, year?: number, req: Req = {}) {
    return this.call('get', '/api/v1/erp/time/companies/{object_id}',
      { path: { object_id: company }, query: { year: year || undefined } }, req);
  }

  holidayProposal(company: number, year: number) {
    return this.call('get', '/api/v1/erp/time/companies/{object_id}/proposal',
      { path: { object_id: company }, query: { year } });
  }

  addHolidays(company: number, holidays: In<'post', '/api/v1/erp/time/companies/{object_id}/holidays'>['holidays'],
              year: number) {
    return this.call('post', '/api/v1/erp/time/companies/{object_id}/holidays',
      { path: { object_id: company }, query: { year }, body: { holidays } });
  }

  removeHoliday(company: number, id: number, year: number) {
    return this.call('delete', '/api/v1/erp/time/companies/{object_id}/holidays/{holiday_id}',
      { path: { object_id: company, holiday_id: id }, query: { year } });
  }

  setTimeRules(company: number, body: In<'put', '/api/v1/erp/time/companies/{object_id}/rules'>, year: number) {
    return this.call('put', '/api/v1/erp/time/companies/{object_id}/rules',
      { path: { object_id: company }, query: { year }, body });
  }

  /** Womit eine Mail an diese Personen beginnt und endet – Sprache, Anrede, Gruss, wie sie hinausgeht. */
  mailLetter(channel: string, to: number[], documents: number[], order?: number) {
    return this.call('get', '/api/v1/erp/messages/letter', { query: { channel, to, documents, order } });
  }

  messageChannels(req?: Req) {
    return this.call('get', '/api/v1/erp/messages/channels', {}, req);
  }

  /** Das Postfach einer eigenen Gesellschaft oder das eigene persönliche – Adresse, Zustand, darf ich verbinden, darf
   *  ich die übrigen Mails lesen? */
  mailboxes(of: { company?: number; person?: number }, req?: Req) {
    return this.call('get', '/api/v1/erp/messages/mailboxes', { query: of }, req);
  }

  // Übrige Mails: gelesen aus Gmail, nichts gespeichert (`services/mail_rest`).
  restMails(channel: string, q: { spam: boolean; q: string; page?: string }, req?: Req) {
    return this.call('get', '/api/v1/erp/messages/mailboxes/{channel}/rest', { path: { channel }, query: q }, req);
  }

  restMail(channel: string, id: string, req?: Req) {
    return this.call('get', '/api/v1/erp/messages/mailboxes/{channel}/rest/{gmail_id}', { path: { channel, gmail_id: id } }, req);
  }

  /** Eine übrige Mail, wie sie kam; `pictures`: der Server holt auch die Bilder von aussen. */
  restOriginal(channel: string, id: string, pictures: boolean) {
    return this.call('get', '/api/v1/erp/messages/mailboxes/{channel}/rest/{gmail_id}/original', { path: { channel, gmail_id: id }, query: { pictures } });
  }

  /** Ein Anhang einer übrigen Mail als Datei – für den Entwurf eines Dokuments. */
  async restAttachment(channel: string, id: string, index: number, name: string): Promise<File> {
    const route: Route<'get'> = '/api/v1/erp/messages/mailboxes/{channel}/rest/{gmail_id}/attachments/{index}';
    const blob = await this.request<Blob>(fill(route, { path: { channel, gmail_id: id, index } }), {}, 'blob');
    return new File([blob], name, { type: blob.type });
  }

  /** «Ins ERP holen» – `always`: von diesem Absender künftig immer. */
  takeRest(channel: string, id: string, always: boolean) {
    return this.call('post', '/api/v1/erp/messages/mailboxes/{channel}/rest/{gmail_id}/take', { path: { channel, gmail_id: id }, body: { always } });
  }

  /** Über einen Absender entscheiden: immer (`true`), nie (`false`), wieder die gewöhnliche Regel (`null`). */
  decideSender(channel: string, address: string, keep: boolean | null) {
    return this.call('put', '/api/v1/erp/messages/mailboxes/{channel}/senders', { path: { channel }, body: { address, keep } });
  }

  /** Die Adresse bei Google, an der die Zustimmung erteilt wird. */
  connectMailbox(channel: string) {
    return this.call('post', '/api/v1/erp/messages/mailboxes/{channel}/connect', { path: { channel } });
  }

  disconnectMailbox(channel: string) {
    return this.call('delete', '/api/v1/erp/messages/mailboxes/{channel}', { path: { channel } });
  }

  /** Die Nummer der jüngsten Nachricht – steigt sie, ist etwas Neues da (abgeglichen wird ohne Browser). */
  latestMessage() {
    return this.call('get', '/api/v1/erp/messages/latest');
  }
  resendMessage(id: number) {
    return this.call('post', '/api/v1/erp/messages/{message_id}/resend', { path: { message_id: id } });
  }

  /** Eine Notiz zurücknehmen – sie steht danach nirgends mehr (nur wer sie schrieb, und der Admin). */
  retractMessage(id: number) {
    return this.call('post', '/api/v1/erp/messages/{message_id}/retract', { path: { message_id: id } });
  }

  /** Nachrichten und Notizen nach Wörtern – je Datensatz die neueste Fundstelle. */
  searchMessages(q: string, req?: Req) {
    return this.call('get', '/api/v1/erp/messages/search', { query: { q } }, req);
  }

  /** «Für alle öffnen» an einer persönlichen Mail – `whole`: das ganze Gespräch. */
  openMessage(id: number, whole: boolean) {
    return this.call('post', '/api/v1/erp/messages/{message_id}/open', { path: { message_id: id }, body: { whole } });
  }

  /** «Gehört nicht ins ERP» – in Gmail bleibt sie; `never`: vom selben Absender kommt nichts mehr herein. */
  dismissMessage(id: number, never: boolean) {
    return this.call('post', '/api/v1/erp/messages/{message_id}/dismiss', { path: { message_id: id }, body: { never } });
  }

  /** Eine Mail aus dem Verlauf, wie sie kam. */
  messageOriginal(id: number, pictures: boolean) {
    return this.call('get', '/api/v1/erp/messages/{message_id}/original', { path: { message_id: id }, query: { pictures } });
  }

  /** **Das Schloss einer Nachricht** – wer sie sehen darf (`null` = offen). */
  setMessageViewers(id: number, viewers: number[] | null) {
    return this.call('post', '/api/v1/erp/messages/{message_id}/viewers',
      { path: { message_id: id }, body: { viewers } });
  }

  /** **Das Schloss eines Dokuments** – wer es sehen darf (`null` = offen). */
  setDocumentViewers(objectId: number, viewers: number[] | null) {
    return this.call('post', '/api/v1/erp/documents/{object_id}/viewers',
      { path: { object_id: objectId }, body: { viewers } });
  }

  // ─── Aussortierte Anfragen der Website (Spam, `services/spam`) ────────────────
  heldInquiries(company: number, req?: Req) {
    return this.call('get', '/api/v1/erp/inquiries/held', { query: { company } }, req);
  }
  releaseHeld(id: number) {
    return this.call('post', '/api/v1/erp/inquiries/held/{held_id}/release', { path: { held_id: id } });
  }
  discardHeld(id: number) {
    return this.call('post', '/api/v1/erp/inquiries/held/{held_id}/discard', { path: { held_id: id } });
  }

  // ─── Newsletter ────────────────────────────────────────────────────────────

  /** Mein Newsletter – angemeldet oder nicht, und der Satz, dem ich zustimme. */
  myNewsletter() {
    return this.call('get', '/api/v1/auth/me/newsletter');
  }

  setMyNewsletter(subscribed: boolean) {
    return this.call('put', '/api/v1/auth/me/newsletter', { body: { subscribed } });
  }

  /** Zustand und Nachweis einer Person (ERP). */
  personNewsletter(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/newsletter/{object_id}', { path: { object_id: objectId } }, req);
  }

  /** Die Bitte um Bestätigung schicken – anmelden kann das ERP niemanden. */
  inviteNewsletter(objectId: number) {
    return this.call('post', '/api/v1/erp/newsletter/{object_id}/invite', { path: { object_id: objectId } });
  }

  unsubscribeNewsletter(objectId: number) {
    return this.call('post', '/api/v1/erp/newsletter/{object_id}/unsubscribe', { path: { object_id: objectId } });
  }

  // ─── Vorlagen und Aufträge (Neubau E2, `routers/templates` · `routers/orders`) ──────
  /** Der Feed «Vorlage» – die jüngste zuerst, durchsucht auf dem Server (Nummer oder Name). */
  templates(q = '', page: { limit?: number; offset?: number } = {}, req?: Req) {
    return this.call('get', '/api/v1/erp/templates', { query: { q, ...page } }, req);
  }

  template(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/templates/{object_id}', { path: { object_id: objectId } }, req);
  }

  /** Eine Vorlage anlegen – noch ohne Fassung. */
  createTemplate(body: In<'post', '/api/v1/erp/templates'>) {
    return this.call('post', '/api/v1/erp/templates', { body });
  }

  /** Der Name – der Inhalt ändert sich nur mit einer neuen Fassung. */
  updateTemplate(objectId: number, body: In<'patch', '/api/v1/erp/templates/{object_id}'>) {
    return this.call('patch', '/api/v1/erp/templates/{object_id}', { path: { object_id: objectId }, body });
  }

  /** **Die nächste Fassung freigeben** – mit Grund und ohne Lücke (Tor T1). */
  releaseVersion(objectId: number, body: In<'post', '/api/v1/erp/templates/{object_id}/versions'>) {
    return this.call('post', '/api/v1/erp/templates/{object_id}/versions', { path: { object_id: objectId }, body });
  }

  // ─── Artikel (Neubau E8, `routers/articles`) ─────────────────────────────────────────────
  /** Der Feed «Artikel» – der jüngste zuerst, durchsucht auf dem Server (Nummer, «Nr-n» oder Name). */
  articles(q = '', page: { limit?: number; offset?: number } = {}, req?: Req) {
    return this.call('get', '/api/v1/erp/articles', { query: { q, ...page } }, req);
  }

  article(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/articles/{object_id}', { path: { object_id: objectId } }, req);
  }

  /** Einen Artikel anlegen – noch ohne Fassung. */
  createArticle(body: In<'post', '/api/v1/erp/articles'>) {
    return this.call('post', '/api/v1/erp/articles', { body });
  }

  /** Was ohne Fassung am Artikel steht: Mindestbestand, Prüfintervall, Garantie, aktiviert – den Namen nur vor der ersten. */
  updateArticle(objectId: number, body: In<'patch', '/api/v1/erp/articles/{object_id}'>) {
    return this.call('patch', '/api/v1/erp/articles/{object_id}', { path: { object_id: objectId }, body });
  }

  /** Ein geliefertes Stück ist zurück: ab jetzt gehört es wieder uns – frei oder gesperrt. */
  returnPiece(objectId: number, body: In<'post', '/api/v1/erp/pieces/{object_id}/return'>) {
    return this.call('post', '/api/v1/erp/pieces/{object_id}/return', { path: { object_id: objectId }, body });
  }

  /** Der Verkauf eines Artikels: Platz auf der Website, Spanne, was sie zeigt. */
  articleSale(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/articles/{object_id}/sale', { path: { object_id: objectId } }, req);
  }

  /** Platz und Spanne setzen – gilt sofort auf der öffentlichen Website. */
  /** **Das grobe 3D-Modell** (GLB) auf Website und Geräteseite zeigen – ein Mensch hat es angesehen. */
  setSaleModel(objectId: number, model: Blob): Promise<Res<'put', '/api/v1/erp/articles/{object_id}/sale/model'>> {
    const form = new FormData();
    form.append('file', model, 'modell.glb');
    const route: Route<'put'> = '/api/v1/erp/articles/{object_id}/sale/model';
    return this.request(fill(route, { path: { object_id: objectId } }), { method: 'PUT', body: form });
  }

  /** Das 3D-Modell von Website und Geräteseite nehmen. */
  dropSaleModel(objectId: number) {
    return this.call('delete', '/api/v1/erp/articles/{object_id}/sale/model', { path: { object_id: objectId } });
  }

  updateArticleSale(objectId: number, body: In<'patch', '/api/v1/erp/articles/{object_id}/sale'>) {
    return this.call('patch', '/api/v1/erp/articles/{object_id}/sale', { path: { object_id: objectId }, body });
  }

  /** Name und Satz eines Teils von der KI übersetzt – ein Vorschlag, gespeichert ist nichts. */
  suggestSaleTranslations(objectId: number) {
    return this.call('post', '/api/v1/erp/articles/{object_id}/sale/suggestion', { path: { object_id: objectId } });
  }

  /** Die Übersetzungen eines Teils übernehmen. */
  setSaleTranslations(objectId: number, body: In<'put', '/api/v1/erp/articles/{object_id}/sale/translations'>) {
    return this.call('put', '/api/v1/erp/articles/{object_id}/sale/translations', { path: { object_id: objectId }, body });
  }

  /** **Prüfen** – Lücken, Vergleich zur Vorfassung, neue Nummer, zweite Person; nichts gespeichert. */
  checkArticle(objectId: number, body: In<'post', '/api/v1/erp/articles/{object_id}/check'>, req?: Req) {
    return this.call('post', '/api/v1/erp/articles/{object_id}/check', { path: { object_id: objectId }, body }, req);
  }

  /** **Die nächste Fassung freigeben** (T1, R20: Nein legt einen neuen Artikel an – die Antwort ist er). */
  releaseArticleVersion(objectId: number, body: In<'post', '/api/v1/erp/articles/{object_id}/versions'>) {
    return this.call('post', '/api/v1/erp/articles/{object_id}/versions', { path: { object_id: objectId }, body });
  }

  /** **Als zweite Person bestätigen** (T9) – nie, wer freigab. */
  confirmArticleVersion(objectId: number, n: number) {
    return this.call('post', '/api/v1/erp/articles/{object_id}/versions/{n}/confirm', { path: { object_id: objectId, n } });
  }

  /** **Noch einmal nach Onshape** – die Nummer der gültigen Fassung ans Teil; wie es ausging, steht an der Fassung. */
  rewriteArticleOnshape(objectId: number, n: number) {
    return this.call('post', '/api/v1/erp/articles/{object_id}/versions/{n}/onshape', { path: { object_id: objectId, n } });
  }

  /** **Merkmale, die Artikel schon tragen** – die häufigsten zuerst. */
  articleTags(q: string, req?: Req) {
    return this.call('get', '/api/v1/erp/articles/tags', { query: { q } }, req);
  }

  /** **STEP holen** – das Teil aus Onshape wird ein Dokument «3D-Modell» am Artikel. */
  articleStep(objectId: number, body: In<'post', '/api/v1/erp/articles/{object_id}/step'>) {
    return this.call('post', '/api/v1/erp/articles/{object_id}/step', { path: { object_id: objectId }, body });
  }

  /** **Das Etikett** einer Fassung (62 × 29 mm) als HTML – zum Drucken im Browser. */
  async articleLabel(objectId: number, n: number): Promise<string> {
    const route: Route<'get'> = '/api/v1/erp/articles/{object_id}/label';
    const blob = await this.request<Blob>(fill(route, { path: { object_id: objectId }, query: { n } }), {}, 'blob');
    return blob.text();
  }

  /** Das Paket einer Fassung für den Lieferanten (ZIP): 3D-Modell, Zeichnungen, Zuschnitte. */
  articlePackage(objectId: number, n: number) {
    const route: Route<'get'> = '/api/v1/erp/articles/{object_id}/versions/{n}/package';
    return this.request<Blob>(fill(route, { path: { object_id: objectId, n } }), {}, 'blob');
  }

  /** **Der Bestand am Artikel** (E9): «frei bei uns», die Stücke, ob unter dem Mindestbestand. */
  articleStock(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/articles/{object_id}/pieces', { path: { object_id: objectId } }, req);
  }

  /** Der Filter «Stücke» im Feed – das jüngste zuerst, durchsucht auf dem Server. */
  pieces(q = '', page: { limit?: number; offset?: number } = {}, req?: Req) {
    return this.call('get', '/api/v1/erp/pieces/list', { query: { q, ...page } }, req);
  }

  /** **Stücke suchen, zu einem Zweck** – greifen (frei zuerst) oder Ort zum Umlagern (Lagerplätze zuerst); je Treffer der
   *  Zustand, verschrottete nicht. */
  searchPieces(q: string, purpose: 'grip' | 'place') {
    return this.call('get', '/api/v1/erp/pieces', { query: { q, for: purpose } });
  }

  /** Die Ware-Zeilen der Lieferantenrechnungen eines Lieferanten, auf denen noch etwas eingehen kann (Einstand). */
  openLines(objectId: number, party: number, company?: number | null) {
    return this.call('get', '/api/v1/erp/articles/{object_id}/pieces/lines',
      { path: { object_id: objectId }, query: { party, company: company ?? undefined } });
  }

  /** **Stücke entstehen lassen** am Artikel – vom Lieferanten, vom Kunden oder gefunden; je Stück eine Nummer. */
  receivePieces(objectId: number, body: In<'post', '/api/v1/erp/articles/{object_id}/pieces'>) {
    return this.call('post', '/api/v1/erp/articles/{object_id}/pieces', { path: { object_id: objectId }, body });
  }

  /** Ein Stück: Ort, Kette, Herkunft, Sperre, das Schloss «Verschrotten» (T12). */
  piece(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/pieces/{object_id}', { path: { object_id: objectId } }, req);
  }

  /** Wie das Stück heisst (frei, leer erlaubt) und wem es seit wann gehört (leer = uns) – was fehlt, bleibt. */
  updatePiece(objectId: number, body: PieceUpdate) {
    return this.call('patch', '/api/v1/erp/pieces/{object_id}', { path: { object_id: objectId }, body: { sure: false, ...body } });
  }

  /** **Umlagern** – an einen Lagerplatz, eine Person oder Firma. */
  movePiece(objectId: number, body: In<'post', '/api/v1/erp/pieces/{object_id}/move'>) {
    return this.call('post', '/api/v1/erp/pieces/{object_id}/move', { path: { object_id: objectId }, body });
  }

  /** **Sperren** mit Grund (R17) – `also`: was davon abgeteilt oder aus demselben Los ist und mitgesperrt wird. */
  blockPiece(objectId: number, reason: string, also: number[] = []) {
    return this.call('post', '/api/v1/erp/pieces/{object_id}/block', { path: { object_id: objectId }, body: { reason, also } });
  }

  /** **Der Rückruf** (U137) – welche Kunden etwas Gesperrtes davon haben. */
  recalls(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/recalls/{object_id}', { path: { object_id: objectId } }, req);
  }

  /** «Kunde informiert» – wie, und freiwillig eine Notiz. */
  recallInformed(objectId: number, body: In<'post', '/api/v1/erp/recalls/{object_id}/informed'>) {
    return this.call('post', '/api/v1/erp/recalls/{object_id}/informed', { path: { object_id: objectId }, body });
  }

  /** «Rückruf aufheben» – ein Fehlalarm, nachdem das Stück gegriffen oder verschrottet ist. */
  recallClear(objectId: number, block: string, reason: string) {
    return this.call('post', '/api/v1/erp/recalls/{object_id}/clear', { path: { object_id: objectId }, body: { block, reason } });
  }

  recallUndo(objectId: number, id: number) {
    return this.call('post', '/api/v1/erp/recalls/{object_id}/informed/undo', { path: { object_id: objectId }, body: { id } });
  }

  /** **Sperre aufheben** mit Grund. */
  unblockPiece(objectId: number, reason: string) {
    return this.call('post', '/api/v1/erp/pieces/{object_id}/unblock', { path: { object_id: objectId }, body: { reason } });
  }

  /** **Verschrotten** mit Grund (R7) – ein Versehen nimmt `restorePiece` zurück; ab dem Verlust des Tors T12 erst nach der zweiten Person. */
  scrapPiece(objectId: number, reason: string) {
    return this.call('post', '/api/v1/erp/pieces/{object_id}/scrap', { path: { object_id: objectId }, body: { reason } });
  }

  /** **Zurücknehmen** – verschrottet (oder «gab es nie») aus Versehen, mit Grund; das Stück ist wieder, wo es war. */
  restorePiece(objectId: number, reason: string) {
    return this.call('post', '/api/v1/erp/pieces/{object_id}/scrap/undo', { path: { object_id: objectId }, body: { reason } });
  }

  /** **Auftrag zum Verschrotten** – das Papier, das die zweite Person unterschreibt (T12). */
  scrapPaper(objectId: number, reason: string) {
    return this.call('post', '/api/v1/erp/pieces/{object_id}/scrap/paper', { path: { object_id: objectId }, body: { reason } });
  }

  /** **Das Etikett** eines Stücks (62 × 29 mm, QR mit seiner Nummer) als HTML. */
  async pieceLabel(objectId: number): Promise<string> {
    const route: Route<'get'> = '/api/v1/erp/pieces/{object_id}/label';
    const blob = await this.request<Blob>(fill(route, { path: { object_id: objectId } }), {}, 'blob');
    return blob.text();
  }

  /** **Die Schilder** zum Stück und, was zu jedem noch fehlt. */
  piecePlates(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/pieces/{object_id}/plates', { path: { object_id: objectId } }, req);
  }

  /** **Ein Schild** in wahrer Grösse als HTML – zum Drucken oder als PDF für die Gravur. */
  async piecePlate(objectId: number, kind: string): Promise<string> {
    const route: Route<'get'> = '/api/v1/erp/pieces/{object_id}/plate/{kind}';
    const blob = await this.request<Blob>(fill(route, { path: { object_id: objectId, kind } }), {}, 'blob');
    return blob.text();
  }

  /** Die Stücke, die gerade in einem Auftrag stecken. */
  orderPieces(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/orders/{object_id}/pieces', { path: { object_id: objectId } }, req);
  }

  /** **Ein Stück greifen** für den Auftrag (R8: nie in zwei laufenden; gesperrt nur mit Grund, R17). */
  gripPiece(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/pieces'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/pieces', { path: { object_id: objectId }, body });
  }

  /** **Stücke anlegen** – die neuen Stücke eines Auftrags, der mit ihnen beginnt, nach Zusage bzw. Anzahlung. */
  makePieces(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/pieces/new'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/pieces/new', { path: { object_id: objectId }, body });
  }

  /** **Loslassen** – falsch gegriffen: wieder frei. Mit Grund (und weiteren): zu viel angelegt, es gab sie nie. */
  releasePiece(objectId: number, piece: number, reason: string | null = null, also: number[] = []) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/pieces/{piece}/release',
      { path: { object_id: objectId, piece }, body: { reason, also } });
  }

  /** **Nur Geliefertes verrechnen** – die Position zählt danach, was gut geliefert ist (18 statt 20), mit Grund. */
  billDelivered(objectId: number, line: number, reason: string) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/lines/{line_id}/delivered',
      { path: { object_id: objectId, line_id: line }, body: { reason } });
  }

  // ─── Neubau E10a: Schritte, «Jetzt», Stunden (`routers/steps`) ─────────────────────────

  /** Der Ablauf eines Auftrags – je Schritt der Stand je Stück, wer dran ist, das Protokoll, die Stunden. */
  orderSteps(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/orders/{object_id}/steps', { path: { object_id: objectId } }, req);
  }

  /** **«‹Schritt› erledigen»** an einem Stück – der Reihe nach; ohne Scan mit Grund (R57). */
  stepDone(objectId: number, n: number, body: In<'post', '/api/v1/erp/orders/{object_id}/steps/{n}/done'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/steps/{n}/done', { path: { object_id: objectId, n }, body });
  }

  /** **«Nicht nötig»** an einem «manchmal»-Schritt, mit Grund (R36). */
  stepSkip(objectId: number, n: number, reason: string) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/steps/{n}/skip', { path: { object_id: objectId, n }, body: { reason } });
  }

  /** Zurücknehmen – gleich danach ohne Grund, sonst mit Grund. */
  stepUndo(objectId: number, fact: number, reason: string | null) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/steps/facts/{fact_id}/undo',
      { path: { object_id: objectId, fact_id: fact }, body: { reason } });
  }

  // ─── Neubau E14: Termine, Woche, Fristen, Kosten, Anlagen (`routers/planning`) ─────────
  /** Die Termine eines Auftrags – je Schritt höchstens einer. */
  orderDates(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/orders/{object_id}/dates', { path: { object_id: objectId } }, req);
  }

  /** Den Termin eines Schritts setzen; ohne Tag entfernen. Er ordnet nur, gesperrt wird nichts (R52). */
  setStepDate(objectId: number, n: number, body: In<'put', '/api/v1/erp/orders/{object_id}/steps/{n}/date'>) {
    return this.call('put', '/api/v1/erp/orders/{object_id}/steps/{n}/date', { path: { object_id: objectId, n }, body });
  }

  /** **Die Woche** (R53) – Geplantes mit Hinweisen, wer fehlt, was fertig sein soll. */
  week(day: string | null, req?: Req) {
    return this.call('get', '/api/v1/erp/week', { query: { day } }, req);
  }

  // ─── Neubau E15: Wiederholung, Miete, «Ware fehlt» (`routers/loops`) ─────────
  /** Die Wiederholung eines Auftrags bzw. der Mietvertrag – an jedem Auftrag der Kette derselbe. */
  orderLoop(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/orders/{object_id}/loop', { path: { object_id: objectId } }, req);
  }

  /** **Wiederholen** – Takt, erster Termin, Ende; mit einer Position «Vermietung» ein Mietvertrag. */
  startLoop(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/loop'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/loop', { path: { object_id: objectId }, body });
  }

  /** Den nächsten Auftrag jetzt anlegen. */
  nextLoop(objectId: number) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/loop/next', { path: { object_id: objectId } });
  }

  /** Den nächsten Termin auslassen, mit Grund. */
  skipLoop(objectId: number, on: string, reason: string) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/loop/skip', { path: { object_id: objectId }, body: { on, reason } });
  }

  /** **Kündigen zum** (R76). */
  endLoop(objectId: number, on: string, reason: string) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/loop/end', { path: { object_id: objectId }, body: { on, reason } });
  }

  /** Trotz Mahnung weiterliefern bzw. weitervermieten, mit Grund (R75). */
  keepLoop(objectId: number, reason: string) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/loop/keep', { path: { object_id: objectId }, body: { reason } });
  }

  /** Was von einem Artikel für die nächsten Wiederholungen fehlt und was unterwegs ist. */
  articleSupply(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/articles/{object_id}/supply', { path: { object_id: objectId } }, req);
  }

  /** **«Bestellt»** – die Meldung ruht, bis die Ware da sein müsste. */
  markOrdered(objectId: number, quantity: string) {
    return this.call('post', '/api/v1/erp/articles/{object_id}/ordered', { path: { object_id: objectId }, body: { quantity } });
  }

  /** **«Kommt nicht mehr»** – was von einem «Bestellt» noch fehlt, ist nicht mehr unterwegs, mit Grund. */
  dropOrdered(objectId: number, ordered: number, reason: string) {
    return this.call('post', '/api/v1/erp/articles/{object_id}/ordered/{order_id}/drop',
      { path: { object_id: objectId, order_id: ordered }, body: { reason } });
  }

  /** Der Entwurf eines Auftrags aus einer Anfrage der Website – angelegt wird nichts. */
  inquiryDraft(messageId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/inquiries/{message_id}/order', { path: { message_id: messageId } }, req);
  }

  /** Die Aufträge einer Person oder einer Firma (die aller ihrer Personen) – der jüngste zuerst, höchstens 50. */
  partyOrders(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/records/{object_id}/orders', { path: { object_id: objectId } }, req);
  }

  /** Die Fristen an einem Stück, einer Person oder einer Firma (R54). */
  deadlines(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/deadlines/{object_id}', { path: { object_id: objectId } }, req);
  }

  /** **«Abgelöst durch …»** (`by`) oder **«Nicht mehr erinnern»** (mit Grund) – nur für dieses «gültig bis». */
  dropDeadline(objectId: number, document: number, how: { by: number } | { reason: string }) {
    return this.call('post', '/api/v1/erp/deadlines/{object_id}/drop', { path: { object_id: objectId }, body: { document, ...how } });
  }

  /** Der Vorschlag für das nächste «gültig bis» eines Stücks (R55). */
  nextCheck(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/pieces/{object_id}/next-check', { path: { object_id: objectId } }, req);
  }

  /** Was laut ERP noch in einem Gerät steckt – wählbar beim Ausbau. */
  pieceInside(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/pieces/{object_id}/inside', { path: { object_id: objectId } }, req);
  }

  /** Was ein Auftrag kostet (R72) – nur der Admin. */
  orderCosts(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/orders/{object_id}/costs', { path: { object_id: objectId } }, req);
  }

  /** Die Stunden einer eigenen Gesellschaft in einem Jahr und der Arbeitssatz – nur der Admin. */
  companyResult(objectId: number, year: number, req?: Req) {
    return this.call('get', '/api/v1/erp/companies/{object_id}/result', { path: { object_id: objectId }, query: { year } }, req);
  }

  /** Die MWST eines Quartals: Ziffern mit ihren Papieren, was zu bezahlen ist, was fehlt – nur der Admin. */
  companyVat(objectId: number, quarter: string | null, req?: Req) {
    return this.call('get', '/api/v1/erp/companies/{object_id}/vat', { path: { object_id: objectId }, query: { quarter } }, req);
  }

  enterVat(objectId: number, body: In<'post', '/api/v1/erp/companies/{object_id}/vat/entries'>) {
    return this.call('post', '/api/v1/erp/companies/{object_id}/vat/entries', { path: { object_id: objectId }, body });
  }

  voidVat(objectId: number, entry: number, body: In<'post', '/api/v1/erp/companies/{object_id}/vat/entries/{entry_id}/void'>) {
    return this.call('post', '/api/v1/erp/companies/{object_id}/vat/entries/{entry_id}/void',
      { path: { object_id: objectId, entry_id: entry }, body });
  }

  /** Ein Quartal freigeben: Zahlen fest, Datei für die ESTV, Bücher zu. */
  releaseVat(objectId: number, body: In<'post', '/api/v1/erp/companies/{object_id}/vat/releases'>) {
    return this.call('post', '/api/v1/erp/companies/{object_id}/vat/releases', { path: { object_id: objectId }, body });
  }

  /** Vermerken, dass eine Freigabe bei der ESTV eingereicht ist. */
  submitVat(objectId: number, release: number, body: In<'post', '/api/v1/erp/companies/{object_id}/vat/releases/{release_id}/submitted'>) {
    return this.call('post', '/api/v1/erp/companies/{object_id}/vat/releases/{release_id}/submitted',
      { path: { object_id: objectId, release_id: release }, body });
  }

  /** Das Paket einer Freigabe (ZIP) – für den Treuhänder. */
  vatPackage(objectId: number, release: number) {
    const route: Route<'get'> = '/api/v1/erp/companies/{object_id}/vat/releases/{release_id}/package';
    return this.request<Blob>(fill(route, { path: { object_id: objectId, release_id: release } }), {}, 'blob');
  }

  /** Bilanz und Gewinn am Ende eines Monats (leer = jetzt) – nur der Admin. */
  companyLedger(objectId: number, month: string | null, req?: Req) {
    return this.call('get', '/api/v1/erp/companies/{object_id}/ledger', { path: { object_id: objectId }, query: { month } }, req);
  }

  /** Ein Konto in einem Monat: Anfangsstand, Buchungen, Endstand. */
  ledgerSheet(objectId: number, account: number, month: string, req?: Req) {
    return this.call('get', '/api/v1/erp/companies/{object_id}/ledger/accounts/{account}',
      { path: { object_id: objectId, account }, query: { month } }, req);
  }

  rebookLedger(objectId: number, body: In<'post', '/api/v1/erp/companies/{object_id}/ledger/moves'>) {
    return this.call('post', '/api/v1/erp/companies/{object_id}/ledger/moves', { path: { object_id: objectId }, body });
  }

  /** Was die Umbuchung ändern würde – je Zeile vorher und nachher, nichts gespeichert. */
  previewLedgerMove(objectId: number, query: { origin: number; to: number; amount: string; day?: string; year?: number }, req?: Req) {
    return this.call('get', '/api/v1/erp/companies/{object_id}/ledger/moves/preview', { path: { object_id: objectId }, query }, req);
  }

  undoLedgerMove(objectId: number, move: number, body: In<'post', '/api/v1/erp/companies/{object_id}/ledger/moves/{move_id}/undo'>) {
    return this.call('post', '/api/v1/erp/companies/{object_id}/ledger/moves/{move_id}/undo',
      { path: { object_id: objectId, move_id: move }, body });
  }

  /** Abgeschlossene Monate festschreiben, die es noch nicht sind. */
  postLedger(objectId: number) {
    return this.call('post', '/api/v1/erp/companies/{object_id}/ledger/post', { path: { object_id: objectId } });
  }

  /** Ein Jahr der Buchhaltung als ZIP – für den Treuhänder. */
  ledgerExport(objectId: number, year: number) {
    const route: Route<'get'> = '/api/v1/erp/companies/{object_id}/ledger/export';
    return this.request<Blob>(`${fill(route, { path: { object_id: objectId } })}?year=${year}`, {}, 'blob');
  }

  /** Der Jahresabschluss (leer = das älteste offene Jahr) – nur der Admin. */
  yearEnd(objectId: number, year: number | null, req?: Req) {
    return this.call('get', '/api/v1/erp/companies/{object_id}/year', { path: { object_id: objectId }, query: { year } }, req);
  }

  setFirstYear(objectId: number, body: In<'post', '/api/v1/erp/companies/{object_id}/year/first'>) {
    return this.call('post', '/api/v1/erp/companies/{object_id}/year/first', { path: { object_id: objectId }, body });
  }

  decideYearCard(objectId: number, year: number, item: string, body: In<'post', '/api/v1/erp/companies/{object_id}/year/{year}/cards/{item}'>) {
    return this.call('post', '/api/v1/erp/companies/{object_id}/year/{year}/cards/{item}', { path: { object_id: objectId, year, item }, body });
  }

  addYearRow(objectId: number, year: number, body: In<'post', '/api/v1/erp/companies/{object_id}/year/{year}/rows'>) {
    return this.call('post', '/api/v1/erp/companies/{object_id}/year/{year}/rows', { path: { object_id: objectId, year }, body });
  }

  removeYearRow(objectId: number, year: number, row: number) {
    return this.call('post', '/api/v1/erp/companies/{object_id}/year/{year}/rows/{row_id}/remove', { path: { object_id: objectId, year, row_id: row } });
  }

  setYearNotes(objectId: number, year: number, body: In<'post', '/api/v1/erp/companies/{object_id}/year/{year}/notes'>) {
    return this.call('post', '/api/v1/erp/companies/{object_id}/year/{year}/notes', { path: { object_id: objectId, year }, body });
  }

  /** Jahresrechnung und Inventar als Papier – zum Unterschreiben von Hand. */
  makeYearPaper(objectId: number, year: number, body: In<'post', '/api/v1/erp/companies/{object_id}/year/{year}/paper'>) {
    return this.call('post', '/api/v1/erp/companies/{object_id}/year/{year}/paper', { path: { object_id: objectId, year }, body });
  }

  reopenYear(objectId: number, year: number, body: In<'post', '/api/v1/erp/companies/{object_id}/year/{year}/reopen'>) {
    return this.call('post', '/api/v1/erp/companies/{object_id}/year/{year}/reopen', { path: { object_id: objectId, year }, body });
  }

  approveYear(objectId: number, year: number, body: In<'post', '/api/v1/erp/companies/{object_id}/year/{year}/approve'>) {
    return this.call('post', '/api/v1/erp/companies/{object_id}/year/{year}/approve', { path: { object_id: objectId, year }, body });
  }

  /** Die Zählliste zum Lager am Jahresende (Tabelle). */
  countingList(objectId: number, year: number) {
    const route: Route<'get'> = '/api/v1/erp/companies/{object_id}/year/{year}/counting';
    return this.request<Blob>(fill(route, { path: { object_id: objectId, year } }), {}, 'blob');
  }

  /** Das Verzeichnis der Anlagen an einem Stichtag – nur der Admin. */
  companyAssets(objectId: number, day: string | null, req?: Req) {
    return this.call('get', '/api/v1/erp/companies/{object_id}/assets', { path: { object_id: objectId }, query: { day } }, req);
  }

  /** Die Anlage an einem Stück: Einträge, Buchwert, Abgang – nur der Admin. */
  pieceConformity(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/pieces/{object_id}/conformity', { path: { object_id: objectId } }, req);
  }

  setConformityCase(objectId: number, body: In<'put', '/api/v1/erp/pieces/{object_id}/conformity/case'>) {
    return this.call('put', '/api/v1/erp/pieces/{object_id}/conformity/case', { path: { object_id: objectId }, body });
  }

  setConformityData(objectId: number, body: In<'put', '/api/v1/erp/pieces/{object_id}/conformity/data'>) {
    return this.call('put', '/api/v1/erp/pieces/{object_id}/conformity/data', { path: { object_id: objectId }, body });
  }

  setConformityPoint(objectId: number, point: string, body: In<'put', '/api/v1/erp/pieces/{object_id}/conformity/points/{point}'>) {
    return this.call('put', '/api/v1/erp/pieces/{object_id}/conformity/points/{point}', { path: { object_id: objectId, point }, body });
  }

  /** Eine übernommene Antwort für dieses Stück bestätigen. */
  confirmConformity(objectId: number, point: string) {
    return this.call('post', '/api/v1/erp/pieces/{object_id}/conformity/confirm/{point}', { path: { object_id: objectId, point } });
  }

  /** Antworten von einem anderen Stück übernehmen. */
  takeOverConformity(objectId: number, source: number) {
    return this.call('post', '/api/v1/erp/pieces/{object_id}/conformity/take-over', { path: { object_id: objectId }, body: { source } });
  }

  pieceAsset(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/pieces/{object_id}/asset', { path: { object_id: objectId } }, req);
  }

  enterAsset(objectId: number, body: In<'post', '/api/v1/erp/pieces/{object_id}/asset'>) {
    return this.call('post', '/api/v1/erp/pieces/{object_id}/asset', { path: { object_id: objectId }, body });
  }

  retireAsset(objectId: number, body: In<'post', '/api/v1/erp/pieces/{object_id}/asset/retire'>) {
    return this.call('post', '/api/v1/erp/pieces/{object_id}/asset/retire', { path: { object_id: objectId }, body });
  }

  voidAsset(objectId: number, row: number, reason: string) {
    return this.call('post', '/api/v1/erp/pieces/{object_id}/asset/{row_id}/void',
      { path: { object_id: objectId, row_id: row }, body: { reason } });
  }

  // ─── Neubau E13: der Schluss (`routers/finish`) ───────────────────────────────────────
  /** Der Schluss eines Auftrags – je Stück wohin, die Papiere, die Befunde ohne Nachweis. */
  orderFinish(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/orders/{object_id}/finish', { path: { object_id: objectId } }, req);
  }

  /** **«Abschliessen»** – ein Stück verlässt den Auftrag (T5, T6, T10). */
  finishPiece(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/finish'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/finish', { path: { object_id: objectId }, body });
  }

  /** Einen Schluss mit Grund zurücknehmen. */
  undoFinish(objectId: number, finish: number, reason: string) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/finish/{finish_id}/undo',
      { path: { object_id: objectId, finish_id: finish }, body: { reason } });
  }

  /** Den Lieferschein am Auftrag erstellen. */
  makeDelivery(objectId: number) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/finish/delivery', { path: { object_id: objectId } });
  }

  /** Je Stück ein eigenes Prüfprotokoll erstellen – alle oder keines. */
  makeProtocols(objectId: number, rows: { piece: number; valid_until: string | null }[]) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/finish/protocol', { path: { object_id: objectId }, body: { rows } });
  }

  /** Die Konformitätserklärung eines Stücks erstellen – sie gilt erst unterschrieben (R48). */
  makeConformity(objectId: number, piece: number, language: Lang) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/finish/conformity', { path: { object_id: objectId }, body: { piece, language } });
  }

  /** **Befund ohne Nachweis bestätigen** (R47) – nie, wer es machte. */
  confirmProof(objectId: number, fact: number, reason: string) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/proofs/{fact_id}/confirm',
      { path: { object_id: objectId, fact_id: fact }, body: { reason } });
  }

  /** Ein geliefertes Stück auf eine Position setzen bzw. wegnehmen (S3). */
  linePiece(objectId: number, line: number, piece: number) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/lines/{line_id}/pieces',
      { path: { object_id: objectId, line_id: line }, body: { piece } });
  }

  dropLinePiece(objectId: number, line: number, piece: number) {
    return this.call('delete', '/api/v1/erp/orders/{object_id}/lines/{line_id}/pieces/{piece}',
      { path: { object_id: objectId, line_id: line, piece } });
  }

  /** Der Versand eines bezahlten Auftrags ab Lager (`services/shipping`). */
  orderShipping(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/orders/{object_id}/shipping', { path: { object_id: objectId } }, req);
  }

  /** «Versendet» bzw. «Abgeholt»: abschliessen, Lieferschein, Rechnung, Mail – in einem Zug. */
  shipOrder(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/shipping'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/shipping', { path: { object_id: objectId }, body });
  }

  /** «Bereit zum Abholen» – der Kunde erfährt es. */
  orderReady(objectId: number) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/shipping/ready', { path: { object_id: objectId } });
  }

  /** Direkt bestellen auf der Website: Schalter, Pause, Versandpreise. */
  shop(req?: Req) {
    return this.call('get', '/api/v1/erp/shop', {}, req);
  }

  updateShop(body: In<'patch', '/api/v1/erp/shop'>) {
    return this.call('patch', '/api/v1/erp/shop', { body });
  }

  /** Nachweise und Unterzeichner der KE einer eigenen Gesellschaft. */
  companyFinish(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/companies/{object_id}/finish', { path: { object_id: objectId } }, req);
  }

  setProofRules(objectId: number, rules: { skill: string; art: string }[]) {
    return this.call('put', '/api/v1/erp/companies/{object_id}/finish/proofs', { path: { object_id: objectId }, body: { rules } });
  }

  setConformitySigner(objectId: number, person: number | null, role: string | null) {
    return this.call('put', '/api/v1/erp/companies/{object_id}/finish/signer', { path: { object_id: objectId }, body: { person, function: role } });
  }

  /** Die Garantiefälle einer eigenen Gesellschaft in einem Jahr (Positionen mit gedecktem Stück). */
  companyClaims(objectId: number, year: number, req?: Req) {
    return this.call('get', '/api/v1/erp/companies/{object_id}/claims', { path: { object_id: objectId }, query: { year } }, req);
  }

  /** **Abteilen** – ein Teil eines Stücks wird ein eigenes, frei bei uns oder im laufenden Auftrag. */
  splitPiece(objectId: number, quantity: string) {
    return this.call('post', '/api/v1/erp/pieces/{object_id}/split', { path: { object_id: objectId }, body: { quantity } });
  }

  /** Eine Offerte oder Rechnung kam ohne Mail zur Partei – gedruckt oder per Post. */
  handOver(objectId: number) {
    return this.call('post', '/api/v1/erp/documents/{object_id}/handed', { path: { object_id: objectId } });
  }

  /** Wie viele Tage vor «gültig bis» das ERP erinnert – leer: der Vorlauf des Artikels, sonst 30. */
  setLeadDays(objectId: number, days: number | null) {
    return this.call('post', '/api/v1/erp/documents/{object_id}/valid-until',
      { path: { object_id: objectId }, body: { lead_days: days } });
  }

  /** «Gültig bis» eines Dokuments (ein Nachweis, R47). */
  setValidUntil(objectId: number, validUntil: string | null) {
    return this.call('post', '/api/v1/erp/documents/{object_id}/valid-until',
      { path: { object_id: objectId }, body: { valid_until: validUntil } });
  }

  // ─── Neubau E11: Prüfen, Abweichungen, neue Fassung (`routers/steps`) ─────────────────
  /** **Als zweite Person prüfen** (R33, T3) – die Prüfpunkte «jemand anderes» an einem Stück. */
  stepCheck(objectId: number, n: number, body: In<'post', '/api/v1/erp/orders/{object_id}/steps/{n}/check'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/steps/{n}/check', { path: { object_id: objectId, n }, body });
  }

  /** **Eine Antwort berichtigen** – mit Grund, die alte bleibt im Protokoll. */
  correctAnswer(objectId: number, answer: number, body: In<'post', '/api/v1/erp/orders/{object_id}/steps/answers/{answer_id}/correct'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/steps/answers/{answer_id}/correct',
      { path: { object_id: objectId, answer_id: answer }, body });
  }

  /** **Einen Prüfpunkt weglassen** (R37) – mit Grund, gilt erst mit der Bestätigung (T8). */
  dropCheck(objectId: number, n: number, body: In<'post', '/api/v1/erp/orders/{object_id}/steps/{n}/drop'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/steps/{n}/drop', { path: { object_id: objectId, n }, body });
  }

  /** Ein verlangtes Weglassen **zurückziehen** bzw. ablehnen – mit Grund. */
  withdrawDeviation(objectId: number, deviation: number, reason: string) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/deviations/{deviation_id}/withdraw',
      { path: { object_id: objectId, deviation_id: deviation }, body: { reason } });
  }

  /** **Schritt dazu, nur hier** (R86) – gilt nur in diesem Auftrag, mit Grund; die Vorlage ändert sich nicht. */
  addStep(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/steps'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/steps', { path: { object_id: objectId }, body });
  }

  /** **Anders gemacht** (R38) – eine Abweichung mit Grund, mit Geld oder ohne. */
  addDeviation(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/deviations'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/deviations', { path: { object_id: objectId }, body });
  }

  /** **Eine Abweichung bestätigen** (T8) – nie, wer sie verlangte. */
  confirmDeviation(objectId: number, deviation: number) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/deviations/{deviation_id}/confirm',
      { path: { object_id: objectId, deviation_id: deviation } });
  }

  /** **Verrechnen?** – eine Position am Auftrag, Preis 0 = Kulanz. */
  billDeviation(objectId: number, deviation: number, body: In<'post', '/api/v1/erp/orders/{object_id}/deviations/{deviation_id}/bill'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/deviations/{deviation_id}/bill',
      { path: { object_id: objectId, deviation_id: deviation }, body });
  }

  /** **Eine Entnahme verrechnen bzw. anrechnen** (E12, R16) – eine Position am Auftrag. */
  useBill(objectId: number, use: number, body: In<'post', '/api/v1/erp/orders/{object_id}/uses/{use_id}/bill'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/uses/{use_id}/bill',
      { path: { object_id: objectId, use_id: use }, body });
  }

  /** **Im Preis enthalten** bzw. **beigestellt** – je Entnahme genau einmal (E12). */
  usesIncluded(objectId: number, uses: number[]) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/uses/included', { path: { object_id: objectId }, body: { uses } });
  }

  /** **Neue Fassung der Vorlage** übernehmen oder die bisherige behalten (R24). */
  decideVersion(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/version'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/version', { path: { object_id: objectId }, body });
  }

  /** **Fassung einer Vorlage bestätigen** als zweite Person (T9) – nie, wer freigab. */
  confirmTemplateVersion(objectId: number, n: number) {
    return this.call('post', '/api/v1/erp/templates/{object_id}/versions/{n}/confirm', { path: { object_id: objectId, n } });
  }

  /** Meine Aufgabe loslassen – die Zeit läuft danach auf keine Aufgabe. */
  letGo() {
    return this.call('post', '/api/v1/erp/tasks/let-go');
  }

  /** Stunden einer Person je Auftrag (aus «Nehmen» abgeleitet) – in einem Monat «JJJJ-MM» oder einem Jahr «JJJJ». */
  timeOrders(person: number, period: string, req?: Req) {
    const query = period.length === 4 ? { year: Number(period) } : { month: period };
    return this.call('get', '/api/v1/erp/time/{object_id}/orders', { path: { object_id: person }, query }, req);
  }

  /** Der Feed «Auftrag» – der jüngste zuerst, durchsucht auf dem Server (Nummer oder Titel). */
  orders(q = '', page: { limit?: number; offset?: number } = {}, req?: Req) {
    return this.call('get', '/api/v1/erp/orders', { query: { q, ...page } }, req);
  }

  order(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/orders/{object_id}', { path: { object_id: objectId } }, req);
  }

  /** Einen Auftrag anlegen – Anlegen ist Freigeben (R24). */
  createOrder(body: In<'post', '/api/v1/erp/orders'>) {
    return this.call('post', '/api/v1/erp/orders', { body });
  }

  /** Titel oder Termine – die Fassung bleibt (R24). */
  updateOrder(objectId: number, body: In<'patch', '/api/v1/erp/orders/{object_id}'>) {
    return this.call('patch', '/api/v1/erp/orders/{object_id}', { path: { object_id: objectId }, body });
  }

  // ─── Geld am Auftrag (Neubau E2, `routers/money`) ───────────────────────────
  /** Der Abschnitt «Geld»: Positionen, Summen je Satz, gestellte Rechnungen, `may_issue` mit Satz. */
  orderMoney(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/orders/{object_id}/money', { path: { object_id: objectId } }, req);
  }

  addOrderLine(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/lines'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/lines', { path: { object_id: objectId }, body });
  }

  changeOrderLine(objectId: number, lineId: number, body: In<'patch', '/api/v1/erp/orders/{object_id}/lines/{line_id}'>) {
    return this.call('patch', '/api/v1/erp/orders/{object_id}/lines/{line_id}',
      { path: { object_id: objectId, line_id: lineId }, body });
  }

  dropOrderLine(objectId: number, lineId: number) {
    return this.call('delete', '/api/v1/erp/orders/{object_id}/lines/{line_id}',
      { path: { object_id: objectId, line_id: lineId } });
  }

  /** Die Zahlungsfrist des Belegs. */
  setOrderTerms(objectId: number, body: In<'patch', '/api/v1/erp/orders/{object_id}/money'>) {
    return this.call('patch', '/api/v1/erp/orders/{object_id}/money', { path: { object_id: objectId }, body });
  }

  /** Das Rechnungspapier ohne Nummer – nichts gespeichert, keine Nummer gezogen. */
  invoicePreview(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/invoice/preview'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/invoice/preview', { path: { object_id: objectId }, body });
  }

  /** Rechnung stellen ohne Mail: Nummer, Papier (Dokument am Auftrag) und Geldereignis in einem Zug. */
  issueInvoice(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/invoice'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/invoice', { path: { object_id: objectId }, body });
  }

  // ─── Offerte, Zusage, Anzahlung (Neubau E4) ─────────────────────────────────
  /** Die Eigentumswahl am Beleg (R15) – Pflicht bei Ware, bis zur Zusage änderbar. */
  setOwnership(objectId: number, ownership: 'party' | 'us') {
    return this.call('put', '/api/v1/erp/orders/{object_id}/money/ownership',
      { path: { object_id: objectId }, body: { ownership } });
  }

  /** Lieferbedingung und Montage im Ausland (E5 Runde 2, G) – daraus folgt der Steuercode von Ware und Arbeit. */
  /** **Die Währung des Belegs** (E5b-1) – CHF oder EUR, bis zum ersten Papier; die Preise bleiben Zahlen. */
  setOrderCurrency(objectId: number, currency: 'CHF' | 'EUR') {
    return this.call('put', '/api/v1/erp/orders/{object_id}/money/currency', { path: { object_id: objectId }, body: { currency } });
  }

  /** **Die Sprache der Papiere** eines Auftrags – immer änderbar; ausgestellte bleiben. */
  setOrderLanguage(objectId: number, language: 'de' | 'fr' | 'en' | 'it') {
    return this.call('put', '/api/v1/erp/orders/{object_id}/money/language', { path: { object_id: objectId }, body: { language } });
  }

  /** **Die Kurse** (E5b-1): je Währung im Gebrauch die letzten zwölf Monate und der nächste – nur der Admin. */
  rates(req?: Req) {
    return this.call('get', '/api/v1/erp/rates', {}, req);
  }

  /** **Einen Kurs eintragen** (ESTV-Monatsmittel) – eine Berichtigung ist ein neuer Eintrag, der jüngste gilt. */
  enterRate(body: In<'post', '/api/v1/erp/rates'>) {
    return this.call('post', '/api/v1/erp/rates', { body });
  }

  setAbroad(objectId: number, body: In<'put', '/api/v1/erp/orders/{object_id}/money/abroad'>) {
    return this.call('put', '/api/v1/erp/orders/{object_id}/money/abroad', { path: { object_id: objectId }, body });
  }

  /** Das Papier der Offerte ohne Nummer – nichts gespeichert. */
  offerPreview(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/money/offer/preview'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/money/offer/preview', { path: { object_id: objectId }, body });
  }

  /** Offerte stellen ohne Mail: Nummer und Papier (Dokument am Auftrag); eine frühere wird abgelöst. */
  issueOffer(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/money/offer'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/money/offer', { path: { object_id: objectId }, body });
  }

  /** Die Zusage von Hand erfassen – wer, wie, optional ein Dokument; genau einmal. */
  acceptOffer(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/money/accept'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/money/accept', { path: { object_id: objectId }, body });
  }

  /** **Ablehnung erfassen** (D5) – die aktuelle Offerte von Hand, der Grund freiwillig; die Antwort ist der Abschnitt «Geld». */
  rejectOffer(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/money/reject'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/money/reject', { path: { object_id: objectId }, body });
  }

  /** Das Papier einer Anzahlungs- bzw. Teilrechnung ohne Nummer – nichts gespeichert. */
  partPreview(objectId: number, kind: 'deposit' | 'partial',
    body: In<'post', '/api/v1/erp/orders/{object_id}/money/{kind}/preview'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/money/{kind}/preview',
      { path: { object_id: objectId, kind }, body });
  }

  /** Anzahlungs- bzw. Teilrechnung stellen ohne Mail: Nummer, Papier und Geldereignis in einem Zug. */
  issuePart(objectId: number, kind: 'deposit' | 'partial', body: In<'post', '/api/v1/erp/orders/{object_id}/money/{kind}'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/money/{kind}', { path: { object_id: objectId, kind }, body });
  }

  // ─── Geld kommt herein (Neubau E3) ──────────────────────────────────────────
  /** Eine Zahlung zum Auftrag erfassen – vor der Rechnung eine Vorauszahlung mit Quittung. */
  recordPayment(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/money/payments'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/money/payments', { path: { object_id: objectId }, body });
  }

  /** Den offenen Rest ausbuchen – je Steuersatz, mit Grund. */
  writeOff(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/money/writeoff'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/money/writeoff', { path: { object_id: objectId }, body });
  }

  /** Eine Überzahlung behalten – das Zuviel wird Entgelt. */
  keepOverpayment(objectId: number) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/money/keep', { path: { object_id: objectId }, body: {} });
  }

  // ─── Korrigieren und mahnen (Neubau E5a) ────────────────────────────────────
  /** Das Papier einer Gutschrift ohne Nummer – nichts gespeichert. */
  creditPreview(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/money/credit/preview'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/money/credit/preview', { path: { object_id: objectId }, body });
  }

  /** Eine Gutschrift freigeben ohne Mail – Nummer, Papier und Geldereignis zu genau einer Rechnung. */
  issueCredit(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/money/credit'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/money/credit', { path: { object_id: objectId }, body });
  }

  /** Die Papiere einer ersetzten Rechnung ohne Nummer, mit der alten und der neuen Anschrift; nichts gespeichert. */
  replacePreview(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/money/replace/preview'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/money/replace/preview', { path: { object_id: objectId }, body });
  }

  /** Eine Rechnung ersetzen ohne Mail – Gutschrift und neue Rechnung in einem Zug. */
  replaceInvoice(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/money/replace'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/money/replace', { path: { object_id: objectId }, body });
  }

  /** Die Papiere eines Storno ohne Nummer – Gutschriften, dann die Stornogebühr; nichts gespeichert. */
  cancelPreview(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/money/cancel/preview'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/money/cancel/preview', { path: { object_id: objectId }, body });
  }

  /** Den Auftrag stornieren ohne Mail – nicht zurückzunehmen. */
  cancelOrder(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/money/cancel'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/money/cancel', { path: { object_id: objectId }, body });
  }

  /** Eine Rückzahlung erfassen – nur bei «überzahlt», nie online. */
  recordRefund(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/money/refunds'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/money/refunds', { path: { object_id: objectId }, body });
  }

  /** «Mit Karte erstatten» (E2) – ausgelöst beim Zahlungsdienst, gebucht erst über seine Meldung. */
  cardRefund(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/money/card-refunds'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/money/card-refunds', { path: { object_id: objectId }, body });
  }

  /** Das Papier der nächsten Mahnung ohne Nummer – nichts gespeichert. */
  reminderPreview(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/money/reminder/preview'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/money/reminder/preview', { path: { object_id: objectId }, body });
  }

  /** Die nächste Mahnung stellen ohne Mail – die Stufe ergibt sich. */
  issueReminder(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/money/reminder'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/money/reminder', { path: { object_id: objectId }, body });
  }

  /** «Nicht mahnen bis» an einer Rechnung – ohne Tag wird wieder gemahnt. */
  pauseReminders(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/money/reminder/pause'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/money/reminder/pause', { path: { object_id: objectId }, body });
  }

  /** Ein Geldereignis gegenbuchen – genau einmal, mit Grund. */
  /** «Bestätigung senden» an einer Zahlung oder Rückzahlung – eine Mail ohne Papier; `again` = «Neu senden». */
  confirmMoney(eventId: number, again: boolean) {
    return this.call('post', '/api/v1/erp/money/events/{event_id}/confirm', { path: { event_id: eventId }, body: { again } });
  }

  reverseMoney(eventId: number, reason: string) {
    return this.call('post', '/api/v1/erp/money/events/{event_id}/reverse', { path: { event_id: eventId }, body: { reason } });
  }

  // ─── Geld geht hinaus (Neubau E6-1) ─────────────────────────────────────────
  /** Eine Lieferantenrechnung am Auftrag prüfen – nichts gebucht. */
  orderBillPreview(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/money/bills/preview'>, req?: Req) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/money/bills/preview', { path: { object_id: objectId }, body }, req);
  }

  /** Eine Lieferantenrechnung am Auftrag buchen – die Antwort ist der ganze Abschnitt «Geld». */
  orderBillBook(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/money/bills'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/money/bills', { path: { object_id: objectId }, body });
  }

  /** Eine Lieferantenrechnung an einer eigenen Gesellschaft (mit Kostenart) prüfen – nichts gebucht. */
  companyBillPreview(objectId: number, body: In<'post', '/api/v1/erp/companies/{object_id}/money/bills/preview'>, req?: Req) {
    return this.call('post', '/api/v1/erp/companies/{object_id}/money/bills/preview', { path: { object_id: objectId }, body }, req);
  }

  /** Eine Lieferantenrechnung an einer eigenen Gesellschaft buchen – die Antwort sind ihre Ausgaben. */
  companyBillBook(objectId: number, body: In<'post', '/api/v1/erp/companies/{object_id}/money/bills'>) {
    return this.call('post', '/api/v1/erp/companies/{object_id}/money/bills', { path: { object_id: objectId }, body });
  }

  /** Eine Einfuhr am Auftrag buchen (E6-2) – aus der Veranlagungsverfügung; die Antwort ist der Abschnitt «Geld». */
  orderImportBook(objectId: number, body: In<'post', '/api/v1/erp/orders/{object_id}/money/imports'>) {
    return this.call('post', '/api/v1/erp/orders/{object_id}/money/imports', { path: { object_id: objectId }, body });
  }

  /** Eine Einfuhr an einer eigenen Gesellschaft (mit Kostenart) buchen – die Antwort sind ihre Ausgaben. */
  companyImportBook(objectId: number, body: In<'post', '/api/v1/erp/companies/{object_id}/money/imports'>) {
    return this.call('post', '/api/v1/erp/companies/{object_id}/money/imports', { path: { object_id: objectId }, body });
  }

  /** Die Ausgaben einer eigenen Gesellschaft je Kostenart. */
  companyExpenses(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/companies/{object_id}/money/expenses', { path: { object_id: objectId } }, req);
  }

  /** Offene Lieferantenrechnungen einer eigenen Gesellschaft – die fälligen zuerst, 30 je Seite. */
  payables(objectId: number, after?: string, req?: Req) {
    return this.call('get', '/api/v1/erp/companies/{object_id}/payables',
      { path: { object_id: objectId }, query: { after: after || undefined } }, req);
  }

  /** Eine Zahlung an einen Lieferanten erfassen. */
  payOut(voucher: number, body: In<'post', '/api/v1/erp/money/vouchers/{voucher_id}/payments'>) {
    return this.call('post', '/api/v1/erp/money/vouchers/{voucher_id}/payments', { path: { voucher_id: voucher }, body });
  }

  /** Den offenen Rest an einen Lieferanten ausbuchen (Skonto) – je Satz, mit Grund. */
  writeOffOut(voucher: number, body: In<'post', '/api/v1/erp/money/vouchers/{voucher_id}/writeoff'>) {
    return this.call('post', '/api/v1/erp/money/vouchers/{voucher_id}/writeoff', { path: { voucher_id: voucher }, body });
  }

  /** Eine gebuchte Position gehört zu einem anderen Auftrag (leer: zu dem ihrer Rechnung) – nur die Kosten wandern. */
  moveBillLine(voucher: number, line: number, order: number | null) {
    return this.call('post', '/api/v1/erp/money/vouchers/{voucher_id}/lines/{line_id}/order',
      { path: { voucher_id: voucher, line_id: line }, body: { order } });
  }

  /** Zu viel an einen Lieferanten Bezahltes behalten. */
  keepOut(voucher: number) {
    return this.call('post', '/api/v1/erp/money/vouchers/{voucher_id}/keep', { path: { voucher_id: voucher }, body: {} });
  }

  /** Eine Zahlung oder Ausbuchung an einem Lieferanten gegenbuchen – genau einmal, mit Grund. */
  reverseOut(voucher: number, event: number, reason: string) {
    return this.call('post', '/api/v1/erp/money/vouchers/{voucher_id}/reverse', { path: { voucher_id: voucher }, body: { event, reason } });
  }

  /** Offene Posten einer eigenen Gesellschaft – 30 je Seite, `after` = `next` der vorigen. */
  openItems(objectId: number, after?: string, req?: Req) {
    return this.call('get', '/api/v1/erp/companies/{object_id}/open-items',
      { path: { object_id: objectId }, query: { after: after || undefined } }, req);
  }

  /** Alle Konten bei Anbietern (U117) – nur der Admin. */
  logins(req?: Req) {
    return this.call('get', '/api/v1/erp/logins', {}, req);
  }

  addLogin(company: number, body: In<'post', '/api/v1/erp/companies/{object_id}/logins'>) {
    return this.call('post', '/api/v1/erp/companies/{object_id}/logins', { path: { object_id: company }, body });
  }

  changeLogin(company: number, login: number, body: In<'put', '/api/v1/erp/companies/{object_id}/logins/{login_id}'>) {
    return this.call('put', '/api/v1/erp/companies/{object_id}/logins/{login_id}',
      { path: { object_id: company, login_id: login }, body });
  }

  removeLogin(company: number, login: number) {
    return this.call('delete', '/api/v1/erp/companies/{object_id}/logins/{login_id}',
      { path: { object_id: company, login_id: login } });
  }

  /** Die Bankkonten einer eigenen Gesellschaft mit Stand – nur der Admin. */
  companyBank(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/companies/{object_id}/bank', { path: { object_id: objectId } }, req);
  }

  bankLines(objectId: number, account: number, month: string, req?: Req) {
    return this.call('get', '/api/v1/erp/companies/{object_id}/bank/accounts/{account_id}/lines',
      { path: { object_id: objectId, account_id: account }, query: { month } }, req);
  }

  addBankAccount(objectId: number, body: In<'post', '/api/v1/erp/companies/{object_id}/bank/accounts'>) {
    return this.call('post', '/api/v1/erp/companies/{object_id}/bank/accounts', { path: { object_id: objectId }, body });
  }

  removeBankAccount(objectId: number, account: number) {
    return this.call('delete', '/api/v1/erp/companies/{object_id}/bank/accounts/{account_id}',
      { path: { object_id: objectId, account_id: account } });
  }

  /** Was zu einer Bankzeile zur Wahl steht (Buchhaltung 2b). */
  bankChoices(objectId: number, line: number, req?: Req) {
    return this.call('get', '/api/v1/erp/companies/{object_id}/bank/lines/{line_id}',
      { path: { object_id: objectId, line_id: line } }, req);
  }

  /** **Sagen, was eine Bankzeile ist** – genau einmal. */
  explainBankLine(objectId: number, line: number, body: In<'post', '/api/v1/erp/companies/{object_id}/bank/lines/{line_id}'>) {
    return this.call('post', '/api/v1/erp/companies/{object_id}/bank/lines/{line_id}',
      { path: { object_id: objectId, line_id: line }, body });
  }

  undoBankExplanation(objectId: number, explanation: number, reason: string) {
    return this.call('post', '/api/v1/erp/companies/{object_id}/bank/explanations/{explanation_id}/undo',
      { path: { object_id: objectId, explanation_id: explanation }, body: { reason } });
  }

  /** **Den Kauf des Betriebs erfassen** – Preis, Aufteilung, Vertrag. */
  enterTakeover(objectId: number, body: In<'post', '/api/v1/erp/companies/{object_id}/bank/takeover'>) {
    return this.call('post', '/api/v1/erp/companies/{object_id}/bank/takeover', { path: { object_id: objectId }, body });
  }

  undoTakeover(objectId: number, reason: string) {
    return this.call('post', '/api/v1/erp/companies/{object_id}/bank/takeover/undo',
      { path: { object_id: objectId }, body: { reason } });
  }

  /** **Eine Bankdatei prüfen** (camt.054/053) – schreibt nichts. */
  bankFilePreview(objectId: number, file: File) {
    const form = new FormData();
    form.append('file', file);
    return this.upload('/api/v1/erp/companies/{object_id}/bank-file/preview', form, { object_id: objectId });
  }

  /** **Die zugeordneten Zahlungen einer Bankdatei buchen** – dieselbe Datei; doppelt bucht nichts.
   *  `also` = die Zeilen «vielleicht schon erfasst», die trotzdem gebucht werden. */
  bankFileBook(objectId: number, file: File, also: string[] = []) {
    const form = new FormData();
    form.append('file', file);
    also.forEach((key) => form.append('also', key));
    return this.upload('/api/v1/erp/companies/{object_id}/bank-file', form, { object_id: objectId });
  }

  /** **Mit Karte bezahlen** (öffentlich, `/dokument`) – das Zahlfeld auf der Seite: Geheimnis der Bezahlung
   *  und öffentlicher Schlüssel; `lang` = die Sprache der Seite (so spricht das Zahlfeld). */
  payDocument(token: string, nr: number, lang: Lang) {
    return this.call('post', '/api/v1/public/document/{token}/{nr}/pay', { path: { token, nr }, body: { lang } });
  }

  /** **Wie steht die Bezahlung?** (öffentlich, `/dokument`) – nach der Rückkehr; ist sie beim Dienst bezahlt, bucht der Server sie gleich. */
  payState(token: string, nr: number, session: string) {
    return this.call('post', '/api/v1/public/document/{token}/{nr}/pay/{session}', { path: { token, nr, session } });
  }

  /** **«Zahlungspflichtig annehmen»** (öffentlich, `/dokument`) – mit dem eigenen Namen; die Antwort ist die Seite. */
  acceptDocument(token: string, nr: number, name: string) {
    return this.call('post', '/api/v1/public/document/{token}/{nr}/accept', { path: { token, nr }, body: { name } });
  }

  /** **Offerte ablehnen** (öffentlich, `/dokument`, D5) – Name, Grund freiwillig; die Antwort ist die Seite. */
  rejectDocument(token: string, nr: number, body: In<'post', '/api/v1/public/document/{token}/{nr}/refuse'>) {
    return this.call('post', '/api/v1/public/document/{token}/{nr}/refuse', { path: { token, nr }, body });
  }

  /** **Vertrag widerrufen** (öffentlich, `/dokument`) – «Widerruf bestätigen»; die Antwort ist die Seite. */
  withdrawDocument(token: string, nr: number, body: In<'post', '/api/v1/public/document/{token}/{nr}/withdraw'>) {
    return this.call('post', '/api/v1/public/document/{token}/{nr}/withdraw', { path: { token, nr }, body });
  }

  /** Bis wann die Bücher einer eigenen Gesellschaft abgeschlossen sind. */
  companyPeriod(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/companies/{object_id}/periods', { path: { object_id: objectId } }, req);
  }

  /** Die Bücher bis zum Ende eines Monats abschliessen – nur vorwärts, nur der Admin. */
  closePeriod(objectId: number, body: In<'post', '/api/v1/erp/companies/{object_id}/periods'>) {
    return this.call('post', '/api/v1/erp/companies/{object_id}/periods', { path: { object_id: objectId }, body });
  }

  // ─── Dokumente (`services/documents`) ───────────────────────────────────────
  /** Der Feed «Dokument» – seitenweise, durchsucht auf dem Server (wie jede Liste des Feeds). */
  getDocuments(search = '', limit = 100, offset = 0, req?: Req) {
    return this.call('get', '/api/v1/erp/documents', { query: { search, limit, offset } }, req);
  }

  getDocument(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/documents/{object_id}', { path: { object_id: objectId } }, req);
  }

  /** Die Kacheln unten an einem Datensatz. */
  documentsOf(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/documents/of/{object_id}', { path: { object_id: objectId } }, req);
  }

  /** Ein Datensatz für eine Referenz – Nummer ODER Name. */
  documentTargets(q: string) {
    return this.call('get', '/api/v1/erp/documents/targets', { query: { q } });
  }

  /** **Einen Entwurf lesen** – nichts wird gespeichert. */
  readDraft(files: Blob[], opts: { sender?: number | null; hint?: string } = {}) {
    const form = new FormData();
    files.forEach((f, i) => form.append('files', f, f instanceof File ? f.name : `seite-${i + 1}`));
    if (opts.sender) form.append('sender', String(opts.sender));
    if (opts.hint) form.append('hint', opts.hint);
    return this.upload('/api/v1/erp/documents/read', form);
  }

  /** **Onshape** – was im Part Studio steht (Versionen, Teile, Hüllmass, Gewicht mit Material). */
  onshapeLook(url: string, version?: string | null, req?: Req) {
    return this.call('get', '/api/v1/erp/onshape', { query: { url, version: version || undefined } }, req);
  }

  /** **Ein 3D-Modell im Entwurf lesen** – Masse und ihre Grafik (`domain/step`), nichts gespeichert. */
  modelOfDraft(file: Blob) {
    const form = new FormData();
    form.append('files', file, file instanceof File ? file.name : 'modell.step');
    return this.upload('/api/v1/erp/documents/model', form);
  }

  /** **Was das ERP aus einem 3D-Modell liest** – Masse mit fester Kennung, Toleranz, Grafik. */
  documentModel(objectId: number, req?: Req) {
    return this.call('get', '/api/v1/erp/documents/{object_id}/model', { path: { object_id: objectId } }, req);
  }

  /** **Freigeben** – das Dokument entsteht erst hier (eine Datei oder mehrere Seiten). */
  fileDocument(files: Blob[], data: {
    art: string; name: string; source: string; refs: number[];
    target?: In<'post', '/api/v1/erp/documents/{object_id}/field'> | null;
    text?: string; keywords?: string; facts?: Record<string, unknown>;
    /** Der Anhang einer Mail, aus dem die Datei kam – die Mail zeigt danach das Dokument. */
    origin?: { message: number; index: number } | null;
    /** Das Schloss: wer es sehen darf. `null` heisst ausdrücklich offen; nichts gesagt = offen, ausser die Datei kommt aus
     *  einer persönlichen oder vertraulichen Mail (`origin`) – dann erbt das Dokument deren Schloss. */
    viewers?: number[] | null;
    /** Löst dieses Dokument ab (der Scan, auf dem alle von Hand unterschrieben haben). */
    replaces?: number | null;
    /** Übersetzt dieses Dokument: es hängt danach an ihm und erbt dessen Schloss, wenn keines gesagt ist. */
    translates?: number | null;
    /** Der letzte Tag, an dem es gilt – leer: ohne Ende. */
    valid_until?: string;
  }) {
    const form = new FormData();
    files.forEach((f, i) => form.append('files', f, f instanceof File ? f.name : `seite-${i + 1}`));
    form.append('art', data.art);
    form.append('name', data.name);
    form.append('source', data.source);
    form.append('refs', JSON.stringify(data.refs.map((object_id) => ({ object_id }))));
    if (data.target) form.append('target', JSON.stringify(data.target));
    if (data.text) form.append('text', data.text);
    if (data.keywords) form.append('keywords', data.keywords);
    if (data.facts && Object.keys(data.facts).length) form.append('facts', JSON.stringify(data.facts));
    if (data.origin) form.append('origin', JSON.stringify(data.origin));
    if (data.viewers !== undefined) form.append('viewers', JSON.stringify(data.viewers));
    if (data.replaces) form.append('replaces', String(data.replaces));
    if (data.translates) form.append('translates', String(data.translates));
    if (data.valid_until) form.append('valid_until', data.valid_until);
    return this.upload('/api/v1/erp/documents', form);
  }

  addDocumentRef(objectId: number, target: number) {
    return this.call('post', '/api/v1/erp/documents/{object_id}/refs',
      { path: { object_id: objectId }, body: { object_id: target } });
  }

  removeDocumentRef(objectId: number, refId: number) {
    return this.call('delete', '/api/v1/erp/documents/{object_id}/refs/{ref_id}',
      { path: { object_id: objectId, ref_id: refId } });
  }

  /** Ein schon freigegebenes Dokument in ein Pflichtfeld – ändern, nie leeren. */
  setDocumentField(objectId: number, body: In<'post', '/api/v1/erp/documents/{object_id}/field'>) {
    return this.call('post', '/api/v1/erp/documents/{object_id}/field', { path: { object_id: objectId }, body });
  }

  deleteDocument(objectId: number, reason: string) {
    return this.call('post', '/api/v1/erp/documents/{object_id}/delete',
      { path: { object_id: objectId }, body: { reason } });
  }

  /** Das Lesen nachholen (ohne KI freigegeben). */
  readDocumentLater(objectId: number) {
    return this.call('post', '/api/v1/erp/documents/{object_id}/read', { path: { object_id: objectId } });
  }

  // ─── Foto-/Bild-Upload (multipart) ──────────────────────────────────────────
  // Gibt eine relative URL (Token) zurück; die speichern die Verbraucher als String.
  // Von Hand: einmal versucht, ohne Wiederholung und ohne «Daten geändert».
  async uploadAttachment(file: File): Promise<Res<'post', '/api/v1/erp/attachments'>> {
    const token = this.tokenProvider ? await this.tokenProvider(false).catch(() => null) : null;
    const headers: Record<string, string> = token ? { Authorization: `Bearer ${token}` } : {};
    const form = new FormData();
    form.append('file', file);
    const route: Route<'post'> = '/api/v1/erp/attachments';
    const res = await reach(`${API_BASE}${route}`, { method: 'POST', headers, body: form });
    if (!res.ok) throw await this.apiError(res);
    return res.json();
  }

  // Universelle Objektnummer serverseitig auf ihren Typ auflösen (Scan/Navigation)
  resolveObject(objectId: number) {
    return this.call('get', '/api/v1/erp/objects/{object_id}', { path: { object_id: objectId } });
  }

}

/** Ein Gespräch des Assistenten, wie das Backend es zurückgibt (auch im Stream von `say`). */
type Talk = Res<'get', '/api/v1/erp/assistant/talks/{talk_id}'>;

export const api = new ApiClient();

// Absolute Anzeige-URL für ein Attachment (die DB speichert nur den relativen Token-Pfad).
export function attachmentUrl(path: string): string {
  if (!path) return path;
  if (/^https?:\/\//.test(path) || path.startsWith('data:')) return path;
  return `${API_BASE}${path}`;
}

/** Die Zeilen eines NDJSON-Streams, je eine als JSON (Leerzeilen = Lebenszeichen). */
async function* ndjson(body: ReadableStream<Uint8Array>): AsyncGenerator<unknown> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let rest = '';
  for (;;) {
    const { value, done } = await reader.read();
    rest += decoder.decode(value ?? new Uint8Array(), { stream: !done });
    const lines = rest.split('\n');
    rest = lines.pop() ?? '';
    for (const l of lines) if (l.trim()) yield JSON.parse(l);
    if (done) break;
  }
  if (rest.trim()) yield JSON.parse(rest);
}

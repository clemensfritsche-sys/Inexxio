// ─── API-abgeleitete Typen (Single Source of Truth) ──────────────────────────
//
// `api.ts` wird aus dem FastAPI-OpenAPI-Schema generiert:
//   cd backend && python -m scripts.dump_openapi   # → backend/openapi.json
//   cd frontend && npm run generate:types          # → src/types/api.ts
// NICHT von Hand editieren — stattdessen Backend-Schema ändern und neu generieren.

import type { components } from './api';
import type { Role } from '@/lib/vocab';

// ─── User ─────────────────────────────────────────────────────────────────────

// **Die Rolle beantwortet genau eine Frage: darf diese Person ins ERP?** Lieferant ↔ Kunde
// ist eine Eigenschaft des Vorgangs. Generiert aus `domain/policy.ROLES` (`lib/vocab`).
export type UserRole = Role;

type UserProfileApi = components['schemas']['UserProfileResponse'];

// Aus dem Backend-Schema abgeleitet; nur `role` wird auf die bekannte Union verengt.
export type UserProfile = Omit<UserProfileApi, 'role'> & {
  role: UserRole;
};

/** Was eine Person an sich selbst ändert (`PATCH /auth/me`, `people.apply_profile_update`). */
export type UserProfileUpdate = components['schemas']['UserProfileUpdate'];
/** Was das ERP an einer Person ändert – dasselbe plus Rolle und Anstellung. */
export type ErpAdminUpdate = components['schemas']['ErpAdminUpdate'];

export type TerritoryMap = components['schemas']['TerritoryMapResponse'];
export type Passkey = components['schemas']['PasskeyResponse'];
/** Eine wählbare Person – dieselbe Form wie jede Referenz (`ObjectSelect`). */
export type PersonRef = components['schemas']['NamedRef'];
export type CompanyRef = components['schemas']['CompanyRef'];
/** **Eine Anschrift im Adressbuch einer Person** (`services/address_book`). */
export type AddressEntry = components['schemas']['AddressOut'];
export type AddressInput = components['schemas']['AddressIn'];
export type NewCompany = components['schemas']['NewCompany'];
export type ErpRecordType = 'user' | 'organization' | 'document' | 'template' | 'order' | 'article' | 'piece';

/** **Eine Vorlage** mit ihren Fassungen und dem Schloss «Fassung freigeben» (Neubau E2). */
export type Template = components['schemas']['TemplateOut'];
/** Eine freigegebene Fassung einer Vorlage – eingefroren. */
export type TemplateVersion = components['schemas']['VersionOut'];
/** **Ein Artikel** mit seinen Fassungen (Zustand je Fassung), dem Entwurf und dem Schloss «Freigeben» (Neubau E8). */
export type Article = components['schemas']['ArticleOut'];
/** Eine Fassung eines Artikels – eingefroren, mit Zustand (gültig · wartet · aufbrauchen · gesperrt). */
export type OrderShipping = components['schemas']['ShipOut'];
export type Shop = components['schemas']['ShopOut'];
export type ArticleSale = components['schemas']['ArticleSaleOut'];
export type Wordings = components['schemas']['Wordings'];
export type ArticleVersion = components['schemas']['ArticleVersionOut'];
/** Neubau E9: ein Stück, eine Zeile davon, der Bestand am Artikel. */
export type Piece = components['schemas']['PieceOut'];
/** Der Rückruf (U137): eine Sperre, von der jemand ausserhalb etwas hat. */
export type Recall = components['schemas']['RecallOut'];
export type RecallCustomer = components['schemas']['RecallCustomer'];
export type PieceListed = components['schemas']['PieceListed'];
export type PieceRow = components['schemas']['PieceRow'];
export type PieceHit = components['schemas']['PieceHit'];
export type Stock = components['schemas']['StockOut'];
export type OpenLine = components['schemas']['OpenLineOut'];
export type Supply = components['schemas']['SupplyOut'];
/** Was «Fassung freigeben» täte – Lücken, Vergleich, neue Nummer, zweite Person (nichts gespeichert). */
export type ArticleCheck = components['schemas']['ArticleCheckOut'];
/** Neubau E10a: der Ablauf eines Auftrags, ein Schritt, eine Zeile im Protokoll, «Jetzt». */
export type OrderSteps = components['schemas']['StepsOut'];
export type OrderStep = components['schemas']['OrderStepOut'];
export type StepDocument = components['schemas']['StepDocumentOut'];
export type StepFact = components['schemas']['FactOut'];
export type NowView = components['schemas']['NowOut'];
export type NowTask = components['schemas']['NowTaskOut'];
/** **Ein Auftrag** – nach welcher Fassung, für wen, bis wann (Neubau E2). */
export type Order = components['schemas']['OrderOut'];
/** **Der Abschnitt «Geld» am Auftrag** – Positionen, Summen, Rechnungen (Neubau E2). */
export type OrderMoney = components['schemas']['MoneyOut'];
export type MoneyLine = components['schemas']['LineOut'];
/** Ein Geldereignis am Beleg (E3) – Rechnung, Zahlung, Ausbuchung, Überzahlung, Gegenbuchung. */
export type MoneyEvent = components['schemas']['EventOut'];
/** Eine gestellte Rechnung mit Stand, Gutschrift und Mahnung (E2–E5a). */
export type IssuedInvoice = components['schemas']['IssuedOut'];
/** Eine Gutschrift bzw. ein Storno, wie der Dienst sie nimmt (E5a) – auch in der Mail. */
export type CreditIn = components['schemas']['CreditIn'];
export type CancelIn = components['schemas']['CancelIn'];
export type ReplaceIn = components['schemas']['ReplaceIn'];
export type ReplacePreview = components['schemas']['ReplacePreviewOut'];
/** Ein offener Posten einer eigenen Gesellschaft (E3). */
export type OpenItem = components['schemas']['OpenItemOut'];
export type BankFileOut = components['schemas']['BankFileOut'];
/** Ein Bankkonto mit Stand und eine Zeile seines Auszugs (Buchhaltung 2a, nur Admin). */
export type BankAccount = components['schemas']['BankAccountOut'];
/** Ein Konto bei einem Anbieter (U117) – womit wir angemeldet sind, nie ein Passwort. */
export type Login = components['schemas']['LoginOut'];
export type BankLine = components['schemas']['BankLineOut'];
export type BankView = components['schemas']['BankOut'];
export type BankChoices = components['schemas']['BankChoicesOut'];
export type Takeover = components['schemas']['TakeoverOut'];
export type BankRow = components['schemas']['BankRow'];
/** Eine Belastung der Bankdatei (E6-3) – zugeordnet nur über die Zahlungsreferenz der Lieferantenrechnung. */
export type BankDebitRow = components['schemas']['BankDebitRow'];
/** **Geld geht hinaus** (E6-1): der Teil «Ausgaben» am Auftrag, ein Lieferant an einem Ort, die Vorschau einer
 *  Lieferantenrechnung, die Ausgaben einer Gesellschaft je Kostenart, offene Lieferantenrechnungen. */
export type ExpenseVoucher = components['schemas']['ExpenseVoucherOut'];
export type OpenBillDoc = components['schemas']['OpenBillDocOut'];
export type OpenImportDoc = components['schemas']['OpenImportDocOut'];
export type ImportIn = components['schemas']['CompanyImportIn'];
export type Landed = components['schemas']['LandedOut'];
export type BillIn = components['schemas']['CompanyBillIn'];
export type BillPreview = components['schemas']['BillPreviewOut'];
export type AccountNote = components['schemas']['AccountNoteOut'];
export type Payable = components['schemas']['PayableOut'];
/** Ein Monat der Kurse (E5b-1, «Kurse» am Betreiber). */
export type RateMonth = components['schemas']['RateMonthOut'];

/** **Ein Dokument** – jede freigegebene Datei (`services/documents`). */
export type DocumentSummary = components['schemas']['DocumentSummary'];
export type DocumentDetail = components['schemas']['DocumentDetail'];
export type ModelOut = components['schemas']['ModelOut'];
export type ModelDim = components['schemas']['ModelDim'];
export type DocumentRefOut = components['schemas']['DocumentRefOut'];
export type DocumentProposal = components['schemas']['ProposalOut'];
export type DocumentTarget = components['schemas']['TargetIn'];

/**
 * **Ein Unternehmen** (`company_settings`), wie der Server es liefert – mit den Feldnamen
 * des Backends (`street_nr`, `zip_code`, `uid_number`). Abgeleitet und nur lesbar:
 * `is_operator`, `has_address`, `legal_name` (Name + Rechtsform), `website`, `people`.
 */
export type CompanySettings = components['schemas']['CompanySettingsResponse'];
/** Was sich an einem Unternehmen ändern lässt – die Abgeleiteten fehlen hier von selbst. */
export type CompanySettingsUpdate = components['schemas']['CompanySettingsUpdate'];

/** **Eine Nachricht** – das einzige Objekt der Kommunikation. */
export type Message = components['schemas']['MessageOut'];
export type MessageIn = components['schemas']['MessageIn'];
export type MessageChannel = components['schemas']['ChannelOut'];
export type HistoryEntry = components['schemas']['HistoryEntry'];
export type ChangeBlock = components['schemas']['ChangeBlock'];
/** **Was an einem Datensatz zu tun ist** – die Zahl am Symbol in Feed und Kopf (Nachrichten,
 *  Zeiterfassung, Pflichtangaben, Feiertage). */
/** Eine Aufgabe, wie man sie sieht (`services/tasks.view`) – kein Satz, nur die Stelle. */
export type TodoItem = components['schemas']['TaskMark'];
export type Tasks = components['schemas']['TasksOut'];
export type HeldInquiry = components['schemas']['HeldOut'];
export type HeldGroup = components['schemas']['HeldGroupOut'];
/** **Was an einem Datensatz zu tun ist** – die Aufgaben, die ich dort sehe (die eigene, beim
 *  Admin alle, die verwaisten), zusammengefasst je Datensatz (`lib/use-feed-lists`). */
export interface Todo { object_id: number; count: number; orphan: boolean; items: TodoItem[] }

/** Zeiterfassung (docs/zeiterfassung-spezifikation.md) – jede Zahl in Minuten. */
export type TimeView = components['schemas']['TimeView'];
export type TimeDay = components['schemas']['DayOut'];
export type TimeWork = components['schemas']['WorkOut'];
export type TimeStamp = components['schemas']['StampOut'];
export type TimeAbsence = components['schemas']['AbsenceOut'];
export type TimeContract = components['schemas']['ContractOut'];
export type TimeVocab = components['schemas']['TimeVocab'];
export type TimeEntryIn = components['schemas']['EntryIn'];
export type EntryPreview = components['schemas']['EntryPreview'];
export type TimeContractIn = components['schemas']['ContractIn'];
export type CompanyTimeView = components['schemas']['CompanyTimeView'];
// Lohn (Durchlauf 1): Personalangaben und Sätze der Gesellschaft.
export type StaffFactsView = components['schemas']['StaffFactsView'];
export type StaffFact = components['schemas']['StaffFactOut'];
export type StaffFactIn = components['schemas']['StaffFactIn'];
export type RatesView = components['schemas']['RatesView'];
export type Rates = components['schemas']['Rates'];
// Lohn (Durchlauf 2a): der Lohnlauf, die Abrechnungen einer Person, die Lohnzahlungen.
export type PayRunView = components['schemas']['RunView'];
export type PayRunQst = components['schemas']['RunQstOut'];
export type PayRunAkonto = components['schemas']['RunAkontoOut'];
export type PayRunFile = components['schemas']['RunFileOut'];
export type PayRunPerson = components['schemas']['RunPersonOut'];
export type PaySlip = components['schemas']['SlipOut'];
export type PayLine = components['schemas']['PayLineOut'];
export type PayLineIn = components['schemas']['PayLineIn'];
export type PersonPayView = components['schemas']['PersonPayView'];
// Lohn (Durchlauf 2b): eine Spesenquittung und ihre Bestätigung.
export type PayExpense = components['schemas']['ExpenseOut'];
export type PayExpenseIn = components['schemas']['ExpenseConfirmIn'];
// Die MWST-Abrechnung (Buchhaltung 1a).
export type Ledger = components['schemas']['LedgerOut'];
export type LedgerPart = components['schemas']['LedgerPartOut'];
export type LedgerGroup = components['schemas']['LedgerGroupOut'];
export type LedgerMove = components['schemas']['LedgerMoveOut'];
export type YearEnd = components['schemas']['YearOut'];
export type YearCard = components['schemas']['YearCardOut'];
export type YearSource = components['schemas']['YearSourceOut'];
export type YearNotes = components['schemas']['YearNotes'];
export type VatReturn = components['schemas']['VatReturnOut'];
export type VatLine = components['schemas']['VatLineOut'];
export type PayRegistration = components['schemas']['RegistrationOut'];
export type HolidayOut = components['schemas']['HolidayOut'];
export type NewsletterState = components['schemas']['NewsletterState'];
export type Mailbox = components['schemas']['MailboxOut'];
export type RestMail = components['schemas']['RestMail'];
export type RestDetail = components['schemas']['RestDetail'];

// ─── Website-Statistik (Reiter «Website» am Betreiber) ───────────────────────
export type SiteStats = components['schemas']['SiteStatsOut'];

// ─── Öffentliche Seiten: Dokument, Rechtstexte ──────────────────────────────
/** Die Seite eines Dokuments (`/dokument?t=…`) – Papier, Unterschriften, Handlungen. */
export type PublicDocument = components['schemas']['PublicDocument'];
export type PublicMail = components['schemas']['PublicMail'];
/** Claude verbinden (MCP): wer will, die Adresse zurück, meine Verbindungen. */
export type McpAsk = components['schemas']['AskOut'];
export type McpGrant = components['schemas']['GrantOut'];

// ─── Phase 5 · Der Assistent (docs/konzept/phase5-bauplan.md) ─────────────────

/** **Gespräch und Handgriff** – Backend `schemas/assistant.py`. Beides sind Ereignisse im Log;
 *  offen ist abgeleitet. */
export type Talk = components['schemas']['TalkOut'];
export type TalkFile = components['schemas']['FileRef'];
/** Ein Wert in Worten – die Oberfläche baut selbst Zeilen (Art, Versand), darum nur Feld und Wort Pflicht. */
export type HandgriffValue = Pick<components['schemas']['Value'], 'field' | 'word'> & Partial<components['schemas']['Value']>;
export type Handgriff = components['schemas']['HandgriffOut'];
export type Pinned = components['schemas']['PinnedOut'];

/** **Der Schluss** (E13) – je Stück wohin, Papiere, Befunde ohne Nachweis. */
export type OrderFinish = components['schemas']['FinishOut'];
export type FinishUnit = components['schemas']['FinishUnitOut'];

// ─── Neubau E14: Termine, Fristen, Kosten, Anlagen (`schemas/planning.py`) ────
export type Loop = components['schemas']['LoopOut'];
export type StepDate = components['schemas']['StepDateOut'];
export type WeekDay = components['schemas']['WeekDay'];
export type WeekItem = components['schemas']['WeekItem'];
export type Deadline = components['schemas']['DeadlineOut'];
export type PartyOrder = components['schemas']['PartyOrderOut'];
export type Inside = components['schemas']['InsideOut'];
export type PieceAsset = components['schemas']['AssetOut'];
/** Die Mappe zur Konformität an einem Stück. */
export type PieceConformity = components['schemas']['ConformityOut'];

import type { ErpAdminUpdate } from '@/types';

/** Die Sprachen einer Person und eines Papiers (`domain/tongue`), mit ihrem deutschen Namen. */
export type Language = NonNullable<ErpAdminUpdate['language']>;
export const LANGUAGES: Record<Language, string> = { de: 'Deutsch', fr: 'Französisch', en: 'Englisch', it: 'Italienisch' };

/** Zur Wahl in `Segmented`. */
export const LANGUAGE_OPTIONS = (Object.keys(LANGUAGES) as Language[]).map((value) => ({ value, label: LANGUAGES[value] }));

/** Eine Sprache aus einem Vorschlag oder dem Speicher des Browsers – was keine unserer Sprachen ist, zählt nicht. */
export const languageOf = (raw: unknown): Language | undefined =>
  (typeof raw === 'string' && Object.hasOwn(LANGUAGES, raw) ? raw as Language : undefined);

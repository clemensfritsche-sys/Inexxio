import type { ErpAdminUpdate } from '@/types';

/** ►► **Die Sprachen, in denen wir schreiben** (`schemas/admin.Language`) – an der Person und am Geld eines Auftrags. ◄◄ */
export type Language = NonNullable<ErpAdminUpdate['language']>;
export const LANGUAGES: Record<Language, string> = { de: 'Deutsch', fr: 'Französisch', en: 'Englisch', it: 'Italienisch' };

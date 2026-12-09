import en from './en.json';
import vi from './vi.json';

export const LOCALES = ['en', 'vi'] as const;
export type Lang = (typeof LOCALES)[number];
export type Key = keyof typeof en;

const DICTS: Record<Lang, Record<string, string>> = { en, vi };

/** Every en string needs a vi twin and the other way round; the build stops otherwise. */
export function checkDicts(dicts: Record<string, Record<string, string>> = DICTS): void {
  const [base, ...rest] = Object.entries(dicts);
  for (const [lang, d] of rest) {
    const missing = Object.keys(base[1]).filter((k) => !(k in d));
    const extra = Object.keys(d).filter((k) => !(k in base[1]));
    if (missing.length || extra.length)
      throw new Error(`i18n: ${lang} lacks [${missing.join(', ')}] and has extra [${extra.join(', ')}] against ${base[0]}`);
  }
}
checkDicts();

/** A UI string; {name} placeholders are filled from vars. */
export function t(lang: Lang, key: Key, vars: Record<string, string | number> = {}): string {
  return DICTS[lang][key].replace(/\{(\w+)\}/g, (_, k) => String(vars[k] ?? `{${k}}`));
}

/** A digest failure reason in the page's language; a reason the site has no words for stays as the digest wrote it. */
export function reason(lang: Lang, words: string): string {
  return DICTS[lang][`reason.${words}`] ?? words;
}

/** getStaticPaths entries for both languages: en at the site root, vi under /vi/. */
export function langPaths() {
  return LOCALES.map((lang) => ({ params: { lang: lang === 'en' ? undefined : lang }, props: { lang } }));
}

const BASE = import.meta.env.BASE_URL.replace(/\/?$/, '/');

/** A site URL for a path ('' for home, 'games/<id>/', ...) in a language. */
export function href(lang: Lang, path = ''): string {
  return BASE + (lang === 'en' ? '' : `${lang}/`) + path;
}

/** The same page in the other language. */
export function otherLang(lang: Lang): Lang {
  return lang === 'en' ? 'vi' : 'en';
}

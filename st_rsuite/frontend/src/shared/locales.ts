/**
 * The RSuite locales st-rsuite exposes, and how a Python `locale=` string or a
 * browser language tag resolves to one of them.
 *
 * Kept free of React and DOM imports so the unit tests can load it directly.
 * test/locales.test.ts compares this table against the locales the installed
 * rsuite package ships, so a locale added upstream cannot go unnoticed.
 */
import type { ComponentProps } from "react";
import type { CustomProvider } from "rsuite";

export type RsuiteLocale = ComponentProps<typeof CustomProvider>["locale"];

// Map Python-side locale strings to lazy locale imports. Static literal paths
// keep each locale statically analyzable so Rollup emits one chunk per locale.
export const localeLoaders: Record<
  string,
  () => Promise<{ default: RsuiteLocale }>
> = {
  ar_EG: () => import("rsuite/locales/ar_EG"),
  ca_ES: () => import("rsuite/locales/ca_ES"),
  cs_CZ: () => import("rsuite/locales/cs_CZ"),
  da_DK: () => import("rsuite/locales/da_DK"),
  de_DE: () => import("rsuite/locales/de_DE"),
  en_GB: () => import("rsuite/locales/en_GB"),
  en_US: () => import("rsuite/locales/en_US"),
  es_AR: () => import("rsuite/locales/es_AR"),
  es_ES: () => import("rsuite/locales/es_ES"),
  fa_IR: () => import("rsuite/locales/fa_IR"),
  fi_FI: () => import("rsuite/locales/fi_FI"),
  fr_FR: () => import("rsuite/locales/fr_FR"),
  gu_IN: () => import("rsuite/locales/gu_IN"),
  hu_HU: () => import("rsuite/locales/hu_HU"),
  it_IT: () => import("rsuite/locales/it_IT"),
  ja_JP: () => import("rsuite/locales/ja_JP"),
  kk_KZ: () => import("rsuite/locales/kk_KZ"),
  ko_KR: () => import("rsuite/locales/ko_KR"),
  nb_NO: () => import("rsuite/locales/nb_NO"),
  ne_NP: () => import("rsuite/locales/ne_NP"),
  nl_NL: () => import("rsuite/locales/nl_NL"),
  pl_PL: () => import("rsuite/locales/pl_PL"),
  pt_BR: () => import("rsuite/locales/pt_BR"),
  ru_RU: () => import("rsuite/locales/ru_RU"),
  sv_SE: () => import("rsuite/locales/sv_SE"),
  th_TH: () => import("rsuite/locales/th_TH"),
  tr_TR: () => import("rsuite/locales/tr_TR"),
  uk_UA: () => import("rsuite/locales/uk_UA"),
  zh_CN: () => import("rsuite/locales/zh_CN"),
  zh_TW: () => import("rsuite/locales/zh_TW"),
};

// Fallback from language code to default locale for that language
export const langFallback: Record<string, string> = {
  ar: "ar_EG",
  ca: "ca_ES",
  cs: "cs_CZ",
  da: "da_DK",
  de: "de_DE",
  en: "en_US",
  es: "es_ES",
  fa: "fa_IR",
  fi: "fi_FI",
  fr: "fr_FR",
  gu: "gu_IN",
  hu: "hu_HU",
  it: "it_IT",
  ja: "ja_JP",
  kk: "kk_KZ",
  ko: "ko_KR",
  // Browsers report Norwegian as "nb" (Bokmål), "nn" (Nynorsk) or the generic
  // "no". RSuite ships Bokmål only, so all three land on it: for a Nynorsk
  // reader Bokmål is far closer than the English they would otherwise get.
  nb: "nb_NO",
  ne: "ne_NP",
  nl: "nl_NL",
  nn: "nb_NO",
  no: "nb_NO",
  pl: "pl_PL",
  pt: "pt_BR",
  ru: "ru_RU",
  sv: "sv_SE",
  th: "th_TH",
  tr: "tr_TR",
  uk: "uk_UA",
  zh: "zh_CN",
};

/**
 * Resolve the locale key to load: an explicit key from Python wins, otherwise
 * the browser locale (navigator.language, passed in so this stays testable
 * without a DOM) maps to the closest RSuite key.
 * e.g. "ja-JP" → "ja_JP", "ja" → "ja_JP", "zh-TW" → "zh_TW"
 */
export function resolveLocaleKey(
  explicit: unknown,
  tag?: string,
): string | undefined {
  // Own keys only. The locale string comes from app data (and the browser), so
  // a plain lookup would accept "constructor" or "toString" as a known locale
  // and then call an Object.prototype member as if it were a chunk loader.
  const known = (key: string) => Object.hasOwn(localeLoaders, key);
  if (explicit) {
    return typeof explicit === "string" && known(explicit)
      ? explicit
      : undefined;
  }
  if (!tag) return undefined;
  // Try exact match: "ja-JP" → "ja_JP"
  const exact = tag.replace("-", "_");
  if (known(exact)) return exact;
  // Try language-only fallback: "ja" → "ja_JP"
  const lang = tag.split("-")[0].toLowerCase();
  const fallbackKey = Object.hasOwn(langFallback, lang)
    ? langFallback[lang]
    : undefined;
  return fallbackKey && known(fallbackKey) ? fallbackKey : undefined;
}

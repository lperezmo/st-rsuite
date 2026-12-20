import { describe, expect, it } from "bun:test";
import { readdirSync } from "node:fs";
import path from "node:path";
import {
  langFallback,
  localeLoaders,
  resolveLocaleKey,
} from "../src/shared/locales";

const shipped = readdirSync(
  path.resolve(import.meta.dir, "../node_modules/rsuite/locales"),
  { withFileTypes: true },
)
  .filter((entry) => entry.isDirectory())
  .map((entry) => entry.name)
  .sort();

describe("locale table", () => {
  it("exposes every locale the installed rsuite ships", () => {
    expect(shipped.length).toBeGreaterThan(0);
    expect(Object.keys(localeLoaders).sort()).toEqual(shipped);
  });

  it("only falls back to locales that exist", () => {
    for (const target of Object.values(langFallback)) {
      expect(Object.keys(localeLoaders)).toContain(target);
    }
  });

  it("loads the Norwegian locale", async () => {
    const mod = await localeLoaders.nb_NO();
    expect(mod.default?.DateTimeFormats?.today).toBe("I dag");
  });
});

describe("resolveLocaleKey", () => {
  it("takes a known explicit key and ignores the browser", () => {
    expect(resolveLocaleKey("nb_NO", "ja-JP")).toBe("nb_NO");
  });

  it("rejects unknown, inherited and non-string explicit keys", () => {
    expect(resolveLocaleKey("xx_XX", "ja-JP")).toBeUndefined();
    expect(resolveLocaleKey("constructor", "ja-JP")).toBeUndefined();
    expect(resolveLocaleKey(42, "ja-JP")).toBeUndefined();
  });

  it("maps browser tags to the closest locale", () => {
    expect(resolveLocaleKey(undefined, "ja-JP")).toBe("ja_JP");
    expect(resolveLocaleKey(undefined, "zh-TW")).toBe("zh_TW");
    expect(resolveLocaleKey(null, "fr")).toBe("fr_FR");
  });

  it("maps every Norwegian browser tag to Bokmål", () => {
    expect(resolveLocaleKey(undefined, "nb-NO")).toBe("nb_NO");
    expect(resolveLocaleKey(undefined, "nb")).toBe("nb_NO");
    expect(resolveLocaleKey(undefined, "no")).toBe("nb_NO");
    expect(resolveLocaleKey(undefined, "no-NO")).toBe("nb_NO");
    expect(resolveLocaleKey(undefined, "nn")).toBe("nb_NO");
    expect(resolveLocaleKey(undefined, "nn-NO")).toBe("nb_NO");
  });

  it("returns nothing for an unsupported or missing browser tag", () => {
    expect(resolveLocaleKey(undefined, "xx-YY")).toBeUndefined();
    expect(resolveLocaleKey(undefined, "toString")).toBeUndefined();
    expect(resolveLocaleKey(undefined, undefined)).toBeUndefined();
  });
});

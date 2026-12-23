/**
 * Shared renderer utilities for creating v2 component renderers with React.
 *
 * With isolate_styles=False, the component renders directly in the DOM (no
 * Shadow DOM). RSuite styles inject into document.head and popups portal
 * to document.body; both work correctly in this mode.
 *
 * Locales load lazily: each RSuite locale is its own chunk (see build.mjs),
 * so a page downloads only the locale it actually renders. The first paint of
 * a localized widget goes out with RSuite's built-in English strings and
 * re-renders when the locale chunk arrives.
 */
import {
  FrontendRenderer,
  FrontendRendererArgs,
} from "@streamlit/component-v2-lib";
import { StrictMode, FC } from "react";
import { createRoot, Root } from "react-dom/client";
import { CustomProvider } from "rsuite";
import { localeLoaders, resolveLocaleKey, RsuiteLocale } from "./locales";
import { SetValue } from "./setValue";
import { applyStreamlitPrimaryPalette, getStreamlitRsuiteTheme } from "./theme";

// Locales already fetched this page; shared across every widget instance.
const loadedLocales = new Map<string, RsuiteLocale>();

const reactRoots: WeakMap<FrontendRendererArgs["parentElement"], Root> =
  new WeakMap();

/** Props the wrapped React component receives from the renderer. */
export type RendererProps<
  TState extends Record<string, unknown> = Record<string, unknown>,
  TData extends Record<string, unknown> = Record<string, unknown>,
> = {
  data: TData;
  setStateValue: FrontendRendererArgs<TState, TData>["setStateValue"];
};

/**
 * Creates a FrontendRenderer that wraps a React component with RSuite CustomProvider.
 * Handles root management, theme injection, locale loading, and cleanup.
 */
export function createRsuiteRenderer<
  TState extends Record<string, unknown>,
  TData extends Record<string, unknown>,
>(
  Component: FC<RendererProps<TState, TData>>,
): FrontendRenderer<TState, TData> {
  return (args) => {
    const { data, parentElement, setStateValue } = args;

    const rootElement = parentElement.querySelector(".react-root");
    if (!rootElement) {
      throw new Error("React root element (.react-root) not found");
    }

    let reactRoot = reactRoots.get(parentElement);
    if (!reactRoot) {
      reactRoot = createRoot(rootElement);
      reactRoots.set(parentElement, reactRoot);
    }

    // Resolve the theme from this component's own element: Streamlit's --st-*
    // custom properties live on the per-component wrapper, not the document.
    // Both reads happen every render for the same reason the theme mode is
    // uncached: an appearance change rewrites these properties and re-invokes
    // the renderer, and that render is the only signal there is.
    const theme = getStreamlitRsuiteTheme(rootElement);
    applyStreamlitPrimaryPalette(rootElement);
    const explicit = (data as Record<string, unknown>).locale;
    const localeKey = resolveLocaleKey(explicit, navigator?.language);

    const renderTree = () => {
      const locale = localeKey ? loadedLocales.get(localeKey) : undefined;
      reactRoot!.render(
        <StrictMode>
          <CustomProvider theme={theme} locale={locale}>
            <SetValue data={data} setStateValue={setStateValue}>
              {(shownData, sendStateValue) => (
                <Component data={shownData} setStateValue={sendStateValue} />
              )}
            </SetValue>
          </CustomProvider>
        </StrictMode>,
      );
    };

    if (localeKey && !loadedLocales.has(localeKey)) {
      localeLoaders[localeKey]().then((mod) => {
        loadedLocales.set(localeKey, mod.default);
        // Skip the re-render if this instance unmounted while the chunk loaded.
        if (reactRoots.get(parentElement) === reactRoot) renderTree();
      });
    }

    renderTree();

    return () => {
      const root = reactRoots.get(parentElement);
      if (root) {
        root.unmount();
        reactRoots.delete(parentElement);
      }
    };
  };
}

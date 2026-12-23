/**
 * The frontend half of `set_value()`: Python sends the value with an id, and
 * each id is shown and confirmed once, whatever the user selected before.
 */
import {
  createContext,
  type ReactNode,
  useContext,
  useEffect,
  useRef,
} from "react";

type SetValueRequest = {
  id: string;
  /** The component's state in Python. */
  state: Record<string, unknown>;
  /** The entries of `data` that carry the value. */
  data: Record<string, unknown>;
};

type SetStateValue = (name: never, value: never) => void;

type Seen = { given: string; replaced: boolean; confirmed: boolean };

// Outlives a remount, which must not bring back a value the user has changed.
const seen = new Map<string, Seen>();
const REMEMBERED = 1000;

const SetValueId = createContext<string | null>(null);

/** Changes when the app set the value: take it over even if it is the same. */
export function useSetValueId(): string | null {
  return useContext(SetValueId);
}

function look(id: string, given: string): Seen {
  let entry = seen.get(id);
  if (!entry) {
    entry = { given, replaced: false, confirmed: false };
    seen.set(id, entry);
    if (seen.size > REMEMBERED) seen.delete(seen.keys().next().value!);
  }
  // From the next change of `value=` on, that counts again.
  if (entry.given !== given) entry.replaced = true;
  return entry;
}

export function SetValue<
  TData extends Record<string, unknown>,
  TSet extends SetStateValue,
>({
  data,
  setStateValue,
  children,
}: {
  data: TData;
  setStateValue: TSet;
  children: (data: TData, setStateValue: TSet) => ReactNode;
}) {
  const request = (data.setValue ?? null) as SetValueRequest | null;
  const entry =
    request &&
    look(
      request.id,
      JSON.stringify(Object.keys(request.data).map((name) => data[name])),
    );
  const shown =
    request && !entry!.replaced ? { ...data, ...request.data } : data;

  // What a component sends while it takes the value over is not an edit.
  const latest = useRef({
    setStateValue,
    quiet: false,
    sent: {} as Record<string, string>,
  });
  latest.current.setStateValue = setStateValue;
  latest.current.quiet = entry !== null && !entry.confirmed;
  const send = useRef(((name: never, value: never) => {
    if (latest.current.quiet) return;
    latest.current.sent[name] = JSON.stringify(value);
    latest.current.setStateValue(name, value);
  }) as TSet).current;

  // Runs after the effects of the component inside.
  useEffect(() => {
    if (!request || !entry || entry.confirmed) return;
    entry.confirmed = true;
    latest.current.quiet = false;
    // Every send reruns the app, which may set the same value in each run.
    const { sent } = latest.current;
    const values = Object.entries(request.state);
    if (values.every(([name, value]) => sent[name] === JSON.stringify(value))) {
      return;
    }
    for (const [name, value] of values) {
      sent[name] = JSON.stringify(value);
      setStateValue(name as never, value as never);
    }
  });

  return (
    <SetValueId.Provider value={request?.id ?? null}>
      {children(shown, send)}
    </SetValueId.Provider>
  );
}

/**
 * The frontend half of `set_value()`: Python sends the value with an id. It is
 * shown whatever the user selected before, and confirmed by adding the id to the
 * component's state. Until Python has that id, it keeps to the value it set.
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
  /** Python has the id already. */
  confirmed: boolean;
  /** New with every call, also when the value and the id are the same. */
  show: string;
  /** The component's state in Python. */
  state: Record<string, unknown>;
  /** The entries of `data` that carry the value; null when it no longer counts. */
  data: Record<string, unknown> | null;
};

type SetStateValue = (name: never, value: never) => void;

type Shown = { given: string | null; replaced: boolean; done: boolean };

// Outlives a remount, so that a changed `value=` still counts after one.
const shownRequests = new Map<string, Shown>();

function remember(show: string): Shown {
  const entry = { given: null, replaced: false, done: false };
  shownRequests.set(show, entry);
  if (shownRequests.size > 1000) {
    shownRequests.delete(shownRequests.keys().next().value!);
  }
  return entry;
}

const SetValueShow = createContext<string | null>(null);

/** Changes when the app set the value: take it over even if it is the same. */
export function useSetValueId(): string | null {
  return useContext(SetValueShow);
}

function look(request: SetValueRequest, data: Record<string, unknown>): Shown {
  const entry = shownRequests.get(request.show) ?? remember(request.show);
  if (request.data) {
    const given = JSON.stringify(
      Object.keys(request.data).map((name) => data[name]),
    );
    // From the next change of `value=` on, that counts again.
    if (entry.given !== null && entry.given !== given) entry.replaced = true;
    entry.given = given;
  }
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
  // Python forgets the request when the app clears its session state, while the
  // browser keeps the value. So does what is shown.
  const last = useRef<SetValueRequest | null>(null);
  if (data.setValue) {
    const next = data.setValue as SetValueRequest;
    // The same request without its data: the user went on from the set value
    // before the component stopped taking it, so what is on screen stays.
    last.current =
      !next.data && last.current?.show === next.show
        ? { ...next, data: last.current.data }
        : next;
  }
  const request = last.current;
  const entry = request && look(request, data);
  const shown =
    request?.data && !entry!.replaced ? { ...data, ...request.data } : data;

  // What a component sends while it takes the value over is not an edit.
  const latest = useRef({ setStateValue, quiet: false });
  latest.current.setStateValue = setStateValue;
  latest.current.quiet = entry !== null && !entry.done;
  const send = useRef(((name: never, value: never) => {
    if (!latest.current.quiet) latest.current.setStateValue(name, value);
  }) as TSet).current;

  const mounted = useRef(false);

  // Runs after the effects of the component inside.
  useEffect(() => {
    const isNew = !mounted.current;
    mounted.current = true;
    if (!request || !entry) return;
    const wasDone = entry.done;
    entry.done = true;
    latest.current.quiet = false;
    // An unsent form is gone after a remount, and the confirmation with it.
    if (request.confirmed || (wasDone && !isNew)) return;
    for (const [name, value] of [
      ...Object.entries(request.state),
      ["set_value_id", request.id],
    ]) {
      setStateValue(name as never, value as never);
    }
  });

  return (
    <SetValueShow.Provider value={request?.show ?? null}>
      {children(shown, send)}
    </SetValueShow.Provider>
  );
}

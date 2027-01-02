/**
 * What a component shows besides `value=`.
 *
 * After it was mounted again (a popover opened, a layout changed), it shows the
 * value it has in Python, or what the user selected since, not `value=`.
 *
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

/** What the component is in Python. */
type Current = {
  /** New whenever the state is. */
  id: string;
  state: Record<string, unknown>;
  /** The entry of `data` that carries each entry of the state. */
  names: Record<string, string>;
};

type SetStateValue = (name: never, value: never) => void;

type Shown = { given: string | null; replaced: boolean; done: boolean };

// Outlives a remount, so that a changed `value=` still counts after one.
const shownRequests = new Map<string, Shown>();

function keep<T>(all: Map<string, T>, key: string, entry: T): T {
  all.delete(key);
  all.set(key, entry);
  if (all.size > 1000) all.delete(all.keys().next().value!);
  return entry;
}

// What the user selected, by the id of the state Python had then. Python may not
// have it yet: a run takes time, and a form waits until it is submitted. Streamlit
// still sends it if the component is unmounted.
const edits = new Map<string, Record<string, unknown>>();

const editsSince = (current: Current | undefined) =>
  current && edits.get(current.id);

const SetValueShow = createContext<string | null>(null);

/** Changes when there is a value to take over, even if it is the same. */
export function useSetValueId(): string | null {
  return useContext(SetValueShow);
}

function look(request: SetValueRequest, data: Record<string, unknown>): Shown {
  const entry =
    shownRequests.get(request.show) ??
    keep(shownRequests, request.show, {
      given: null,
      replaced: false,
      done: false,
    });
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

/** The value of a component that was mounted again, as entries of `data`. */
type Start = {
  data: Record<string, unknown>;
  /** What it was made from. */
  id: string;
  given: string;
  show: string | undefined;
};

function startFrom(
  current: Current,
  data: Record<string, unknown>,
  show: string | undefined,
): Start {
  const state = { ...current.state, ...editsSince(current) };
  return {
    data: Object.fromEntries(
      Object.entries(current.names).map(([name, entry]) => [
        entry,
        state[name],
      ]),
    ),
    id: current.id,
    given: givenTo(current, data),
    show,
  };
}

/** `value=`, to see whether it changes. */
function givenTo(current: Current, data: Record<string, unknown>): string {
  return JSON.stringify(
    Object.values(current.names).map((entry) => data[entry]),
  );
}

/**
 * Python sends everything again when the value changes. What is still the same
 * keeps its identity: RSuite starts over with a new list of items, and drops the
 * tags the user created.
 */
function useUnchanged<TData extends Record<string, unknown>>(
  incoming: TData,
): TData {
  const last = useRef({ incoming, data: incoming });
  if (last.current.incoming !== incoming) {
    const before: Record<string, unknown> = last.current.data;
    const data = Object.fromEntries(
      Object.entries(incoming).map(([name, value]) => [
        name,
        typeof value === "object" &&
        JSON.stringify(value) === JSON.stringify(before[name])
          ? before[name]
          : value,
      ]),
    ) as TData;
    last.current = { incoming, data };
  }
  return last.current.data;
}

export function SetValue<
  TData extends Record<string, unknown>,
  TSet extends SetStateValue,
>({
  data: incoming,
  setStateValue,
  children,
}: {
  data: TData;
  setStateValue: TSet;
  children: (data: TData, setStateValue: TSet) => ReactNode;
}) {
  const data = useUnchanged(incoming);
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

  const current = data.current as Current | undefined;
  const latest = useRef({
    setStateValue,
    current,
    quiet: false,
    edited: false,
  });

  // Counts until `value=` changes or the app sets a value. Until the user edits
  // the component, Python may still have been on the way to what it has now.
  const start = useRef<Start | null | undefined>(undefined);
  const turn = useRef(0);
  const show = request?.show;
  if (start.current === undefined) {
    start.current = current ? startFrom(current, data, show) : null;
  } else if (start.current && current) {
    if (
      start.current.given !== givenTo(current, data) ||
      start.current.show !== show
    ) {
      start.current = null;
      turn.current++;
    } else if (start.current.id !== current.id && !latest.current.edited) {
      start.current = startFrom(current, data, show);
      turn.current++;
    }
  }

  const shown = start.current
    ? { ...data, ...start.current.data }
    : request?.data && !entry!.replaced
      ? { ...data, ...request.data }
      : data;

  // What a component sends while it takes the value over is not an edit.
  latest.current.setStateValue = setStateValue;
  latest.current.current = current;
  latest.current.quiet = entry !== null && !entry.done;
  const send = useRef(((name: never, value: never) => {
    const now = latest.current;
    if (now.quiet) return;
    now.edited = true;
    if (now.current) {
      keep(edits, now.current.id, {
        ...editsSince(now.current),
        [name]: value,
      });
    }
    now.setStateValue(name, value);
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
    // After a remount it may have to be confirmed again, with what the user
    // selected since.
    if (request.confirmed || (wasDone && !isNew)) return;
    for (const [name, value] of [
      ...Object.entries({
        ...request.state,
        ...editsSince(current),
      }),
      ["set_value_id", request.id],
    ]) {
      setStateValue(name as never, value as never);
    }
  });

  return (
    <SetValueShow.Provider value={`${request?.show} ${turn.current}`}>
      {children(shown, send)}
    </SetValueShow.Provider>
  );
}

import { GlobalRegistrator } from "@happy-dom/global-registrator";
import { afterAll, afterEach, beforeAll, expect, test } from "bun:test";
import { act, type ReactNode } from "react";
import type { Root } from "react-dom/client";
import { SetValue } from "../src/shared/setValue";
import { keyOfScalar, useSyncedValue } from "../src/shared/useSyncedValue";

// Only here, so that the other test files keep running without a document.
let createRoot: (container: Element) => Root;
beforeAll(async () => {
  GlobalRegistrator.register();
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  ({ createRoot } = await import("react-dom/client"));
});
afterAll(async () => {
  await GlobalRegistrator.unregister();
});

type Data = Record<string, unknown>;
type Send = (name: string, value: unknown) => void;

/** A component that takes its value over the way all of them do. */
function Field({ data, send }: { data: Data; send: Send }) {
  const given = data.value as string;
  const [value, setValue] = useSyncedValue(keyOfScalar(given), () => given);
  const pick = () => {
    setValue("picked");
    send("selected_value", "picked");
  };
  return <button onClick={pick}>{value}</button>;
}

let ids = 0;
const request = (value: string) => ({
  id: `id-${++ids}`,
  confirmed: false,
  show: `show-${++ids}`,
  state: { selected_value: value },
  data: { value },
});
const confirmation = (setValue: ReturnType<typeof request>) => [
  ["selected_value", setValue.state.selected_value],
  ["set_value_id", setValue.id],
];

const roots = new Set<Root>();
afterEach(() => {
  for (const root of roots) act(() => root.unmount());
  roots.clear();
});

function mount(first: Data) {
  const sent: [string, unknown][] = [];
  const setStateValue: Send = (name, value) => {
    sent.push([name, value]);
  };
  const container = document.createElement("div");
  document.body.append(container);
  const root = createRoot(container);
  roots.add(root);
  const draw = (element: ReactNode) => act(() => root.render(element));
  const show = (extra: Data) =>
    draw(
      <SetValue
        data={{ value: "start", ...extra }}
        setStateValue={setStateValue}
      >
        {(data, send) => <Field data={data} send={send} />}
      </SetValue>,
    );
  show(first);
  const button = () => container.querySelector("button")!;
  return {
    sent,
    show,
    shown: () => button().textContent,
    pick: () => act(() => button().click()),
    unmount: () => {
      act(() => root.unmount());
      roots.delete(root);
    },
  };
}

test("a remount after the set value gave way sends only value=", () => {
  const refused = request("refused");
  mount({ setValue: refused }).unmount();
  // Python does not know that it was shown, and asks for value= instead.
  const setValue = request("start");
  for (let i = 0; i < 2; i++) {
    const view = mount({ setValue });
    expect(view.shown()).toBe("start");
    expect(view.sent).toEqual(confirmation(setValue) as never);
    view.unmount();
  }
  const view = mount({ setValue: { ...setValue, confirmed: true } });
  expect(view.shown()).toBe("start");
  view.pick();
  expect(view.shown()).toBe("picked");
  expect(view.sent).toEqual([["selected_value", "picked"]]);
});

test("a component on screen gives way to value= without an edit", () => {
  const view = mount({ setValue: request("refused") });
  view.pick();
  view.sent.length = 0;
  const setValue = request("start");
  view.show({ setValue });
  expect(view.shown()).toBe("start");
  expect(view.sent).toEqual(confirmation(setValue) as never);
});

test("what the user picked stays when the set value no longer counts", () => {
  const setValue = { ...request("set"), confirmed: true };
  const view = mount({ setValue });
  view.pick();
  const gone = { ...setValue, data: null };
  view.show({ setValue: gone });
  view.show({ setValue: gone });
  expect(view.shown()).toBe("picked");
  expect(view.sent).toEqual([["selected_value", "picked"]]);
  view.show({ value: "changed", setValue: gone });
  expect(view.shown()).toBe("changed");
});

test("value= is shown when a new request comes without its data", () => {
  const setValue = { ...request("set"), confirmed: true };
  const view = mount({ setValue });
  view.show({ setValue: { ...setValue, show: "another", data: null } });
  expect(view.shown()).toBe("start");
  expect(view.sent).toEqual([]);
});

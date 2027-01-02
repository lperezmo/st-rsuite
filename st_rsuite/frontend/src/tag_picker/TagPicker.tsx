import { FC, useCallback, useId, useMemo, useRef } from "react";
import { FrontendRendererArgs } from "@streamlit/component-v2-lib";
import { TagPicker as RsuiteTagPicker } from "rsuite";
import { useSyncedValue, keyOfList } from "../shared/useSyncedValue";
import { FieldLabel } from "../shared/FieldLabel";
import {
  useAnchoredPopup,
  type PickerPlacement,
} from "../shared/useAnchoredPopup";

export type TagPickerState = {
  selected_values: string[];
};

type Item = {
  value: string;
  label: string;
  group?: string;
};

export type TagPickerData = {
  label: string;
  items: Item[];
  value: string[];
  groupBy: string | null;
  searchable: boolean;
  virtualized: boolean;
  creatable: boolean;
  disabledItems: string[];
  appearance: "default" | "subtle";
  size: "lg" | "md" | "sm" | "xs";
  placeholder: string;
  placement: string;
  disabled: boolean;
  cleanable: boolean;
  block: boolean;
  loading: boolean;
  help?: string | null;
  locale?: string | null;
};

type Props = {
  data: TagPickerData;
  setStateValue: FrontendRendererArgs<
    TagPickerState,
    TagPickerData
  >["setStateValue"];
};

const TagPickerComponent: FC<Props> = ({ data, setStateValue }) => {
  const {
    label,
    items,
    value,
    groupBy,
    searchable,
    virtualized,
    creatable,
    disabledItems,
    appearance,
    size,
    placeholder,
    placement,
    disabled,
    cleanable,
    block,
    loading,
    help,
  } = data;

  const fieldId = useId();
  const popup = useAnchoredPopup(placement);

  const [selected, emitSelected] = useSyncedValue<string[]>(
    keyOfList(value),
    () => value || [],
  );

  // RSuite shows no tag without an item, and forgets the tags the user created
  // when the component is mounted again or the items change.
  const latest = useRef(selected);
  latest.current = selected;
  const known = useMemo(() => {
    const given = new Set(items.map((item) => item.value));
    const all = new Set([...(value || []), ...latest.current]);
    const created = creatable ? [...all].filter((v) => !given.has(v)) : [];
    return created.length
      ? [...items, ...created.map((v) => ({ value: v, label: v }))]
      : items;
  }, [items, value, creatable]);

  const handleChange = useCallback(
    (newValues: string[] | null) => {
      const vals = (newValues || []).map(String);
      emitSelected(vals);
      setStateValue("selected_values", vals);
    },
    [emitSelected, setStateValue],
  );

  return (
    <div style={{ width: "100%", padding: "4px 0" }}>
      <FieldLabel htmlFor={fieldId} label={label} help={help} />
      <RsuiteTagPicker
        id={fieldId}
        data={known}
        value={selected}
        onChange={handleChange}
        groupBy={groupBy ?? undefined}
        searchable={searchable}
        virtualized={virtualized}
        creatable={creatable}
        disabledItemValues={disabledItems || []}
        appearance={appearance}
        size={size}
        placeholder={placeholder || undefined}
        ref={popup.ref}
        onOpen={popup.onOpen}
        onClose={popup.onClose}
        placement={placement as PickerPlacement}
        disabled={disabled}
        cleanable={cleanable}
        block={block}
        loading={loading}
        style={{ width: "100%" }}
      />
    </div>
  );
};

export default TagPickerComponent;

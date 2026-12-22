import { FC, useCallback, useEffect, useId, useMemo, useState } from "react";
import { FrontendRendererArgs } from "@streamlit/component-v2-lib";
import { TimePicker as RsuiteTimePicker } from "rsuite";
import { useSyncedValue, keyOfScalar } from "../shared/useSyncedValue";
import { isUnfinishedDate } from "../shared/dateValue";
import {
  buildDisableHiddenHours,
  buildHideHours,
  buildHideMinutes,
  buildHideSeconds,
  toMeridiemCells,
} from "../shared/timeConstraints";
import { FieldLabel } from "../shared/FieldLabel";
import {
  useAnchoredPopup,
  type PickerPlacement,
} from "../shared/useAnchoredPopup";

export type TimePickerState = {
  selected_time: string | null;
};

export type TimePickerData = {
  label: string;
  value: string | null;
  format: string;
  appearance: "default" | "subtle";
  size: "lg" | "md" | "sm" | "xs";
  placeholder: string;
  placement: string;
  disabled: boolean;
  cleanable: boolean;
  block: boolean;
  showMeridiem: boolean;
  editable: boolean;
  loading: boolean;
  help?: string | null;
  hiddenHours?: number[];
  hiddenMinutes?: number[];
  hiddenSeconds?: number[];
  minHour?: number | null;
  maxHour?: number | null;
  locale?: string | null;
};

type Props = {
  data: TimePickerData;
  setStateValue: FrontendRendererArgs<
    TimePickerState,
    TimePickerData
  >["setStateValue"];
};

function toISOTime(d: Date | null): string | null {
  if (!d || isNaN(d.getTime())) return null;
  const h = String(d.getHours()).padStart(2, "0");
  const m = String(d.getMinutes()).padStart(2, "0");
  const s = String(d.getSeconds()).padStart(2, "0");
  return `${h}:${m}:${s}`;
}

function parseTime(val: string | null): Date | null {
  if (!val) return null;
  const d = new Date(`2000-01-01T${val}`);
  return isNaN(d.getTime()) ? null : d;
}

const TimePickerComponent: FC<Props> = ({ data, setStateValue }) => {
  const {
    label,
    value,
    format,
    appearance,
    size,
    placeholder,
    placement,
    disabled,
    cleanable,
    block,
    showMeridiem,
    editable,
    loading,
    help,
    hiddenHours,
    hiddenMinutes,
    hiddenSeconds,
    minHour,
    maxHour,
  } = data;

  const fieldId = useId();
  const popup = useAnchoredPopup(placement);

  const [selected, emitSelected] = useSyncedValue<Date | null>(
    keyOfScalar(value),
    () => parseTime(value),
  );

  // Each builder gets only the fields it reads, so its memo depends on exactly
  // those and nothing else.
  const hideHours = useMemo(
    () => buildHideHours({ hiddenHours, minHour, maxHour }),
    [hiddenHours, minHour, maxHour],
  );
  const disableHiddenHours = useMemo(
    () => buildDisableHiddenHours(hideHours),
    [hideHours],
  );
  // The time selected in the open panel, before OK. Null follows `selected`.
  const [panelTime, setPanelTime] = useState<Date | null>(null);
  useEffect(() => setPanelTime(null), [selected]);
  const isPM = ((panelTime ?? selected)?.getHours() ?? 0) >= 12;
  const hideHourCells = useMemo(
    () => (showMeridiem ? toMeridiemCells(hideHours, isPM) : hideHours),
    [hideHours, isPM, showMeridiem],
  );
  const closePopup = popup.onClose;
  const handleClose = useCallback(() => {
    setPanelTime(null);
    closePopup();
  }, [closePopup]);

  const handleChange = useCallback(
    (newValue: Date | null) => {
      emitSelected(newValue);
      if (
        newValue &&
        (isUnfinishedDate(newValue) || disableHiddenHours?.(newValue))
      ) {
        // Python keeps the last valid time while the field shows the error.
        return;
      }
      const iso = toISOTime(newValue);
      setStateValue("selected_time", iso);
    },
    [disableHiddenHours, emitSelected, setStateValue],
  );

  const hideMinutes = useMemo(
    () => buildHideMinutes({ hiddenMinutes }),
    [hiddenMinutes],
  );
  const hideSeconds = useMemo(
    () => buildHideSeconds({ hiddenSeconds }),
    [hiddenSeconds],
  );

  // If showMeridiem is true, use 12-hour format
  const effectiveFormat =
    showMeridiem && format === "HH:mm" ? "hh:mm aa" : format;

  return (
    <div style={{ width: "100%", padding: "4px 0" }}>
      <FieldLabel htmlFor={fieldId} label={label} help={help} />
      <RsuiteTimePicker
        id={fieldId}
        value={selected}
        onChange={handleChange}
        format={effectiveFormat}
        appearance={appearance}
        size={size}
        placeholder={placeholder || undefined}
        ref={popup.ref}
        onOpen={popup.onOpen}
        onClose={handleClose}
        onSelect={setPanelTime}
        placement={placement as PickerPlacement}
        disabled={disabled}
        cleanable={cleanable}
        block={block}
        showMeridiem={showMeridiem}
        editable={editable}
        loading={loading}
        hideHours={hideHourCells}
        // Reaches the date picker this wraps, but is missing from its types.
        {...{ shouldDisableDate: disableHiddenHours }}
        hideMinutes={hideMinutes}
        hideSeconds={hideSeconds}
        style={{ width: "100%" }}
      />
    </div>
  );
};

export default TimePickerComponent;

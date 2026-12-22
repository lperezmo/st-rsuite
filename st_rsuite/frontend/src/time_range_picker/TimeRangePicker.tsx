import { FC, useCallback, useId, useMemo } from "react";
import { FrontendRendererArgs } from "@streamlit/component-v2-lib";
import { TimeRangePicker as RsuiteTimeRangePicker } from "rsuite";
import type { DateRange } from "rsuite/DateRangePicker";
import { useSyncedValue, keyOfPair } from "../shared/useSyncedValue";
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

export type TimeRangePickerState = {
  start_time: string | null;
  end_time: string | null;
};

export type TimeRangePickerData = {
  label: string;
  startValue: string | null;
  endValue: string | null;
  format: string;
  character: string;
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
  data: TimeRangePickerData;
  setStateValue: FrontendRendererArgs<
    TimeRangePickerState,
    TimeRangePickerData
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

const TimeRangePickerComponent: FC<Props> = ({ data, setStateValue }) => {
  const {
    label,
    startValue,
    endValue,
    format,
    character,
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

  const [selected, emitSelected] = useSyncedValue<DateRange | null>(
    keyOfPair(startValue, endValue),
    () => {
      const s = parseTime(startValue);
      const e = parseTime(endValue);
      return s && e ? [s, e] : null;
    },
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
  // The two panels share this predicate and RSuite does not report their AM/PM,
  // so hide only the hours that neither half of the day allows.
  const hideHourCells = useMemo(
    () => (showMeridiem ? toMeridiemCells(hideHours) : hideHours),
    [hideHours, showMeridiem],
  );

  const handleChange = useCallback(
    (newValue: DateRange | null) => {
      emitSelected(newValue);
      if (
        newValue?.some(
          (time) => isUnfinishedDate(time) || disableHiddenHours?.(time),
        )
      ) {
        // Python keeps the last valid range while the field shows the error.
        return;
      }
      const s = newValue ? toISOTime(newValue[0]) : null;
      const e = newValue ? toISOTime(newValue[1]) : null;
      setStateValue("start_time", s);
      setStateValue("end_time", e);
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

  const effectiveFormat =
    showMeridiem && format === "HH:mm" ? "hh:mm aa" : format;

  return (
    <div style={{ width: "100%", padding: "4px 0" }}>
      <FieldLabel htmlFor={fieldId} label={label} help={help} />
      <RsuiteTimeRangePicker
        id={fieldId}
        value={selected}
        onChange={handleChange}
        format={effectiveFormat}
        character={character}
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

export default TimeRangePickerComponent;

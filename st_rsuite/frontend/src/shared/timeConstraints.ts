/**
 * Build RSuite `hideHours` / `hideMinutes` / `hideSeconds` predicates from
 * declarative constraints.
 *
 * The standalone TimePicker / TimeRangePicker expose only the *hide* family
 * (there is no shouldDisableHour on them, unlike DatePicker in time mode), so a
 * hidden unit is removed from the scroll panel entirely. A callable cannot cross
 * the Python/JS boundary, so the wrappers send plain lists plus an optional hour
 * window and this reconstructs the predicates. Each builder returns `undefined`
 * when nothing is constrained, so the component omits the prop and RSuite keeps
 * every unit visible.
 */

export type TimeConstraints = {
  hiddenHours?: number[];
  hiddenMinutes?: number[];
  hiddenSeconds?: number[];
  // Inclusive hour window; hours outside it are hidden. Convenience for
  // business-hours pickers, on top of any explicit hiddenHours.
  minHour?: number | null;
  maxHour?: number | null;
};

export function buildHideHours(
  c: TimeConstraints,
): ((hour: number) => boolean) | undefined {
  const hidden = new Set(c.hiddenHours ?? []);
  const hasWindow = c.minHour != null || c.maxHour != null;
  if (hidden.size === 0 && !hasWindow) return undefined;
  return (hour: number) => {
    if (hidden.has(hour)) return true;
    if (c.minHour != null && hour < c.minHour) return true;
    if (c.maxHour != null && hour > c.maxHour) return true;
    return false;
  };
}

/**
 * With a 12-hour clock RSuite asks about cells 0-11 and does not say whether
 * AM or PM is selected. Turn the 24-hour predicate into one for those cells.
 * When `isPM` is unknown, a cell stays visible if either half of the day
 * allows it.
 */
export function toMeridiemCells(
  hideHours: ((hour: number) => boolean) | undefined,
  isPM?: boolean,
): ((cell: number) => boolean) | undefined {
  if (!hideHours) return undefined;
  if (isPM === undefined) {
    return (cell) => hideHours(cell) && hideHours(cell + 12);
  }
  return (cell) => hideHours(isPM ? cell + 12 : cell);
}

/**
 * Whether a picked time falls in a hidden hour. Hiding only removes cells, but
 * the AM/PM switch, the "now" shortcut and typing can still get there. Passed
 * as `shouldDisableDate`, which marks the time as an error and disables OK.
 * Typing into an empty range leaves its other end undefined, which is allowed.
 */
export function buildDisableHiddenHours(
  hideHours: ((hour: number) => boolean) | undefined,
): ((date: Date | null | undefined) => boolean) | undefined {
  return hideHours && ((date) => !!date && hideHours(date.getHours()));
}

export function buildHideMinutes(
  c: TimeConstraints,
): ((minute: number) => boolean) | undefined {
  const hidden = new Set(c.hiddenMinutes ?? []);
  if (hidden.size === 0) return undefined;
  return (minute: number) => hidden.has(minute);
}

export function buildHideSeconds(
  c: TimeConstraints,
): ((second: number) => boolean) | undefined {
  const hidden = new Set(c.hiddenSeconds ?? []);
  if (hidden.size === 0) return undefined;
  return (second: number) => hidden.has(second);
}

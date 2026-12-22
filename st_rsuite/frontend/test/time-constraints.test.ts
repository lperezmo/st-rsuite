import { describe, expect, it } from "bun:test";
import {
  buildDisableHiddenHours,
  buildHideHours,
  toMeridiemCells,
} from "../src/shared/timeConstraints";

const cells = Array.from({ length: 12 }, (_, cell) => cell);
const visible = (hide: ((cell: number) => boolean) | undefined) =>
  cells.filter((cell) => !hide?.(cell));

describe("hour limits on a 12-hour clock", () => {
  const office = buildHideHours({ minHour: 9, maxHour: 17 });
  const afternoon = buildHideHours({ minHour: 13, maxHour: 17 });

  it("shows the hours allowed in the selected half of the day", () => {
    expect(visible(toMeridiemCells(office, false))).toEqual([9, 10, 11]);
    expect(visible(toMeridiemCells(office, true))).toEqual([0, 1, 2, 3, 4, 5]);
    expect(visible(toMeridiemCells(afternoon, false))).toEqual([]);
  });

  it("shows hours allowed in either half when AM or PM is unknown", () => {
    expect(visible(toMeridiemCells(office))).toEqual([
      0, 1, 2, 3, 4, 5, 9, 10, 11,
    ]);
    expect(visible(toMeridiemCells(afternoon))).toEqual([1, 2, 3, 4, 5]);
  });

  it("rejects a time in a hidden hour", () => {
    const disabled = buildDisableHiddenHours(office);
    expect(disabled?.(new Date(2000, 0, 1, 9))).toBe(false);
    expect(disabled?.(new Date(2000, 0, 1, 17, 59))).toBe(false);
    expect(disabled?.(new Date(2000, 0, 1, 21))).toBe(true);
    expect(disabled?.(undefined)).toBe(false);
  });

  it("adds nothing without limits", () => {
    expect(toMeridiemCells(undefined, true)).toBe(undefined);
    expect(buildDisableHiddenHours(undefined)).toBe(undefined);
  });
});

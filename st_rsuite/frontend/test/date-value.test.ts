import { expect, it } from "bun:test";
import { isUnfinishedDate } from "../src/shared/dateValue";

it("tells a date being typed from a finished or cleared one", () => {
  const typed = (year: number) => {
    const date = new Date(2026, 5, 15);
    date.setFullYear(year);
    return date;
  };
  for (const year of [2, 20, 202]) {
    expect(isUnfinishedDate(typed(year))).toBe(true);
  }
  expect(isUnfinishedDate(new Date(""))).toBe(true);
  expect(isUnfinishedDate(typed(2027))).toBe(false);
  expect(isUnfinishedDate(null)).toBe(false);
  expect(isUnfinishedDate(undefined)).toBe(false);
});

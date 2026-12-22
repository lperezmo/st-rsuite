import { describe, expect, it } from "bun:test";
import {
  buildShouldDisableDate,
  isDateOutsideLimits,
} from "../src/shared/dateConstraints";

describe("isDateOutsideLimits", () => {
  const limits = buildShouldDisableDate({ minDate: "2026-06-15" });

  it("follows the limits for dates", () => {
    const outside = (day: number) =>
      isDateOutsideLimits(new Date(2026, 5, day), limits, "yyyy-MM-dd");
    expect(outside(14)).toBe(true);
    expect(outside(15)).toBe(false);
  });

  it("allows a month with at least one allowed day", () => {
    const outside = (month: number) =>
      isDateOutsideLimits(new Date(2026, month, 1), limits, "yyyy-MM");
    expect(outside(4)).toBe(true);
    expect(outside(5)).toBe(false);
  });

  it("allows everything without limits", () => {
    const date = new Date(1902, 0, 1);
    expect(isDateOutsideLimits(date, undefined, "yyyy-MM-dd")).toBe(false);
  });
});

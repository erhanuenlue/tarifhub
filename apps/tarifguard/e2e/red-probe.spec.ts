import { expect, test } from "@playwright/test";

// Temporary probe for PR #266: this test fails on purpose, so that `console` must be red.
test("red probe of PR #266", () => {
  expect(1).toBe(2);
});

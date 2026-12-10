import test from "node:test";
import assert from "node:assert/strict";
import { fetchDashboard, selectDashboard, validateDashboard } from "../src/utils/dashboardData.js";

test("dashboard requests send the login token and preserve API errors", async () => {
  const originalFetch = globalThis.fetch;
  const originalStorage = globalThis.localStorage;
  globalThis.localStorage = { getItem: () => "test-token" };
  const data = { configured: true, departments: [{ id: "Pantry", name: "Pantry" }], measures: [{ id: "visits", label: "Visits", unit: "visits" }], records: [{ departmentId: "Pantry", measureId: "visits", month: "2026-11", value: 12 }], stories: [] };
  try {
    globalThis.fetch = async (url, options) => {
      assert.equal(url, "/api/dashboard");
      assert.equal(options.headers.Authorization, "Bearer test-token");
      return Response.json(data);
    };
    const result = await fetchDashboard();
    assert.equal(selectDashboard(result, { start: "2026-11", end: "2026-11" }).totals.visits, 12);
    assert.equal(selectDashboard(result, { start: "2026-12" }).records.length, 0);
    globalThis.fetch = async () => Response.json({ detail: "Account has expired." }, { status: 403 });
    await assert.rejects(fetchDashboard(), /Account has expired/);
  } finally {
    globalThis.fetch = originalFetch;
    globalThis.localStorage = originalStorage;
  }
});

test("student stories retain full dates and follow department and inclusive month filters", () => {
  const data = { configured: true, departments: [{ id: "Pantry", name: "Pantry" }, { id: "Support", name: "Support" }], measures: [], records: [], stories: [
    { id: "one", attribution: "Alex", departmentId: "Pantry", month: "2026-11", date: "2026-11-12", quote: "Helpful" },
    { id: "two", attribution: "Jordan", departmentId: "Support", month: "2026-10", date: "2026-10-09", quote: "Thank you" },
  ] };
  validateDashboard(data);
  assert.equal(selectDashboard(data).stories.length, 2);
  assert.deepEqual(selectDashboard(data, { department: "Pantry", start: "2026-11", end: "2026-11" }).stories.map(story => story.id), ["one"]);
  assert.equal(selectDashboard(data, { start: "2026-12" }).stories.length, 0);
  for (const override of [{ date: "2026-02-30" }, { month: "2026-10" }, { quote: " " }, { attribution: "" }, { departmentId: "Unknown" }]) {
    assert.throws(() => validateDashboard({ ...data, stories: [{ ...data.stories[0], ...override }] }), /Invalid dashboard/);
  }
});

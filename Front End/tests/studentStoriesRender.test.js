import test from "node:test";
import assert from "node:assert/strict";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";

test("story cards render names, full dates, departments, escaped quotes, and accessible scroll controls", async () => {
  const server = await createServer({ server: { middlewareMode: true }, appType: "custom" });
  try {
    const { default: Stories } = await server.ssrLoadModule("/src/components/StudentStories.js");
    const props = {
      stories: [
        { id: "1", attribution: "Alex Example", date: "2026-11-12", departmentId: "pantry", quote: "Support helped me focus. <script>example</script>" },
        { id: "2", attribution: "Jordan Example", date: "2026-11-18", departmentId: "pantry", quote: "Thank you." },
      ],
      departments: [{ id: "pantry", name: "Food Pantry" }],
    };
    const html = renderToStaticMarkup(React.createElement(Stories, props));
    for (const expected of ["Alex Example", "Nov 12, 2026", "Food Pantry", "Support helped me focus.", "Next student stories", "Previous student stories", 'tabindex="0"', 'dateTime="2026-11-12"']) {
      assert.ok(html.includes(expected), `Missing ${expected}`);
    }
    assert.ok(html.includes("&lt;script&gt;example&lt;/script&gt;"));
    const empty = renderToStaticMarkup(React.createElement(Stories, { ...props, stories: [] }));
    assert.ok(empty.includes("No stories."));
    assert.ok(!empty.includes("Next student stories"));
  } finally {
    await server.close();
  }
});

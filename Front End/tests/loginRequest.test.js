import test from "node:test";
import assert from "node:assert/strict";
import { loginRequest } from "../src/utils/loginRequest.js";

test("successful login sends credentials and returns the account", async () => {
  const account = { access_token: "token", user_id: "A001", role: "admin" };
  const result = await loginRequest("A001", "password", async (url, options) => {
    assert.equal(url, "/api/login");
    assert.deepEqual(JSON.parse(options.body), { user_id: "A001", password: "password" });
    return Response.json(account);
  });
  assert.deepEqual(result, account);
});

test("plain text or HTML server failures are not labeled connection failures", async () => {
  for (const content of ["Internal Server Error", "<html>Bad Gateway</html>"]) {
    await assert.rejects(loginRequest("A001", "password", async () => new Response(content, { status: 500 })), /server error/);
  }
});

test("authentication errors, unexpected responses and network failures are distinct", async () => {
  await assert.rejects(loginRequest("A001", "wrong", async () => Response.json({ detail: "Invalid username or password." }, { status: 401 })), /Invalid username or password/);
  await assert.rejects(loginRequest("A001", "password", async () => new Response("<html>page</html>")), /unexpected response/);
  await assert.rejects(loginRequest("A001", "password", async () => { throw new TypeError("fetch failed"); }), /Unable to connect/);
});

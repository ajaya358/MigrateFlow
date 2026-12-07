import { expect, test } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import { join } from "node:path";

test("reviewer access, keyboard controls, CSRF and logout", async ({ page, context }) => {
  const password = process.env.MIGRATEFLOW_TEST_REVIEWER_PASSWORD;
  test.skip(!password, "Requires a reviewer-enabled test deployment");
  const errors: string[] = [];
  const screenshots = process.env.MIGRATEFLOW_SCREENSHOTS;
  if (screenshots) await mkdir(screenshots, { recursive: true });
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/reports");
  await expect(page).toHaveURL(/\/login$/);
  const username = page.getByRole("textbox", { name: "Username" });
  const pass = page.getByLabel("Password", { exact: true });
  for (const width of [1440, 820, 390]) {
    await page.setViewportSize({ width, height: 900 });
    await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Sign in" })).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    if (screenshots) await page.screenshot({ path: join(screenshots, `login-${width}.png`) });
  }
  await page.keyboard.press("Tab");
  await expect(username).toBeFocused();
  await username.fill("reviewer");
  await page.keyboard.press("Tab");
  await expect(pass).toBeFocused();
  await pass.fill("wrong password");
  await page.getByRole("button", { name: "Show password" }).click();
  await expect(pass).toHaveAttribute("type", "text");
  await page.getByRole("button", { name: "Hide password" }).click();
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "Invalid username or password." })).toBeVisible();
  await pass.fill(password!);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Patient Data Migration" })).toBeVisible({ timeout: 45_000 });
  const cookie = (await context.cookies()).find(({ name }) => name === "migrateflow_reviewer");
  expect(cookie).toMatchObject({ httpOnly: true, sameSite: "Lax", secure: page.url().startsWith("https:") });
  const blocked = await page.request.post("/api/reviewer/auth/logout", {
    headers: { Origin: "https://unapproved.invalid" },
  });
  expect(blocked.status()).toBe(403);
  await expect(page.getByText("Console API reachable")).toBeVisible();
  for (const width of [390, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    if (screenshots) await page.screenshot({ path: join(screenshots, `reviewer-dashboard-${width}.png`) });
  }
  await page.getByLabel("Reviewer account").click();
  await expect(page.getByText("reviewer", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/login$/);
  expect(await page.evaluate(() => sessionStorage.getItem("shc-session"))).toBeNull();
  const protectedData = await page.request.get("/api/reviewer/migrations");
  expect(protectedData.status()).toBe(401);
  expect(protectedData.headers()["cache-control"]).toContain("no-store");
  const origin = new URL(page.url()).origin;
  await context.addCookies([{ name: "migrateflow_reviewer", value: "A".repeat(43), url: origin }]);
  await page.goto("/reports");
  await expect(page).toHaveURL(/\/login\?expired=1$/);
  await expect(page.getByRole("status")).toContainText("Your session expired");
  expect(errors).toEqual([]);
});

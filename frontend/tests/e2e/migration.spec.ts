import { expect, test } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import { readFileSync } from "node:fs";
import { join } from "node:path";

test.beforeEach(async ({ page }) => {
  const password = process.env.MIGRATEFLOW_TEST_REVIEWER_PASSWORD;
  if (!password) return;
  await page.goto("/login");
  await page.getByRole("textbox", { name: "Username" }).fill("reviewer");
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Patient Data Migration" })).toBeVisible({ timeout: 45_000 });
});

async function capture(page: import("@playwright/test").Page, name: string) {
  const directory = process.env.MIGRATEFLOW_SCREENSHOTS;
  if (!directory) return;
  await mkdir(directory, { recursive: true });
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: join(directory, `${name}.png`), fullPage: true });
}

async function configure(page: import("@playwright/test").Page) {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Patient Data Migration" })).toBeVisible();
  await expect(page.getByText("Console API reachable")).toBeVisible();
  await expect(page).toHaveTitle("MigrateFlow | Migration Console");
  await page.getByRole("button", { name: "Use sample dataset" }).first().click();
  await expect(page.getByRole("heading", { name: "Validation findings" })).toBeVisible();
  await expect(page.getByText("Malformed CSV recovery", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Review records" }).click();
  await expect(page.getByRole("button", { name: "P-1002" })).toBeVisible();
  await page.getByRole("button", { name: "Configure migration" }).click();
}

test("real sample data can be validated, ingested and exported", async ({ page }) => {
  await configure(page);
  await page.getByRole("button", { name: "Start migration" }).click();
  await expect(page.getByRole("heading", { name: "Migration summary" })).toBeVisible();
  await expect(page.getByText("The API acknowledged all submitted records.")).toBeVisible();
  const normalized = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download normalized CSV" }).click();
  const csv = await normalized;
  expect(csv.suggestedFilename()).toBe("normalized_patients.csv");
  expect(readFileSync(await csv.path(), "utf8").trimEnd().split(/\r?\n/)).toHaveLength(8);
  await capture(page, "06-migration-results");
  for (const name of ["normalized_records.json", "failed_records.json", "migration_report.json"]) {
    const download = page.waitForEvent("download");
    await page.getByRole("button", { name }).click();
    expect((await download).suggestedFilename()).toBe(name);
  }
  await page.getByRole("link", { name: "Data quality" }).click();
  await expect(page.getByRole("heading", { name: "Duplicate resolution" })).toBeVisible();
});

test("navigation, validation review, and partial success", async ({ page }) => {
  await page.goto("/migrations?job=expired-test-job");
  await expect(page.getByText("This migration is unavailable or has expired.", { exact: false })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Import source data" })).toBeVisible();
  await page.goto("/");
  await expect(page.getByText("Console API reachable")).toBeVisible();
  await expect(page.getByText("Pending", { exact: true })).toHaveCount(4);
  await page.getByRole("link", { name: "Reports" }).click();
  await expect(page.getByRole("link", { name: "Start migration" })).toBeVisible();
  await page.getByRole("link", { name: "Overview" }).click();
  await capture(page, "01-overview");
  await page.getByRole("link", { name: "New migration" }).click();
  await expect(page.getByRole("heading", { name: "Import source data" })).toBeVisible();
  await capture(page, "02-new-migration");
  const sample = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download raw sample CSV" }).click();
  const downloaded = await sample;
  expect(downloaded.suggestedFilename()).toBe("patients.csv");
  expect(readFileSync(await downloaded.path()).equals(readFileSync("../data/input/patients.csv"))).toBe(true);
  await page.getByRole("button", { name: "Use sample dataset" }).click();
  await page.getByRole("button", { name: "Review records" }).click();
  await page.getByRole("button", { name: "Original" }).click();
  await page.getByRole("button", { name: "Next page" }).first().click();
  await expect(page.getByText("Page 2 of 2")).toBeVisible();
  await page.getByRole("button", { name: "Previous page" }).first().click();
  await page.getByRole("button", { name: "Normalized", exact: true }).click();
  await page.getByRole("button", { name: "Account balance" }).click();
  await expect(page.getByRole("row").nth(1)).toContainText("P-1004");
  await page.getByRole("button", { name: "P-1002" }).click();
  await expect(page.getByRole("region", { name: "Record details" })).toBeVisible();
  await page.getByRole("button", { name: "Close" }).click();
  await capture(page, "03-normalized-records");
  await page.getByRole("link", { name: "Patient records" }).click();
  await page.getByLabel("Filter validation status").selectOption("invalid");
  await expect(page.getByText("No matching records.")).toBeVisible();
  await page.getByLabel("Filter validation status").selectOption("valid");
  await page.getByRole("textbox", { name: "Search records" }).fill("P-1007");
  await expect(page.getByRole("button", { name: "P-1007" })).toBeVisible();
  await expect(page.getByRole("button", { name: "P-1001" })).toHaveCount(0);
  await page.getByRole("link", { name: "Data quality" }).click();
  await expect(page.getByRole("heading", { name: "Duplicate resolution" })).toBeVisible();
  await expect(page.getByText("Malformed CSV recovery", { exact: true }).first()).toBeVisible();
  await capture(page, "04-data-quality");
  await page.getByRole("link", { name: "Documentation" }).click();
  await expect(page.getByRole("link", { name: "Open Swagger API" })).toBeVisible();
  await page.getByRole("link", { name: "Overview" }).click();
  await page.getByRole("link", { name: "patients.csv" }).click();
  await page.getByRole("button", { name: "Review records" }).click();
  await page.getByRole("button", { name: "Configure migration" }).click();
  await page.getByLabel("Mock scenario").selectOption("partial");
  await page.getByRole("button", { name: "Start migration" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "at least two batches" })).toBeVisible();
  await page.getByRole("button", { name: "Dismiss" }).click();
  await page.getByLabel("Batch size").fill("4");
  await page.getByRole("button", { name: "Start migration" }).click();
  await expect(page.getByRole("heading", { name: "Migration summary" })).toBeVisible();
  await expect(page.getByText("Partially completed", { exact: true }).first()).toBeVisible();
  await page.getByRole("link", { name: "Reports" }).click();
  await expect(page.getByRole("cell", { name: "400", exact: true }).first()).toBeVisible();
});

test("retrying migration shows execution and real HTTP events", async ({ page }) => {
  await configure(page);
  await page.getByLabel("Mock scenario").selectOption("rate_limit");
  await page.getByLabel("Batch size").fill("2");
  await page.getByRole("button", { name: "Start migration" }).click();
  await expect(page.getByRole("heading", { name: "Execution in progress" })).toBeVisible();
  await expect(page.getByText("HTTP 429", { exact: true })).toBeVisible();
  await capture(page, "05-migration-execution");
  await expect(page.getByRole("heading", { name: "Migration summary" })).toBeVisible();
  await expect(page.getByRole("cell", { name: "429 → 200", exact: true }).first()).toBeVisible();
});

test("mock 400 renders actual rejected records", async ({ page }) => {
  await configure(page);
  await page.getByLabel("Mock scenario").selectOption("rejection");
  await page.getByRole("button", { name: "Start migration" }).click();
  await expect(page.getByRole("heading", { name: "Failed and unresolved records" })).toBeVisible();
  await expect(page.getByRole("cell", { name: "400", exact: true }).first()).toBeVisible();
  await expect(page.getByText("API rejected the batch", { exact: false }).first()).toBeVisible();
});

test("hosted demo supports HTTP 503 recovery and retry exhaustion", async ({ page }) => {
  test.skip(!process.env.MIGRATEFLOW_BASE_URL, "Requires the hosted simulator");
  for (const scenario of ["unavailable", "exhaustion"]) {
    await configure(page);
    await page.getByLabel("Mock scenario").selectOption(scenario);
    await page.getByRole("button", { name: "Start migration" }).click();
    const outcome = scenario === "unavailable" ? "503 → 200" : /^503 → 503/;
    await expect(page.getByRole("cell", { name: outcome }).first()).toBeVisible({ timeout: 20000 });
  }
});

test("hosted console renders at desktop, tablet, and mobile widths", async ({ page }) => {
  test.skip(!process.env.MIGRATEFLOW_BASE_URL, "Requires the hosted simulator");
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  for (const width of [1440, 820, 390]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Patient Data Migration" })).toBeVisible();
    await expect(page.getByText("Console API reachable")).toBeVisible();
    await expect(page.getByRole("button", { name: "Use sample dataset" }).first()).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    await capture(page, `hosted-overview-${width}`);
  }
  expect(errors).toEqual([]);
});

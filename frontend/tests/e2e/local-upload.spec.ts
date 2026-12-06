import { expect, test } from "@playwright/test";
import { readFileSync } from "node:fs";
import { join } from "node:path";

test("local mode accepts picked and dragged CSV files on mobile", async ({ page }) => {
  test.skip(process.env.MIGRATEFLOW_LOCAL_UPLOAD !== "1", "Requires backend local-upload mode");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/migrations");
  await expect(page.getByText("Drop a CSV here", { exact: false })).toBeVisible();
  await page.getByRole("button", { name: "Toggle navigation" }).click();
  await expect(page.getByRole("link", { name: "Overview" })).toBeVisible();
  await page.getByRole("button", { name: "Toggle navigation" }).click();
  const file = page.locator("input[type=file]");
  await file.setInputFiles({ name: "bad.txt", mimeType: "text/plain", buffer: Buffer.from("bad") });
  await expect(page.getByText("Choose a file with a .csv extension.")).toBeVisible();
  await file.setInputFiles({ name: "empty.csv", mimeType: "text/csv", buffer: Buffer.alloc(0) });
  await expect(page.getByText("The CSV file is empty.")).toBeVisible();
  await file.setInputFiles("../data/input/patients.csv");
  await expect(page.getByRole("heading", { name: "Import source data" })).toBeVisible();
  await page.getByRole("button", { name: "Remove" }).click();
  await expect(page.getByRole("button", { name: "Import and validate" })).toBeDisabled();
  await file.setInputFiles({
    name: "patients (1).csv", mimeType: "text/csv", buffer: readFileSync("../data/input/patients.csv"),
  });
  await page.getByRole("button", { name: "Import and validate" }).click();
  await expect(page.getByRole("heading", { name: "Validation findings" })).toBeVisible();
  await expect(page.getByText("patients (1).csv", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Review records" }).click();
  const pendingExport = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download normalized CSV" }).click();
  const exported = await pendingExport;
  expect(exported.suggestedFilename()).toBe("normalized_patients.csv");
  const previewBytes = readFileSync(await exported.path());
  expect(previewBytes.toString("utf8").trimEnd().split(/\r?\n/)).toHaveLength(8);
  await page.getByRole("button", { name: "Configure migration" }).click();
  await page.getByLabel("Dry run").check();
  await page.getByRole("button", { name: "Run dry run" }).click();
  await expect(page.getByText("Dry run validated the data without sending records.")).toBeVisible();
  await page.getByRole("button", { name: "Toggle navigation" }).click();
  await page.getByRole("link", { name: "Patient records" }).click();
  const recordsExport = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download normalized CSV" }).click();
  const recordsFile = await recordsExport;
  expect(readFileSync(await recordsFile.path()).equals(previewBytes)).toBe(true);
  const scroll = page.getByRole("region", { name: "Patient records table" });
  await expect(scroll).toBeVisible();
  expect(await scroll.evaluate((element) => {
    element.scrollLeft = element.scrollWidth;
    return element.scrollLeft;
  })).toBeGreaterThan(0);
  await expect(scroll.getByRole("columnheader", { name: "Validation status" })).toBeInViewport();
  await page.getByRole("link", { name: "New migration" }).click();
  const drop = page.getByRole("region", { name: "Upload CSV file" });
  await expect(drop.getByText("Drop a CSV here", { exact: false })).toBeVisible();
  const bytes = [...readFileSync("../data/input/patients.csv")];
  const data = await page.evaluateHandle((input) => {
    const transfer = new DataTransfer();
    transfer.items.add(new File([new Uint8Array(input)], "dragged.csv", { type: "text/csv" }));
    return transfer;
  }, bytes);
  await drop.dispatchEvent("dragover", { dataTransfer: data });
  await expect(drop).toHaveClass(/dragging/);
  await drop.dispatchEvent("drop", { dataTransfer: data });
  await expect(page.getByText("dragged.csv", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Import and validate" }).click();
  await expect(page.getByRole("heading", { name: "Validation findings" })).toBeVisible();
});

test("custom synthetic CSV reports its own counts and migrates valid rows", async ({ page }) => {
  test.skip(process.env.MIGRATEFLOW_LOCAL_UPLOAD !== "1", "Requires local uploads with mock ingestion");
  const original = readFileSync("../data/input/patients.csv", "utf8").trimEnd();
  const extra = [
    "TEST-8,Older,Fixture,1990-01-01,,,10,2026-09-01T00:00:00Z",
    "TEST-8,Newer,Fixture,01/02/1990,,,20,2026-10-01T00:00:00Z",
    "TEST-9,Invalid,Date,02/31/1990,,,15,2026-10-01T00:00:00Z",
    "TEST-10,Invalid,Balance,1990-02-01,,,bad,2026-10-01T00:00:00Z",
  ];
  await page.goto("/migrations");
  const file = page.locator("input[type=file]");
  await expect(file).toBeEnabled();
  await file.setInputFiles({
    name: "synthetic-custom.csv", mimeType: "text/csv", buffer: Buffer.from([original, ...extra].join("\n")),
  });
  await expect(page.getByText("synthetic-custom.csv", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Import and validate" }).click();
  await expect(page.getByRole("heading", { name: "Validation findings" })).toBeVisible();
  await page.getByRole("button", { name: "Review records" }).click();
  await page.getByRole("button", { name: "Configure migration" }).click();
  await page.getByRole("button", { name: "Start migration" }).click();
  await expect(page.getByRole("heading", { name: "Migration summary" })).toBeVisible();
  for (const [label, count] of [["Source", "13"], ["Normalized", "8"], ["Duplicates", "3"],
    ["Validation failures", "2"], ["Accepted", "8"]]) {
    await expect(page.locator(".report-stats div").filter({
      has: page.getByText(label, { exact: true }),
    }).locator("dd")).toHaveText(count);
  }
  await expect(page.getByRole("cell", { name: "TEST-9", exact: true })).toBeVisible();
  await expect(page.getByRole("cell", { name: "TEST-10", exact: true })).toBeVisible();
  const pendingCsv = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download normalized CSV" }).click();
  const csv = await pendingCsv;
  expect(csv.suggestedFilename()).toBe("normalized_patients.csv");
  const rows = readFileSync(await csv.path(), "utf8").trimEnd().split(/\r?\n/);
  expect(rows).toHaveLength(9);
  expect(rows.find((row) => row.startsWith("TEST-8,"))).toContain("TEST-8,Newer,Fixture,1990-01-02");
  if (process.env.MIGRATEFLOW_SCREENSHOTS) {
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({
      path: join(process.env.MIGRATEFLOW_SCREENSHOTS, "08-custom-results.png"), fullPage: true,
    });
  }
});

import { execFileSync } from "node:child_process";
import { randomUUID } from "node:crypto";

import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

// These tests share one API with each other, so each uses a name of its own.
const uniqueName = () => `trial-${randomUUID().slice(0, 8)}.csv`;

/** 120 rows whose statistics are easy to work out: score runs from 1 to 118 with two missing. */
const rows = Array.from({ length: 120 }, (_, i) => {
  const id = String(i + 1).padStart(4, "0");
  const score = i < 118 ? String(i + 1) : i === 118 ? "NA" : "";
  return `${id},${score},${i % 3 === 0 ? "control" : "treated"},2026-01-${String((i % 28) + 1).padStart(2, "0")}`;
});
const TRIAL = ["id,score,arm,visit", ...rows].join("\n");

async function upload(page: Page, content: string | Buffer, name = uniqueName()) {
  await page.goto("/datasets");
  await expect(page.getByText(/Up to 50 MB/)).toBeVisible();
  const buffer = Buffer.from(content as string);
  await page.getByLabel("Dataset file").setInputFiles({ name, mimeType: "text/csv", buffer });
  return name;
}

async function expectAccessible(page: Page) {
  // Colours are measured only after the fade-in has finished.
  await page.evaluate(() => Promise.all(document.getAnimations().map((a) => a.finished)));
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBe(0);
  const { violations } = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  expect(violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.html).join(" | ")}`)).toEqual([]);
}

test("a dataset can be uploaded, explored and deleted", async ({ page }) => {
  const name = await upload(page, TRIAL);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(name);
  await expect(page.getByText("Things to check (1)")).toBeVisible();

  await expect(page.getByRole("row", { name: /^1 0001 1 control/ })).toBeVisible();
  await page.getByRole("button", { name: "Last rows" }).click();
  await expect(page.getByText("Rows 101–120 of 120")).toBeVisible();
  await expect(page.getByRole("cell", { name: "NA (missing)" })).toBeVisible();
  await page.getByLabel("Rows per page").selectOption("500");
  await expect(page.getByText("Rows 1–120 of 120")).toBeVisible();

  await page.getByRole("link", { name: "Columns" }).click();
  const score = page.getByRole("region", { name: "Column score" });
  const statistic = (label: string) =>
    score.getByText(label, { exact: true }).locator("xpath=self::dt/following-sibling::dd");
  await expect(statistic("Mean")).toHaveText("59.5");
  await expect(statistic("Median")).toHaveText("59.5");
  await expect(statistic("First quartile")).toHaveText("30.25");
  await expect(statistic("Missing")).toHaveText("2 (1.7%)");
  await expect(page.getByRole("region", { name: "Column arm" }).getByRole("listitem")).toHaveText([
    /treated\s*80 \(66.7%\)/,
    /control\s*40 \(33.3%\)/,
  ]);

  // The address keeps the view, and the data is still there after a reload.
  await page.reload();
  await expect(statistic("Maximum")).toHaveText("118");

  await page.goto("/datasets");
  await page.getByRole("link", { name }).click();
  await page.getByRole("button", { name: "Delete" }).click();
  await page.getByRole("button", { name: "Delete dataset" }).click();
  await expect(page.getByText(`${name} and its files were deleted.`)).toBeVisible();
  await expect(page.getByRole("link", { name })).toHaveCount(0);
});

test("a malformed file is explained and not stored", async ({ page }) => {
  const name = await upload(page, "a,b\n1,2\n3\n4,5,6\n");
  await expect(page.getByText(`${name} was not uploaded`)).toBeVisible();
  await expect(page.getByText("Expected 2 values but found 1.")).toBeVisible();
  await expect(page.getByText("Expected 2 values but found 3.")).toBeVisible();
  await expectAccessible(page);
  await page.reload();
  await expect(page.getByText(/Up to 50 MB/)).toBeVisible();
  await expect(page.getByRole("link", { name })).toHaveCount(0);
});

test("an encoding can be chosen when it is not certain", async ({ page }) => {
  await upload(page, Buffer.from("city,n\nMálaga,1\nCádiz,2\n", "latin1"));
  await page.getByLabel("Text encoding").selectOption("windows-1252");
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.getByRole("cell", { name: "Málaga" })).toBeVisible();
});

/** Saves a workbook with the Python environment that also runs the API. */
const workbook = execFileSync(
  "python",
  [
    "-c",
    `
import datetime, io, sys
from openpyxl import Workbook
book = Workbook()
sheet = book.active
sheet.title = "Trial"
sheet.append(["id", "site", "visit", "dose", "score"])
for i in range(1, 121):
    day = datetime.date(2026, 1, 1) + datetime.timedelta(days=i)
    sheet.append([f"{i:04}", "north" if i % 4 == 1 else None, day, i * 0.29, i])
for i in range(1, 121, 4):
    sheet.merge_cells(start_row=i + 1, end_row=i + 4, start_column=2, end_column=2)
totals = book.create_sheet("Totals")
totals.append(["name", "total"])
totals.append(["score", "=SUM(Trial!E2:E121)"])
# Not straight to the output: on Windows, the positions in the archive would be wrong.
file = io.BytesIO()
book.save(file)
sys.stdout.buffer.write(file.getvalue())
`,
  ],
  { maxBuffer: 1e7 },
);

test("a worksheet can be chosen, explored and deleted", async ({ page }) => {
  const name = await upload(page, workbook, uniqueName().replace(".csv", ".xlsx"));
  await expect(page.getByRole("group", { name: "Choose a worksheet" })).toBeVisible();
  await expectAccessible(page);

  // The second worksheet cannot be loaded, which leads back to the choice.
  await page.getByRole("radio", { name: "Totals" }).check();
  await page.getByRole("button", { name: "Load worksheet" }).click();
  await expect(page.getByText("cell B2")).toBeVisible();
  await expect(page.getByText(/This formula has no saved result/)).toBeVisible();
  await expectAccessible(page);
  await page.getByRole("button", { name: "Choose another worksheet" }).click();
  await page.getByRole("radio", { name: "Totals" }).focus();
  await page.keyboard.press("ArrowUp");
  await expect(page.getByRole("radio", { name: "Trial" })).toBeChecked();
  await page.keyboard.press("Enter");

  await expect(page.getByRole("heading", { level: 1 })).toHaveText(name);
  await expect(page.getByText(/Merged cells keep a value only in their first cell/)).toBeVisible();
  await expect(page.getByRole("row", { name: /^1 0001 north 2026-01-02 0.29 1$/ })).toBeVisible();
  await expect(page.getByRole("row", { name: /^2 0002 blank/ })).toBeVisible();
  await page.getByText("File details").click();
  await expect(page.getByText("Trial (number 1)")).toBeVisible();
  await expectAccessible(page);

  await page.getByRole("link", { name: "Columns" }).click();
  const score = page.getByRole("region", { name: "Column score" });
  await expect(score.getByText("60.5").first()).toBeVisible();
  const visit = page.getByRole("region", { name: "Column visit" });
  await expect(visit.getByText("2026-05-01")).toBeVisible();

  await page.getByRole("button", { name: "Delete" }).click();
  await page.getByRole("button", { name: "Delete dataset" }).click();
  await expect(page.getByText(`${name} and its files were deleted.`)).toBeVisible();
});

test("a file that only claims to be a workbook is explained", async ({ page }) => {
  const name = await upload(page, TRIAL, uniqueName().replace(".csv", ".xlsx"));
  await expect(page.getByText(`${name} was not uploaded`)).toBeVisible();
  await expect(page.getByText(/not an Excel workbook/)).toBeVisible();
});

test("a file can be dropped on the page", async ({ page }) => {
  const name = uniqueName();
  await page.goto("/datasets");
  const target = page.getByText("Drop a file here, or choose one");
  await expect(target).toBeVisible();
  const dataTransfer = await page.evaluateHandle((fileName) => {
    const transfer = new DataTransfer();
    transfer.items.add(new File(["a,b\n1,2\n"], fileName));
    return transfer;
  }, name);
  await target.dispatchEvent("drop", { dataTransfer });
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(name);
});

test("a dataset can be opened and deleted with the keyboard", async ({ page }) => {
  const name = await upload(page, TRIAL);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(name);
  await page.goto("/datasets");
  await page.getByRole("link", { name }).focus();
  await page.keyboard.press("Enter");
  const table = page.getByRole("region", { name: "Rows of the dataset" });
  await table.focus();
  await page.keyboard.press("End");
  await expect.poll(() => table.evaluate((element) => element.scrollTop)).toBeGreaterThan(0);
  await page.getByRole("button", { name: "Delete" }).focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("button", { name: "Cancel" })).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("button", { name: "Delete" })).toBeFocused();
});

for (const view of ["preview", "columns", "missing"]) {
  test(`the ${view} view fits the screen and has no accessibility violations`, async ({ page }) => {
    const header = Array.from({ length: 40 }, (_, i) => `a rather long column name ${i}`).join(",");
    const cells = Array.from({ length: 40 }, (_, i) => (i % 5 === 0 ? "" : `${i}.5`)).join(",");
    await upload(page, `${header}\n${`${cells}\n`.repeat(30)}`);
    await expect(page.getByText("Rows per page")).toBeVisible();
    await page.goto(`${page.url()}?view=${view}`);
    await expect(page.getByRole("region").last()).toBeVisible();
    await page.waitForLoadState("networkidle");
    await expectAccessible(page);
  });
}

test("the dialog and the list have no accessibility violations", async ({ page }) => {
  const name = await upload(page, TRIAL);
  await page.getByRole("button", { name: "Delete" }).click();
  await expect(page.getByRole("alertdialog")).toBeVisible();
  await expectAccessible(page);
  await page.goto("/datasets");
  // Every screen size shows the format, rows, upload date and status.
  const row = page.getByRole("row").filter({ hasText: name });
  for (const text of ["CSV", "120", String(new Date().getFullYear()), "Ready"]) {
    await expect(row).toContainText(text, { useInnerText: true });
  }
  await expectAccessible(page);
});

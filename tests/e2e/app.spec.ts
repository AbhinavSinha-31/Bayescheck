import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

const pages = [
  ["Overview", "/", "Statistical Workspace"],
  ["Dataset Explorer", "/datasets", "Dataset Explorer"],
  ["Statistical Analysis", "/analysis", "Statistical Analysis"],
  ["Assumption Checks", "/assumptions", "Assumption Checks"],
  ["Test Recommendation", "/recommendations", "Test Recommendation"],
  ["Diagnostics", "/diagnostics", "Diagnostics"],
  ["Reports", "/reports", "Reports"],
  ["Documentation", "/documentation", "Documentation"],
  ["Settings", "/settings", "Settings"],
] as const;

async function openNavigation(page: Page) {
  const menu = page.getByRole("button", { name: "Open navigation" });
  if (await menu.isVisible()) await menu.click();
  return page.getByRole("navigation", { name: "Main" });
}

/** The page fits the screen and has no accessibility violations. */
async function expectNoProblems(page: Page) {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBe(0);
  const { violations } = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  expect(violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.html).join(" | ")}`)).toEqual([]);
}

test("every navigation link opens its page", async ({ page }) => {
  await page.goto("/");
  for (const [label, path, heading] of pages) {
    const nav = await openNavigation(page);
    await nav.getByRole("link", { name: label }).click();
    await expect(page).toHaveURL(path);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(heading);
  }
});

test("navigation labels are not cut off", async ({ page }) => {
  await page.goto("/");
  const nav = await openNavigation(page);
  await expect(nav.getByText("Phase 3")).toBeVisible();
  const clipped = await nav
    .locator("a > span")
    .evaluateAll((spans) => spans.filter((s) => s.scrollWidth > s.clientWidth).map((s) => s.textContent));
  expect(clipped).toEqual([]);
});

test("shows live state from the real API", async ({ page, request }) => {
  const info = await (await request.get("/api/v1/system/info")).json();
  await page.goto("/settings");
  for (const [name, version] of Object.entries<string>(info.packages)) {
    await expect(page.getByText(name, { exact: true }).locator("xpath=following-sibling::dd")).toHaveText(version);
  }
  await page.goto("/");
  await expect(page.getByText("No datasets yet.")).toBeVisible();
  await openNavigation(page);
  await expect(page.getByText("Connected", { exact: true }).filter({ visible: true })).toBeVisible();
});

test("reports an outage and recovers", async ({ page }) => {
  await page.route("**/api/v1/**", (route) => route.abort());
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Check again" })).toBeVisible();
  await expect(page.getByText("Current dataset")).toBeHidden();
  await page.unroute("**/api/v1/**");
  await page.getByRole("button", { name: "Check again" }).click();
  await expect(page.getByText("Current dataset")).toBeVisible();
});

for (const [path, text] of [
  ["/", "Not available in this demo"],
  ["/datasets", "Datasets are not available in this demo"],
  ["/documentation", "Not available in this demo"],
  ["/settings", "Not available in this demo"],
] as const) {
  test(`${path} explains itself on a site without an API`, async ({ page }) => {
    // What Netlify answers when no API is connected.
    await page.route("**/api/v1/**", (route) =>
      route.fulfill({ contentType: "text/html; charset=UTF-8", body: "<!doctype html>" }),
    );
    await page.goto(path);
    await expect(page.getByText(text)).toBeVisible();
    await expect(page.getByText("This public demo has no backend connected.")).toBeVisible();
    await expect(page.locator("input[type=file]")).toHaveCount(0);
    await expectNoProblems(page);
  });
}

test("preferences survive a reload", async ({ page }) => {
  await page.goto("/settings");
  await page.getByLabel("Time zone").selectOption("utc");
  await page.getByRole("button", { name: "Save preferences" }).click();
  await expect(page.getByText("Preferences saved.")).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Time zone")).toHaveValue("utc");
});

for (const [label, path, heading] of pages) {
  test(`${label} fits the screen and has no accessibility violations`, async ({ page }) => {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(heading);
    await page.waitForLoadState("networkidle");
    await expectNoProblems(page);
  });
}

import { expect, test, type Page } from "@playwright/test";

const shots = "../docs/screenshots";

async function signUp(page: Page) {
  await page.goto("/register");
  await page.getByLabel("Full name").fill("Demo User");
  await page.getByLabel("Email").fill(`d-${Date.now()}-${Math.random()}@example.com`);
  await page.getByLabel("Password").fill("Str0ngPassw0rd");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { name: "Welcome, Demo User" })).toBeVisible();
}

test("demo data: overview, filters, Arabic", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.setViewportSize({ width: 1280, height: 900 });
  await signUp(page);
  await page.getByRole("link", { name: "Go to datasets" }).click();
  await page.getByRole("button", { name: "Load demo data" }).click();
  await expect(page.getByTestId("kpi-revenue")).toContainText("SAR");
  await expect(page.locator(".js-plotly-plot .scatterlayer .trace")).toHaveCount(3);
  await page.screenshot({ path: `${shots}/overview.png`, fullPage: true });

  await page.getByRole("link", { name: "See full analytics" }).click();
  const revenue = page.getByTestId("kpi-revenue");
  await expect(revenue).toContainText("vs");
  const before = (await revenue.textContent())!;
  await page.screenshot({ path: `${shots}/analytics.png`, fullPage: true });

  await page.getByRole("combobox", { name: "Region" }).selectOption("Jeddah");
  await expect(revenue).not.toHaveText(before);
  await expect(page.getByRole("rowheader")).toHaveText(["Jeddah"]);
  await page.getByRole("button", { name: "Product", exact: true }).click();
  await expect(page.getByRole("rowheader", { name: "Laptop" })).toBeVisible();
  await page.getByLabel("Period").selectOption("allTime");
  await expect(page.getByText("not enough earlier data")).toBeVisible();
  await page.getByRole("button", { name: "Reset filters" }).click();
  await expect(revenue).toHaveText(before);

  await page.getByRole("button", { name: "العربية" }).click();
  await page.getByRole("button", { name: "الوضع الداكن" }).click();
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.getByRole("heading", { name: "تحليلات الأعمال" })).toBeVisible();
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBe(0);
  await page.waitForTimeout(500);
  await page.screenshot({ path: `${shots}/analytics-ar-mobile.png`, fullPage: true, animations: "disabled" });
  expect(errors).toEqual([]);
});

test("own file: upload, map, clean, delete", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  await signUp(page);
  await page.getByRole("link", { name: "Datasets", exact: true }).click();
  const input = page.locator('input[type="file"]');

  await input.setInputFiles({ name: "notes.txt", mimeType: "text/plain", buffer: Buffer.from("hi") });
  await expect(page.getByRole("alert")).toHaveText("Only CSV and .xlsx files are supported.");

  const csv =
    "Ref,Day,Takings,Town\nA,2025-01-05,100,Abha\nB,2025-01-20,250,Taif\nB,2025-01-20,250,Taif\nC,2025-02-03,,Taif\n";
  await input.setInputFiles({ name: "shop.csv", mimeType: "text/csv", buffer: Buffer.from(csv) });
  await expect(page.getByTestId("duplicateRows")).toHaveText("1");
  await page.getByLabel("Remove duplicate rows").check();
  await page.getByRole("button", { name: "Apply" }).click();
  await expect(page.getByTestId("rowsAfter")).toHaveText("3");

  // "Takings" and "Town" are not known words, so the user maps them.
  await page.getByLabel("Revenue").selectOption("Takings");
  await page.getByLabel("Region").selectOption("Town");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByText("Saved")).toBeVisible();

  await page.getByRole("link", { name: "Business analytics" }).click();
  await expect(page.getByTestId("kpi-revenue")).toContainText("350");
  await expect(page.getByTestId("kpi-profit")).toHaveCount(0); // no expenses, so no profit

  await page.getByRole("link", { name: "Datasets", exact: true }).click();
  page.on("dialog", (d) => d.accept());
  await page.getByRole("button", { name: "Delete: shop.csv" }).click();
  await expect(page.getByText("shop.csv")).toHaveCount(0);

  await page.getByRole("button", { name: "Load demo data" }).click();
  await expect(page.getByTestId("kpi-revenue")).toBeVisible();
  await page.getByRole("link", { name: "Data quality" }).click();
  await expect(page.getByRole("heading", { name: "Correlation" })).toBeVisible();
  await page.screenshot({ path: `${shots}/quality.png`, fullPage: true });
});

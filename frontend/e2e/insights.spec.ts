import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";

const shots = "../docs/screenshots";

test("anomalies, forecast, recommendations, assistant, reports, keys", async ({ page }) => {
  test.setTimeout(90_000);
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto("/register");
  await page.getByLabel("Full name").fill("Demo User");
  await page.getByLabel("Email").fill(`i-${Date.now()}@example.com`);
  await page.getByLabel("Password").fill("Str0ngPassw0rd");
  await page.getByRole("button", { name: "Create account" }).click();
  await page.getByRole("link", { name: "Go to datasets" }).click();
  await page.getByRole("button", { name: "Load demo data" }).click();
  await expect(page.getByTestId("kpi-revenue")).toBeVisible();
  const open = (name: string) => page.getByRole("link", { name, exact: true }).click();

  await open("Anomaly detection");
  await expect(page.getByRole("heading", { name: "Unusually high costs – Dammam" })).toBeVisible();
  await page.screenshot({ path: `${shots}/anomalies.png` });
  const count = page.getByTestId("anomaly-count");
  const all = await count.textContent();
  await page.getByLabel("Type").selectOption("k_period");
  await expect(count).not.toHaveText(all!);
  await expect(page.getByRole("heading", { name: "Sudden drop in sales volume – Jeddah" })).toBeVisible();

  await open("Forecasting");
  await expect(page.getByTestId("forecastTotal")).toContainText("SAR");
  await expect(page.getByText("(chosen)")).toHaveCount(1);
  await page.getByLabel("Horizon").selectOption("90");
  await expect(page.locator(".js-plotly-plot .scatterlayer .trace")).toHaveCount(5);
  await page.waitForTimeout(500);
  await page.screenshot({ path: `${shots}/forecasting.png`, fullPage: true });

  await open("Recommendations");
  await expect(page.getByRole("heading", { name: "Risks" })).toBeVisible();
  await page.screenshot({ path: `${shots}/recommendations.png` });

  await open("AI assistant");
  await expect(page.getByText("Limited demo mode")).toBeVisible();
  await page.getByRole("button", { name: "Which products are the most profitable?" }).click();
  await expect(page.getByTestId("answer")).toContainText("Oud Perfume");
  await page.getByRole("textbox").fill("لماذا انخفضت الإيرادات هذا الشهر؟");
  await page.getByRole("button", { name: "Send" }).click();
  await expect(page.getByTestId("answer").nth(1)).toContainText("ولا يثبت سببه");
  await page.waitForTimeout(500);
  await page.screenshot({ path: `${shots}/assistant.png`, fullPage: true });

  await open("Reports");
  await page.getByLabel("Report language").selectOption("ar");
  const [pdf] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "Download PDF" }).click(),
  ]);
  expect(pdf.suggestedFilename()).toBe("insightai-report-ar.pdf");
  expect(readFileSync(await pdf.path()).subarray(0, 4).toString()).toBe("%PDF");
  const [csv] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "Download CSV" }).click(),
  ]);
  expect(readFileSync(await csv.path(), "utf8")).toContain("section,date,name,metric,value");
  await page.screenshot({ path: `${shots}/reports.png` });

  await open("Settings");
  await page.getByLabel("Key name").fill("n8n");
  await page.getByRole("button", { name: "Create key" }).click();
  await expect(page.getByTestId("new-key")).toContainText("iai_");

  // Arabic on a phone: nothing may stick out sideways.
  await page.getByRole("button", { name: "العربية" }).first().click();
  await page.setViewportSize({ width: 390, height: 844 });
  for (const name of ["كشف الحالات الشاذة", "التنبؤ", "التوصيات", "المساعد الذكي", "التقارير", "الإعدادات"]) {
    await page.getByRole("button", { name: "فتح القائمة" }).click();
    await page.getByRole("link", { name, exact: true }).click();
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await page.waitForTimeout(700);
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow, name).toBe(0);
    if (name === "التنبؤ") await page.screenshot({ path: `${shots}/forecasting-ar-mobile.png`, fullPage: true });
  }
  expect(errors).toEqual([]);
});

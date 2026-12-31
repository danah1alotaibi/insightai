import { expect, test } from "@playwright/test";

const shots = "../docs/screenshots";

test("register, reload, settings, language, sign out, sign in", async ({ page }) => {
  const email = `e2e-${Date.now()}@example.com`;
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));

  await page.goto("/");
  await page.screenshot({ path: `${shots}/landing.png` });
  await page.getByRole("link", { name: "Create account" }).click();
  await page.getByLabel("Full name").fill("Demo User");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("Str0ngPassw0rd");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { name: "Welcome, Demo User" })).toBeVisible();
  await expect(page.getByText("No datasets yet")).toBeVisible();
  await page.screenshot({ path: `${shots}/overview.png` });

  // The session must survive reloads (cookie + token rotation).
  await page.reload();
  await page.reload();
  await expect(page.getByRole("heading", { name: "Welcome, Demo User" })).toBeVisible();

  await page.getByRole("link", { name: "Settings" }).click();
  await page.getByLabel("Full name").fill("Renamed User");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByRole("status")).toHaveText("Saved");

  await page.getByLabel("Current password").fill("Str0ngPassw0rd");
  await page.getByLabel("New password").fill("An0therPassw0rd");
  await page.getByRole("button", { name: "Change password" }).click();
  await expect(page.getByLabel("New password")).toHaveValue("");

  await page.getByRole("button", { name: "العربية" }).first().click();
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await page.getByRole("button", { name: "الوضع الداكن" }).first().click();
  await page.screenshot({ path: `${shots}/settings-ar-dark.png`, animations: "disabled" });
  await page.getByRole("button", { name: "English" }).first().click();

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/login$/);
  await page.goto("/app/overview");
  await expect(page).toHaveURL(/\/login$/);

  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("wrong-password-1");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("alert")).toHaveText("Email or password is incorrect.");
  await page.getByLabel("Password").fill("An0therPassw0rd");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Welcome, Renamed User" })).toBeVisible();
  expect(errors).toEqual([]);
});

test("mobile menu navigates and two tabs keep the session", async ({ page, context }) => {
  await page.setViewportSize({ width: 390, height: 800 });
  await page.goto("/register");
  await page.getByLabel("Full name").fill("Mobile User");
  await page.getByLabel("Email").fill(`m-${Date.now()}@example.com`);
  await page.getByLabel("Password").fill("Str0ngPassw0rd");
  await page.getByRole("button", { name: "Create account" }).click();
  await page.getByRole("button", { name: "Open menu" }).click();
  await page.getByRole("link", { name: "Forecasting" }).click();
  await expect(page.getByText("This page is planned for phase 3.")).toBeVisible();
  await page.screenshot({ path: `${shots}/mobile.png` });

  const second = await context.newPage();
  await Promise.all([page.reload(), second.goto("/app/overview")]);
  await expect(second.getByRole("heading", { name: "Welcome, Mobile User" })).toBeVisible();
  await expect(page.getByText("This page is planned for phase 3.")).toBeVisible();
});

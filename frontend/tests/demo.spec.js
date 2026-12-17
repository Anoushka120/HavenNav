import { test, expect } from "@playwright/test";
const click = (p, t) => p.getByRole("button", { name: t, exact: true }).click();
const link = (p, t) => p.getByRole("link", { name: t, exact: true }).click();
test("Alex and organizer live walkthrough", async ({
  page: p,
  context,
}, info) => {
  await p.goto("/");
  await p.evaluate(() => document.fonts.ready);
  await p.screenshot({ path: info.outputPath("home.png"), fullPage: true });
  await click(p, "Explore the festival");
  await expect(p.locator("svg.venue [role=button]")).toHaveCount(12);
  await link(p, "Sensory Passport");
  await p.getByLabel(/Noise sensitivity/i).fill("5");
  await click(p, "Save preferences");
  await expect(p.getByText(/Preferences saved/)).toBeVisible();
  await p.reload();
  await expect(p.getByLabel(/Noise sensitivity/i)).toHaveValue("5");
  await link(p, "Navigate");
  await expect(p.locator(".mint p").first()).toContainText("Main Stage");
  await p.screenshot({ path: info.outputPath("map.png"), fullPage: true });
  const o = await context.newPage();
  await o.goto("/organizer");
  await o.getByLabel("Local organizer password").fill(process.env.TEST_SECRET);
  await click(o, "Sign in");
  await click(o, "Scenario Lab");
  await click(o, "Main Stage concert surge");
  await expect(p.locator(".mint p").first()).toContainText("Cocoa Alley");
  await expect(p.getByText(/Conditions changed/)).toBeVisible();
  await click(p, "Reserve this walk");
  await expect(p.getByText(/Walk active/)).toBeVisible();
  await click(p, "Complete");
  await expect(p.getByText(/Walk completed/)).toBeVisible();
  await link(p, "CalmAssist");
  await click(p, "Need quiet space");
  await expect(p.getByRole("button", { name: "Send request" })).toBeDisabled();
  await p.getByRole("checkbox").check();
  await click(p, "Send request");
  await expect(p.getByText(/Need quiet space · pending/)).toBeVisible();
  await click(o, "Assistance (1)");
  await click(o, "Acknowledge");
  await expect(p.getByText(/Need quiet space · acknowledged/)).toBeVisible();
  await click(o, "Resolve");
  await expect(p.getByText(/Need quiet space · resolved/)).toBeVisible();
  await click(o, "Allocation");
  await click(o, "Compare strategies");
  await expect(o.getByText("dynamic", { exact: true }).first()).toBeVisible();
  await click(o, "Analytics");
  await expect(o.getByText("Occupancy (%)")).toBeVisible();
  await link(p, "Quiet spaces");
  await expect(p.getByText("Recommended", { exact: true })).toBeVisible();
  await link(p, "Journey");
  await p.getByText("Add to plan").first().click();
  await expect(p.getByText("Remove from plan")).toBeVisible();
});
test("mobile layout and map", async ({ page: p }, info) => {
  await p.setViewportSize({ width: 375, height: 812 });
  await p.goto("/");
  await p.evaluate(() => document.fonts.ready);
  await p.screenshot({ path: info.outputPath("phone.png") });
  await click(p, "Explore the festival");
  await expect(p.locator("svg.venue")).toBeVisible();
  expect(
    await p.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(375);
  await p.locator("svg.venue [role=button]").first().press("Enter");
  await expect(p.getByLabel("Inspect zone")).toHaveValue("gate");
});
test("service error stays visible", async ({ page: p }) => {
  await p.route("**/auth/login", (r) => r.abort());
  await p.goto("/");
  await click(p, "Explore the festival");
  await expect(p.getByRole("alert")).toBeVisible();
});

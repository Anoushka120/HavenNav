import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test.setTimeout(480000);
const click = (p, name) =>
  p.getByRole("button", { name, exact: true }).first().click();
const view = async (p, key) => {
  await p.evaluate(() => document.fonts.ready);
  for (const width of [1280, 375]) {
    await p.setViewportSize({ width, height: 850 });
    await p.waitForTimeout(200);
    const overflow = await p.evaluate(
      () => document.documentElement.scrollWidth - innerWidth,
    );
    expect.soft(overflow, key + " " + width).toBeLessThanOrEqual(0);
    await p.screenshot({
      path: test.info().outputPath(key + width + ".png"),
      fullPage: true,
    });
  }
  const axe = await new AxeBuilder({ page: p })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  console.log(
    key,
    JSON.stringify(
      axe.violations.map((v) => [v.id, v.nodes.length, v.nodes[0].target]),
    ),
  );
  expect
    .soft(
      axe.violations.map((v) => v.id),
      key + " mobile",
    )
    .toEqual([]);
  await p.setViewportSize({ width: 1280, height: 850 });
  const desktop = await new AxeBuilder({ page: p })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  expect
    .soft(
      desktop.violations.map((v) => v.id),
      key + " desktop",
    )
    .toEqual([]);
};
test("accessibility, layout, controls and service states", async ({
  page: p,
  context,
}) => {
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  await p.emulateMedia({ reducedMotion: "reduce" });
  await p.goto("/");
  await view(p, "home");
  await click(p, "Accessibility settings");
  await p.getByText("Reduce motion").click();
  await p.keyboard.press("Escape");
  await expect(p.locator(".still")).toHaveCount(1);
  await click(p, "Explore the festival");
  await expect(p.locator("svg.venue")).toBeVisible();
  await view(p, "walk");
  await click(p, "Swap locations");
  await expect(p.getByRole("combobox", { name: "Destination" })).toHaveValue(
    "gate",
  );
  await click(p, "Swap locations");
  await expect(p.getByRole("combobox", { name: "Destination" })).toHaveValue(
    "market",
  );
  await p.locator("svg.venue [role=button]").first().press("Space");
  await expect(p.getByLabel("Inspect zone")).toHaveValue("gate");
  await click(p, "Go here");
  await expect(p.getByText("You are already here.")).toBeVisible();
  await p.getByRole("combobox", { name: "Destination" }).selectOption("market");
  await expect(p.locator(".mint")).toContainText("165 m");
  await click(p, "Reserve this walk");
  await click(p, "Cancel");
  await expect(p.getByText(/Walk cancelled/)).toBeVisible();
  for (const [label, key] of [
    ["Sensory Passport", "passport"],
    ["Settings", "settings"],
    ["Quiet spaces", "quiet"],
    ["Journey", "journey"],
    ["CalmAssist", "assist"],
  ]) {
    await p.getByRole("link", { name: label, exact: true }).click();
    await expect(p.locator("main .panel,main .cards").first()).toBeVisible();
    await view(p, key);
    if (key === "settings") {
      await p.getByText("Require wheelchair access").click();
      await p.getByText("High contrast").click();
      await p.getByLabel("Preferred communication").selectOption("Text");
      await click(p, "Save preferences");
      await expect(p.locator(".contrast")).toHaveCount(1);
      await p.reload();
      await expect(p.getByLabel("Preferred communication")).toHaveValue("Text");
    }
    if (key === "journey") {
      await click(p, "Add to plan");
      await click(p, "My plan (1)");
      await click(p, "Remove from plan");
      await expect(
        p.getByText("Add activities from the full schedule."),
      ).toBeVisible();
    }
  }
  for (const card of await p.locator(".cards button").all()) {
    await card.click();
    await expect(
      p.getByRole("button", { name: "Send request" }),
    ).toBeDisabled();
    await click(p, "Hide card");
  }
  await expect(p.getByText("No requests sent.")).toBeVisible();
  const o = await context.newPage();
  o.on("pageerror", (e) => errors.push(e.message));
  await o.goto("/organizer");
  await view(o, "signin");
  await o.getByLabel("Local organizer password").fill(process.env.TEST_SECRET);
  await click(o, "Sign in");
  await expect(o.getByText("Pathway controls")).toBeVisible();
  await view(o, "overview");
  await click(o, "Close");
  await click(o, "Reopen");
  await click(o, "Scenario Lab");
  await view(o, "lab");
  const scenarios = await o.locator(".panel .actions button").allTextContents();
  expect(scenarios.length).toBeGreaterThanOrEqual(15);
  for (const name of scenarios) {
    const result = o.waitForResponse(
      (r) => r.request().method() === "POST" && r.url().includes("/organizer/"),
    );
    await click(o, name);
    const response = await result;
    expect(response.ok(), name).toBeTruthy();
    const state = await response.json();
    expect(Object.keys(state.zones)).toHaveLength(12);
    if (name === "Stale telemetry") {
      await p.getByRole("link", { name: "Quiet spaces" }).click();
      await expect(p.getByText(/No quiet space available/)).toBeVisible();
    }
  }
  await click(o, "Main Stage concert surge");
  await o.getByRole("button", { name: /^Alerts \([1-9]/ }).click();
  await click(o, "Acknowledge");
  await expect(
    o.getByText("acknowledged", { exact: true }).first(),
  ).toBeVisible();
  await view(o, "alerts");
  await click(o, "Resolve");
  await o.getByRole("button", { name: /^Assistance/ }).click();
  await view(o, "assistance");
  await click(o, "Allocation");
  await o.getByRole("spinbutton", { name: "Visitors" }).fill("77");
  await click(o, "Compare strategies");
  await expect(o.getByText(/Last trial · 77/)).toBeVisible();
  await view(o, "allocation");
  await click(o, "Analytics");
  await view(o, "analytics");
  await click(o, "Scenario Lab");
  await click(o, "Complete scenario reset");
  await expect(o.getByText(/Scenario .*Normal festival/)).toBeVisible();
  await click(o, "Sign out");
  await expect(o.getByText("Organizer sign in")).toBeVisible();
  await p.route("**/venue", async (r) => {
    await new Promise((resolve) => setTimeout(resolve, 500));
    await r.abort();
  });
  await p.reload();
  await expect(p.getByText(/Loading festival/)).toBeVisible();
  await expect(p.getByRole("alert")).toContainText("Offline");
  await p.unroute("**/venue");
  await expect(p.getByText("Recommended", { exact: true })).toBeVisible();
  await click(p, "Sign out");
  await expect(
    p.getByRole("button", { name: "Explore the festival" }),
  ).toBeVisible();
  expect(errors).toEqual([]);
});

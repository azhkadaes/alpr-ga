import { test, expect } from "@playwright/test";
import { readFile } from "node:fs/promises";
import path from "node:path";

async function login(page) {
  const accountFile = process.env.ALPR_BROWSER_ACCOUNT_FILE;
  test.skip(!accountFile, "Supply task-private synthetic credentials from an isolated test stack");
  const account = JSON.parse(await readFile(accountFile, "utf8"));
  await page.goto("/");
  await page.getByLabel("Nama pengguna").fill(account.username);
  await page.getByLabel("Kata sandi").fill(account.password);
  await page.getByRole("button", { name: "Masuk", exact: true }).click();
}

test("signed-in monitor distinguishes failed passage from history and fits desktop, tablet and phone", async ({
  page,
}) => {
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await login(page);
  const passage = page.getByRole("region", { name: "Perlintasan saat ini" });
  await expect(passage).toBeVisible();
  await expect(passage).toContainText("Keputusan akses otomatis belum tersedia");
  await expect(
    page.getByText("Bukti hasil sebelumnya; lihat status perlintasan saat ini di atas"),
  ).toBeVisible();
  await expect(passage.getByRole("img")).toBeVisible();
  for (const [name, width, height] of [
    ["desktop", 1440, 1000],
    ["tablet", 768, 1024],
    ["phone", 390, 844],
    ["narrow", 320, 740],
  ]) {
    await page.setViewportSize({ width, height });
    await expect(passage).toBeVisible();
    const overflow = await page.evaluate(() =>
      [...document.querySelectorAll("body *")]
        .filter((element) => {
          const box = element.getBoundingClientRect();
          return box.width && (box.right > innerWidth + 1 || box.left < -1);
        })
        .slice(0, 10)
        .map((element) => ({
          tag: element.tagName,
          text: element.textContent?.slice(0, 60),
          class: element.className,
        })),
    );
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
      JSON.stringify({ width, overflow }),
    ).toBe(true);
    await page.screenshot({
      path: path.resolve(`../../data/integration-verification/monitor-${name}.png`),
      fullPage: true,
    });
  }
  await page.getByRole("button", { name: "Buka navigasi" }).click();
  const navigation = page.getByRole("dialog");
  await expect(navigation).toBeVisible();
  await navigation.getByRole("link", { name: "Monitor Perlintasan", exact: true }).click();
  await expect(navigation).toHaveCount(0);
  await page.setViewportSize({ width: 1440, height: 1000 });
  for (const theme of ["light", "dark"]) {
    const dark = await page.evaluate(() => document.documentElement.classList.contains("dark"));
    if (dark !== (theme === "dark"))
      await page.getByRole("button", { name: /Aktifkan mode/ }).click();
    const contrast = await passage.evaluate((section) => {
      const parse = (color) =>
        color
          .match(/[\d.]+/g)
          .slice(0, 3)
          .map(Number)
          .map((c) => {
            const v = c / 255;
            return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
          });
      const luminance = (color) => {
        const [r, g, b] = parse(color);
        return 0.2126 * r + 0.7152 * g + 0.0722 * b;
      };
      return [...section.querySelectorAll("h2, p")].map((element) => {
        let parent = element;
        while (getComputedStyle(parent).backgroundColor === "rgba(0, 0, 0, 0)")
          parent = parent.parentElement;
        const a = luminance(getComputedStyle(element).color);
        const b = luminance(getComputedStyle(parent).backgroundColor);
        return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
      });
    });
    expect(Math.min(...contrast)).toBeGreaterThanOrEqual(4.5);
    await page.screenshot({
      path: path.resolve(`../../data/integration-verification/monitor-${theme}.png`),
      fullPage: true,
    });
  }
  await page.getByRole("link", { name: "Log Akses", exact: true }).click();
  await expect(page).toHaveURL(/\/access-log$/);
  const accessLog = page.getByRole("table");
  await expect(accessLog).toBeVisible();
  await page.getByRole("combobox", { name: "Keputusan akses" }).click();
  await page.getByRole("option", { name: "Perlu verifikasi manual" }).click();
  const failure = accessLog.getByRole("button", { name: /perlu verifikasi manual$/ }).first();
  await expect(failure).toBeVisible();
  await expect(accessLog.getByRole("button", { name: /(Diterima|Ditolak)$/ })).toHaveCount(0);
  await failure.click();
  const detail = page.getByRole("dialog");
  await expect(detail).toContainText("tangani perlintasan ini secara manual");
  await expect(detail.getByRole("img", { name: /^Snapshot perlintasan #\d+$/ })).toBeVisible();
  // The sheet slides in; capture it once it has stopped moving.
  await detail.evaluate((sheet) => Promise.all(sheet.getAnimations().map((a) => a.finished)));
  await page.screenshot({
    path: path.resolve("../../data/integration-verification/access-log-recognition-failure.png"),
  });
  await page.keyboard.press("Escape");
  await expect(detail).toHaveCount(0);
  await page.getByRole("link", { name: "Whitelist Kendaraan", exact: true }).click();
  await expect(page).toHaveURL(/\/whitelist$/);
  await expect(
    page.getByRole("heading", { name: "Whitelist Kendaraan", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("table").getByText("Synthetic acceptance vehicle", { exact: true }),
  ).toBeVisible();
  expect(errors).toEqual([]);
});

test("monitor, independent section and failed snapshot expose working retry controls", async ({
  page,
}) => {
  let monitorFailed = true;
  let accessLogFailed = true;
  let snapshotFailed = true;
  const unavailable = {
    status: 503,
    contentType: "application/json",
    body: JSON.stringify({
      error: { code: "NETWORK_ERROR", message: "Controlled monitor outage" },
    }),
  };
  await page.route("**/monitor/current", (route) =>
    monitorFailed ? route.fulfill(unavailable) : route.continue(),
  );
  await page.route("**/passages?*", (route) =>
    accessLogFailed ? route.fulfill(unavailable) : route.continue(),
  );
  await page.route("**/snapshots/*", (route) =>
    snapshotFailed
      ? route.fulfill({ status: 503, body: "Controlled image failure" })
      : route.continue(),
  );
  await login(page);
  const alert = page.getByRole("alert").filter({ hasText: "Controlled monitor outage" });
  await expect(alert).toBeVisible();
  monitorFailed = false;
  await alert.getByRole("button", { name: "Coba lagi" }).click();
  const passage = page.getByRole("region", { name: "Perlintasan saat ini" });
  await expect(
    passage.getByText("Snapshot belum dapat ditampilkan atau sudah kedaluwarsa."),
  ).toBeVisible();
  snapshotFailed = false;
  await passage.getByRole("button", { name: "Coba lagi" }).focus();
  await page.keyboard.press("Enter");
  await expect(passage.getByRole("img")).toBeVisible();
  const sectionError = page
    .getByRole("status")
    .filter({ hasText: "Aktivitas: Bagian ini belum dapat diperbarui." });
  await expect(sectionError).toBeVisible();
  accessLogFailed = false;
  await sectionError.getByRole("button", { name: "Coba lagi" }).click();
  await expect(sectionError).toHaveCount(0);
});

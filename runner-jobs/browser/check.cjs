// Two synthetic pages in separate local contexts within one job.
const assert = require("node:assert/strict");
const { chromium } = require("playwright");

async function testPage(browser, id) {
  const context = await browser.newContext({ offline: true });
  try {
    const page = await context.newPage();
    await page.setContent(`
      <label>Cases <input type="number" min="1"></label>
      <button>Count</button><output></output>
      <script>
        document.querySelector('button').onclick = () => {
          document.querySelector('output').textContent =
            Number(document.querySelector('input').value) * 12;
        };
      </script>`);
    await page.getByLabel("Cases").fill(String(id));
    await page.getByRole("button", { name: "Count" }).click();
    const result = await page.locator("output").textContent();
    assert.equal(result, String(id * 12));
    return result;
  } finally {
    await context.close();
  }
}

async function main() {
  const browser = await chromium.launch({ headless: true });
  try {
    const result = await Promise.all([testPage(browser, 2), testPage(browser, 5)]);
    assert.deepEqual(result, ["24", "60"]);
    console.log(browser.version(), result.join(" "));
  } finally {
    await browser.close();
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });

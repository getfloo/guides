# Do both Playwright checks finish on the same runner?

Use Node 24 or later, Playwright 1.62.1 and its matching Chromium build. From the root of a disposable checkout run

```bash
npm install --prefix runner-jobs/browser --no-package-lock --no-save --ignore-scripts playwright@1.62.1
runner-jobs/browser/node_modules/.bin/playwright install chromium
node runner-jobs/browser/check.cjs
```

Installation downloads dependencies. On Linux, prepare the [browser system dependencies](https://playwright.dev/docs/ci) first. With the browser installed, the last command opens two offline page contexts in one Chromium process. The two orders require 24 and 60 units. A missing result fails the job.

One browser with two contexts is a single job. For your own suite, hold the commit, browser and test list fixed. Compare one worker with the proposed worker count, including browser setup, retries and traces in resource measurements. Count a passing job only when all required tests pass. Use [the paired job calculator](../node-cache) with settled charges and retain failures. These synthetic pages test the browser installation and assertions only.

# Which preview builds do reviewers request?

Run `python3 runner-jobs/preview-demand/check.py` from the repository root with Python 3.10+. It makes no network requests.

[Dennis O’Keeffe](https://dennisokeeffe.com/blog/2026-12-24-saving-ci-costs-in-the-age-of-agents) changed when his repository published PR walkthroughs before moving CI to his own runners. This separate synthetic replay changes one decision at a time.

- Hold 2,000 required 75-second checks fixed. Assume equal wall time on both runners and that each job fits.
- Build a two-minute walkthrough on all five revisions of each of 400 PRs, or on 80 requested revisions. Ten repeat requests reuse successful builds. No main-scenario failures.
- A separate assertion counts a failed 15-second build, its two-minute retry and a two-minute build for a new revision. They consume five rounded GitHub minutes.
- Use [GitHub standard Linux x64 pricing](https://docs.github.com/en/billing/reference/actions-runner-pricing) with 3,000 Team minutes remaining and $0.006 per rounded job minute beyond that. The existing Team fee stays fixed. Standard public jobs are free.
- Use [Floo runner pricing](https://getfloo.com/docs/guides/github-actions-runners#monthly-linux-bill) with 0.21 credits per hour billed by the second for `floo-2vcpu-ubuntu-2404`. A separate Pro plan costs $25 with 25 credits and $1 per excess credit. Both workloads fit. Prices checked December 25, 2026.

The model excludes storage, delivery, queue time, taxes and top-up timing. Enter actual attempts and remaining allowances before comparing bills. For an existing shared plan, count only the incremental cost.

This example assumes sequential requests, unchanged build inputs and retained artifacts in one private repository. In a service, check access on every request, key by repository, PR, head SHA and build inputs, and combine simultaneous requests. Rebuild expired artifacts. Measure request-to-ready delay and successful views separately. A request does not establish that a preview was opened.

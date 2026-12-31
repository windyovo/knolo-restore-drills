# Same build, different Thursday

A calendar test turns red after midnight. The button is still visible. Would you fix a regression, increase the timeout, or question what changed under the pointer?

This standalone [Knolo challenge](https://github.com/HiveForensics-AI/knolo-core/issues/294) pack pairs a real, local browser experiment with five evidence cards. The [fixture](fixture.html) is an original synthetic dispatch board. It is not a recording or copy of a production app; there are no accounts, network requests or paid APIs. Open the HTML file for a manual demonstration on the current UTC weekday. The automated runner fixes two dates for reproducibility.

## What actually happened

| UTC date (2026) | Width | Notice | Center hit / ordinary click |
| --- | ---: | --- | --- |
| Wed Dec 30 | 1100 | Visible | Button descendant; booking recorded |
| Thu Dec 31 | 1100 | Visible | Notice owns point; timeout, no booking |
| Thu Dec 31 | 1100 | Dismissed normally | Button descendant; booking recorded |
| Thu Dec 31 | 390 | Visible | Notice below board; booking recorded |
| Wed Dec 30 | 1100 | Dismissed, button disabled | Native control disabled; timeout, no booking |
| Wed Dec 30 | 1100 | Dismissed, slot missing | No matching element; timeout, no booking |

[All 10 cells](evidence/measured.json) include the other four comparisons. The runner uses 2 dates × 2 widths × 2 notice states plus two negative controls. All seven successful clicks hit a child of the button and changed the visible booking status. In the one intercepted case it independently checked that the notice contained the hit. Coordinates are measured live but excluded from the portable golden file so system fonts need not produce identical pixels.

## Reproduce

Tested on Linux x86-64 with Python 3, Node 24, Playwright Core 1.57.0 and Chromium 143.0.7499.0. The fixture loads from a local file and the replay blocks HTTP(S). Package installation requires a network connection once. The locked Linux headless Chromium is installed as an npm dependency (not bundled in this repository). For another platform set `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH` to an installed compatible Chromium executable; only the pinned Linux configuration was verified here.

```sh
# From the repository root
npm ci --prefix browser --ignore-scripts --no-audit --no-fund
node browser/lab.cjs                     # repeat ten physical interactions
npm ci --ignore-scripts --no-audit --no-fund
python review.py browser                  # match capture, mount, get, verify and cite
```

To verify a single saved retrieval without starting a browser:
```sh
node node_modules/@knolo/cli/bin/knolo.mjs receipt verify browser/proof/weekday.receipt.json --pack browser/proof/files.v5
node node_modules/@knolo/cli/bin/knolo.mjs receipt cite browser/proof/weekday.receipt.json --pack browser/proof/files.v5
```

The new replay uses [the shared harness](../review.py) and [evidence-driven routing](../decision.py). In addition to the five successful search/get/receipt checks it tests an unmatched term and a modified copy of a receipt. To rebuild into an unused directory run `python review.py browser --build fresh-browser`; the release pins refer to the supplied files, not future build timestamps.

## Apply the probe to your own fixture

[probe.js](probe.js) exports `probeCenter(selector)` for same-document DOMs. In Playwright: `const {probeCenter}=require('./browser/probe.js'); const observed=await page.evaluate(probeCenter, '#your-button');` On a page you control, hold the date, time zone, viewport and app state constant. Compare the probe with an ordinary click and a user-visible result. Do not deliberately bypass an intervening control or substitute a forced click for a user action.

[Which weekday?](cards/weekday.md) · [Why dismiss the notice?](cards/dismiss.md) · [Why did narrow pass?](cards/narrow.md) · [Three different timeouts](cards/controls.md) · [Child vs foreign target](cards/descendant.md).

This is a limited diagnostic, not a complete clickability checker, and not proof of a regression in some other app. It does not cover keyboard access, shadow boundaries, frames, transforms, timing races or partial hit regions. Receipts establish which text was retrieved; the independent click and DOM assertion validate this fixture's claims.

**License / roles:** Apache-2.0, as in the repository. OpenAI Codex designed this synthetic lab, wrote the probe and cards, ran the browser and verified the released receipts for windyovo. The participant did not personally retest these new measurements. No human-only review is claimed.

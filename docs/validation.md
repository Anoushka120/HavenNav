# Local verification

Python 3.12.14, Node 22.17.1 and npm 10.9.2 on Windows. The local run passed 31 Pytest cases and 3 Playwright cases in Chrome. Vite production compilation succeeded. Pytest emitted a Starlette TestClient deprecation warning for the httpx integration. Chrome testing covered a 375 px mobile viewport and a desktop workflow. This is not a formal accessibility audit or deployment test.

The committed evaluation has 100 seeded trials and 300 strategy records. Mean demand was 119.22 people. Figures below are means across scenarios. See [reproduction notes](algorithms.md) and [the exact summary](../evaluation/results/summary.json).

| Measure | Shortest | Static sensory | Dynamic |
| --- | ---: | ---: | ---: |
| Allocated | 43.07 | 43.23 | 82.85 |
| Unallocated | 76.15 | 75.99 | 36.37 |
| Distance (m) | 180.01 | 180.44 | 223.78 |
| Sensory score | 18.43 | 17.83 | 16.19 |
| Crowd score | 42.90 | 41.68 | 38.57 |
| Peak proposed load (%) | 256.68 | 252.10 | 91.11 |
| Over-limit proposals | 72.25 | 72.09 | 0 |
| Invalid routes detected | 0 | 0 | 0 |
| Search (ms) | 0.1294 | 0.1421 | 0.1549 |
| Replan (ms) | 0.1447 | 0.1519 | 0.1328 |

Dynamic allocation accepted more visitors and yielded longer average walks. The baseline overloads represent proposals rejected by admission control. No strategy was allowed to actually exceed capacity. Replanning times measure a Python search only. The browser polls every four seconds. All data is synthetic and results depend on the chosen network, profiles, order, timing and scenario mix.


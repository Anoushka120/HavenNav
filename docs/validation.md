# Local hardening validation

## Primary comparison with equal reservation information

Every strategy sees previously accepted reservations before its next search. Seed 2026 generates 100 simulated trials, 11,922 visitor demands, identical graph conditions and profile order per trial. No machine learning or real crowd data is involved.

| Mean per scenario | Shortest | Static sensory | Dynamic |
| --- | ---: | ---: | ---: |
| Allocated visitors | 82.69 | 82.69 | 82.85 |
| Unallocated visitors | 36.53 | 36.53 | 36.37 |
| Distance (m) | 213.58 | 213.86 | 223.78 |
| Sensory score | 17.39 | 17.10 | 16.19 |
| Crowd score | 41.18 | 40.61 | 38.57 |
| Peak admitted pathway utilization (%) | 96.21 | 96.21 | 91.11 |
| Capacity breaches | 0 | 0 | 0 |
| Rejected proposals | 0 | 0 | 0 |
| Invalid proposals detected | 0 | 0 | 0 |
| Search (ms) | 0.2532 | 0.2802 | 0.3150 |
| Replan (ms) | 0.1816 | 0.1713 | 0.2389 |

Dynamic routing admitted 16 more visitors across all 100 trials than shortest routing. Mean distance increased by roughly 10.2 metres. Exposure and distance are per-trial accepted-route means averaged over nonempty trials. Admitted groups can differ. Timing covers Python search only and varies by host. Peak admitted includes measured edge occupancy and accepted holds. Rejected proposals count proposals refused at admission. A visitor with no route does not generate a rejected proposal. A breach counts an over-capacity resource after admission.

The historical comparison gave only dynamic routing feedback and produced allocations of 43.07, 43.23 and 82.85. The 92.4% relative difference conflates feedback with route weighting. With no method receiving feedback, the means were 43.07, 43.23 and 41.10. All 600 controlled records and 300 historical records matched the pre-hardening results in every non-timing field. See [summary](../evaluation/results/summary.json), [controlled rows](../evaluation/results/controls.csv), [historical rows](../evaluation/results/trials.csv) and [audit](audit.md).

Run the commands in the README. TestClient emits a Starlette deprecation warning. No tests exercised AWS or production-scale workloads.


## Regression run after hardening

The original 48 Python tests and 14 additional contract tests passed. Four Chrome tests passed in the same working tree with output on a separate volume, covering the organizer walkthrough, accessibility and layout checks across 14 views, mobile controls and service failure. A Vite production build succeeded. No new dependencies were installed. On a low-space machine, pass --output with a dedicated empty directory on a volume with free space to Playwright. Keep the SQLite database on a writable volume.

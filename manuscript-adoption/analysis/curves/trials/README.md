# Earlier checks

These are the trials that came before the current comparison. They are not the production forecast.

| File or folder | What was varied |
|---|---|
| `published_midpoint_locked/` | Production model. Midpoint locked at 2037.5. Pages 1–17. |
| `history_only_free_rate_and_midpoint.png` | History only. Rate and midpoint both free, with no 2050 point. |
| `history_only_free_midpoint_rate_limited.png` | History only. Midpoint free. Rate kept inside 0.18–0.60. |
| `history_only_midpoint_2025_to_2045.png` | History only. Midpoint inside 2025–2045. No 2050 point, so some curves miss the ceiling. |
| `both_free_with_2050_ceiling.png` | Same bounds, plus a 2050 point equal to the ceiling. |
| `keep_eap_rate_unless_history_improves.png` | EAP rate kept unless the free rate lowered the historical error by at least 1 point. A display rule, not a decision. |
| `starting_rate_0.40_vs_eap_rate.png` | One thousand tracts. Starting at 0.40 or at the EAP rate finished in the same place. |
| `edge_tracts/` | Earlier edge-tract pages from before this comparison. |

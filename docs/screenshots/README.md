# Release screenshots

These screenshots came from the running React application. The segment map, departure comparison, and weather/SHAP QA screens use controlled provider responses with the production route engine and trained model. The assistant screenshot is a local cloud UI fixture. The two live-provider captures are labeled in the table.

| Screen | What to look for |
| --- | --- |
| [Landing](landing.png) | Winter travel entry points and development-sample labeling |
| [Segment map](segment-map.png) | Backend risk colors, segment selection, forecast dates, and data quality |
| [Departure comparison](departure-comparison.png) | Changes in peak score for different passages |
| [Weather and ML](weather-model.png) | Forecast measurements and explicit model scope |
| [SHAP explanation](model-explanation.png) | Signed attribution and model results |
| [Assistant](assistant-evidence.png) | Source-attributed tool activity and monitoring controls |
| [Live route evidence fallback](route-evidence-live.png) | Denver to Golden comparison from real providers. No AWS session was involved. |
| [Earlier live route check](earlier-live-route.png) | Phase 3 capture with live OSRM, Open-Meteo, NWS and OpenStreetMap tiles. Included as historical verification, separate from the Phase 5 fixture recording. |

The [final recording](../../submission/fogguard-demo.mp4) includes live application footage and labels its local controlled-input Strands test on screen.

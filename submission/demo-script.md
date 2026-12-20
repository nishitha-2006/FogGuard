# FogGuard demo script

**Target runtime 2:35.** Record the running app and a short terminal clip. The judging panel sees the submitted video, so show the behaviors you describe.

## Set up the recording

- Start both processes using the [README](../README.md#run-locally). Preflight **Denver → Golden** and the **DEN** forecast. Warm the model once and keep three tabs ready for route risk, forecast, and route evidence.
- From the repository root, rehearse `.\.venv\Scripts\python.exe -m pytest -q tests/test_cloud_agent.py -k real_strands_loop`. The test runs the real Strands loop with scripted Converse responses and a controlled weather tool. Keep the command and its passing result visible.
- Use persistent overlays for changes in provenance **Live public weather and routing**, **Local Strands test · controlled inputs**, and **Development sample** when needed.

## Record

| Time | Show on screen | Say |
| --- | --- | --- |
| 0:00–0:20 | Landing page followed by a Denver–Golden route. | “A forecast for your starting point tells you little about the road an hour ahead. FogGuard helps winter drivers compare when to leave and which parts of the drive need a closer look.” |
| 0:20–0:55 | Analyze the route. Select a segment and show its forecast, expected passage time, and contributing factors. Select an alternative if OSRM returned one. | “OSRM gives us the drive and travel estimate. We match each segment’s expected passage time to an hourly forecast. Select a segment to see the visibility, wind and other inputs behind its score.” |
| 0:55–1:20 | Switch between departure windows and show the forecast timestamp changing. | “Leaving later changes which forecast applies. If the risk scores tie, the conditions and timing can still differ. FogGuard marks uncertain or missing inputs, so the score has a visible basis.” |
| 1:20–1:43 | Select DEN and run **Predict fog**. Show **Why this prediction?** | “Behind the fog estimate is a model trained on Colorado airport observations. SHAP shows what moved this prediction. It detected seven of 148 fog events in the holdout, so we treat it as experimental.” |
| 1:43–2:02 | On [Route evidence](http://localhost:5173/assistant?origin=Denver&destination=Golden), click **Compare departures** and show the backend explanations. | “This route evidence panel works without a cloud sign-in. It calls the same scoring API and shows the actual results for three departure windows.” |
| 2:02–2:27 | Overlay **Local Strands test · controlled inputs**. Show the passing terminal command and the test assertions. | “We execute AWS’s open-source Strands Agents library locally. This test supplies controlled model and weather inputs. The agent runs the weather tool, cites its result, and discards an unsupported measurement. This is the local tool loop. Live Bedrock and route monitoring are still pending.” |
| 2:27–2:35 | Return to the route map and show FogGuard's name. | “FogGuard makes the forecast along your drive easier to compare and easier to question.” |

If a provider fails, switch to the **Development sample** dashboard or route planner. Say it is a fixed Colorado scenario and show the label. If time allows, record a successful live-provider take separately. The [final MP4](fogguard-demo.mp4) uses the live walkthrough and labels the local Strands test. See the [recorded narration](fogguard-narration.txt) for its exact timing.

Export under three minutes, upload to YouTube as public or unlisted, then watch the submitted link signed out. Check that the provenance overlays and terminal output are readable at normal playback size.

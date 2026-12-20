# FogGuard video notes

**Upload file** [fogguard-demo.mp4](fogguard-demo.mp4)  
**Narration transcript** [fogguard-narration.txt](fogguard-narration.txt)

## Chapters

| Time | Scene |
| --- | --- |
| 0:00 | FogGuard title and real application landing page |
| 0:12 | Denver to Golden input, route alternatives and the segment map |
| 0:46 | Three departure windows and matching backend scores |
| 1:09 | DEN fog probability, SHAP and the holdout limitation |
| 1:34 | Route evidence without a Bedrock session |
| 1:53 | Actual local Strands Agents test with controlled model and weather inputs |
| 2:17 | AWS architecture, remaining live verification and closing title |

## Evidence and scope

The route, weather, fog prediction and route evidence clips were recorded from the running application in Chrome. The live route request returned two OSRM routes. The selected route's three departure windows all scored 0/100 in this recording. The local fog prediction displayed below 0.01% for the selected Denver International forecast hour. These are recorded forecasts and experimental scores.

The displayed Strands command was executed during capture. It returned **one passed, one deselected**. The film labels the weather and model inputs as controlled and shows the assertions behind the result. The AWS architecture describes the proposed account deployment. No live Bedrock invocation, recurring worker execution, or notification delivery is shown.

The English narration uses the installed Microsoft Zira Desktop text-to-speech voice. Captions and evidence labels are burned into the video. No background music is included. The title and end card reuse the project's landing artwork. No unverified team names appear.

## Export and playback

The MP4 contains 4,650 H.264 video frames at 30 fps, square pixels, a 1920×1080 frame, and AAC narration at 48 kHz. The video track is 2 minutes 35 seconds. Chrome played the video and sought through all seven chapters. FFmpeg decoded both tracks without errors. The mix leaves peak headroom, and review frames at 720p kept key scores, captions and test output legible.

Upload the MP4 to YouTube as **public or unlisted**, then play the uploaded link signed out before entering it in the submission form.


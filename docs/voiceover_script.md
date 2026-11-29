# StockBridge demo: voiceover script (2:00)

Read at a calm, steady pace, about 135 words a minute (about 260 words in total). Each block matches one scene in the video, and the time on the left is when that scene starts. Pause for a breath between blocks. If you finish a block early, that's fine: the video holds the scene.

| Time | On screen | Say |
|---|---|---|
| 0:00 | Homepage | In Lagos, one hospital runs out of oxytocin, the drug that stops bleeding after childbirth, while a hospital nearby lets the same drug expire. StockBridge connects them. |
| 0:12 | Problem statistics | Only about a third of essential medicines are available and in date in Nigerian health facilities, and most stock records are still on paper. |
| 0:22 | Overview page | The overview shows what will run out, what will expire unused, and the fixes, most urgent first. Surulere Maternity has under three days of oxytocin. |
| 0:34 | Match panel | Every facility is checked, safety first: pharmacy licence, enough left for its own patients, cold storage, use before expiry, a recent count, and travel time. Yaba passes every check, and its ninety-two ampoules would otherwise expire. |
| 0:50 | Ruled-out list | Nine facilities are ruled out, and each one shows exactly why. |
| 0:56 | Transfer steps | Surulere requests it. Yaba's pharmacist approves, which reserves the stock so it can't be promised twice. Dispatch waits until the cold box is confirmed, and if the connection drops, the receipt syncs later, exactly once. |
| 1:14 | Quick update chat | Recording stock has to be easy. A storekeeper texts an update the way they'd message a colleague, even in Pidgin. Claude Haiku turns it into draft entries, including the request they couldn't meet, and a person confirms before anything changes. |
| 1:32 | Impact page | We replayed the network for ninety days, with and without StockBridge. On average, stockout days fell by twenty-nine percent, expired medicine by seventy-three percent, and about eight point eight million naira of emergency buying was avoided every quarter. |
| 1:48 | Trade-off, then homepage | Courier runs do add transport emissions, and we report that openly. StockBridge: medicine that would have been wasted reaches the patient who needs it. |

## Recording tips

- Record in a quiet room with soft furnishings. A phone's voice-memo app held about a hand's width from your mouth is enough.
- Record it as one take if you can. If you stumble, pause, then restart that block; you can trim the mistake afterwards.
- Save it as `.m4a`, `.mp3` or `.wav`, keep it under 2:00, and leave about a second of silence at the start.
- To add it to the video: `python scripts/add_voiceover.py path/to/voice.m4a`. This writes `docs/StockBridge_demo_voiced.mp4`. If your voice starts too early or too late, add an offset in seconds, for example `0.5` or `-0.5`.

## AI narration

The submitted video uses a generated Nigerian English male voice (Microsoft neural TTS, `en-NG-AbeoNeural`). To regenerate: `python scripts/make_voiceover.py`, then `python scripts/record_demo.py`, then `python scripts/add_voiceover.py docs/voiceover_ai.m4a`.

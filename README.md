# Renou Level 1 (a Mac, and a TV if there is one)

Code for Level 1 in `renou-prototyping-approaches-2026-12-05.md`. One full Renou session on a Mac:
wake word or button → "uncover the camera" → sit and stand once → the exercises → results →
"cover the camera". Nothing is saved except numbers.

**The TV and Renou are two separate things (27 Dec 2026).** Nothing on the TV can be clicked. Everything is
done by voice or with the buttons on Renou, and the TV always lists what can be done right now ("Say or press").
The word on the TV is also what to say and what's printed on the button.

| On Renou | Say (once a session has begun) | Does | Key on the Mac |
|---|---|---|---|
| Big button, ringed by light | "Pause" or "Stop"; "Carry on"; "Start now"; "Done" | Start, pause, carry on, end a rest, close the results | space |
| Skip | "Skip" | Skips this part | `s` |
| More rest | "More rest" | 15 more seconds, during a rest | `m` |
| Finish, set apart from the others | "Finish" | Ends the session and shows results | Esc |
| (none) | "Foot moved" | For the helper, during a balance hold | `b` |

- "Hey Jarvis" starts a session. After that no wake word is needed. More ways to say each command: `ALSO_SAY` in `config.py`.
- A teal edge on a small button means it does something now. The big button's rings are orange while waiting or paused, teal once Renou is on.
- **Without a TV**, one window shows the prototype: a TV on a stand, with Renou in front of it. Click Renou's buttons, or click a
  phrase to stand in for saying it. `f` fills the screen with the TV alone.
- **With a TV**, `--tv` puts the TV picture full screen on it and Renou's buttons in a window on the Mac.

**What's on the TV.** Made to be read from across the room: the smallest words are about 38 pixels high on a 1080p TV, and
nothing important is near the edges, where some TVs cut the picture off.
- A drawn coach shows each movement while Renou explains it, then moves to the corner while the person gets into place.
- The background says what's happening from across the room: light = listen, teal = go, light blue = rest, orange = paused.
- Colours and type are the team's, from their Figma file (`web/brand.css`).
- A live gauge shows what's being measured: how far up you've stood, each arm's angle, sway, turn, reach, distance walked.
- A bar across the whole screen shows time used up.
- 15 seconds of rest between exercises. The big button starts sooner; "More rest" adds 15 seconds.
- Captions follow the voice one sentence at a time. Soft sounds mark each stand, each full balance hold and each finished exercise.
- Results show a small trend line once there's an earlier session measured the same way.

**Only shoulders and hips need to be in view.** If the legs are visible too, Renou uses them for extra
accuracy and confidence, but it never asks for them.

| Space | Exercises, in order |
|---|---|
| `--space small` (default) | chair stand, arm raise, five stands, balance, turn on the spot, reach forward, step test |
| `--space large` | chair stand, Timed Up and Go (3 m walk), balance, step test |

**Status (14 Dec 2026):** the code was lost and rebuilt from this README. Tested on this Mac with the
simulated person, a sample photo played as camera video, and synthetic speech. **Not yet run with the real
camera, a real person or a real mic.** Expect the first real run to need threshold tuning in `config.py`.
The shoulders-and-hips version has only been tested with the simulated person. Values marked `[README]` there come from this file; values marked `[GUESS]` were chosen in the rebuild,
because the build plan (`renou-level1-build-plan-2026-12-05.md`) is missing too.

## Quick start (once it's set up)

New to this Mac? Do the first-time setup below first.

```bash
cd "path/to/anou_renou"                 # wherever this folder is
source .venv/bin/activate
python app.py --participant P01 --height-cm 165
```

1. Change `P01` and `165` to match the person, or leave both options out (results are then saved under `guest`).
2. Say "hey jarvis" or press Renou's big button (click it, or press space) to begin. Press `q` to quit.
3. **With a TV:** connect it by HDMI, choose Extended Display (not mirroring) in System Settings → Displays, pick the TV as the
   sound output, and add `--tv` to the command.

No camera or mic needed: `python app.py --sim`. All the keys are listed in the next section.

If `.venv` is missing or broken, follow the full setup below.

## First-time setup and all the ways to run it

```bash
git clone https://github.com/ArnavKhair/anou_renou.git
cd anou_renou
python3.11 -m venv .venv && source .venv/bin/activate     # 3.11 or 3.12
pip install -r requirements.txt
python setup_models.py                  # pose model, "hey jarvis" wake word, speech model for commands (once)

python app.py --sim                     # 1. no camera: watch a stick figure do a whole session
python pose_source.py --preview         # 2. built-in camera: skeleton + FPS; aim for 15+ fps
python voice.py --test-wake             # 3. does the wake word work on this Mac?
python voice.py --test-commands         #    and the commands?
python app.py --participant P01 --height-cm 165            # 4. the real thing, small space
python app.py --participant P01 --space large              #    or with a 3 m walk
```

The first time, macOS asks for camera and microphone access for Terminal (or VS Code).
If it doesn't, turn them on in System Settings → Privacy & Security.

**Keys** stand in for the buttons (see the table above). Also `f` = TV full screen, `q` = quit. Covering the camera mid-exercise pauses; uncovering restarts that exercise.
Click the Renou window first so it gets the keys. `--plain` brings back
the old, simpler window. `--sim-voice` makes the simulation talk, which is good for a demo. Closing the window stops Renou and
the camera within about 6 seconds. `--sim --speed 4` plays the simulation faster, and
`--no-mic` keeps the mic off. `--height-cm` is optional and only used to show reach in centimetres.
In the simulation the legs are out of view; add `--sim-legs` to show them.

## Setting up the space

**Small space**
- Armless, sturdy chair against a wall. TV facing it, with the Mac standing in for Renou just in front of the TV, 1.5–2 m from the chair,
  camera facing the person and not blocking the picture.
- Run `pose_source.py --preview` and check it says "Framing is good" both sitting and standing. If the shoulders
  go out of the top when standing, tilt the Mac's screen back a little or move it back.
- For reaching, the person turns side on and needs room for an outstretched arm.

**Large space**
- Tape line 3 m in front of the chair. Laptop at about hip height, side on to the chair, 4–5 m away.
  It's fine if the walk goes out of the picture. The person turns to face the camera for balance and the step test.

**Both**
- A helper stands beside anyone doing balance, turning, reaching or the Up and Go, and says "foot moved" (or presses `b`) during balance
  if one does. With the feet out of view, Renou can miss that.
- **Camera:** the Mac's built-in camera is the default.
- **Shutter:** a sticky note or a slide-on webcam cover over the built-in camera.
- If an iPhone is nearby, macOS offers it as a camera too, and it can take number 0. Renou looks for the
  built-in camera by name, so this shouldn't matter; `pose_source.py --list` shows which one it picked. An iPhone or USB webcam on a
  tripod is still an option (`--camera N`) if the laptop can't sit far enough away.

## Files

| File | What it does |
|---|---|
| `app.py` | Session state machine, main loop, `--sim`, `--record`, `--replay` |
| `pose_source.py` | Camera + MediaPipe Pose Landmarker (VIDEO mode), One Euro smoothing, brightness for the shutter. Swap for depth in Level 2/3 |
| `pose.py` | Keypoint helpers (torso length, facing, arm angle, what's in view) |
| `calibrate.py` | "Please sit" / "Please stand", plus "Face me" in a large space |
| `exercises/` | One file per exercise. `base.py` has the shared flow and the confidence rules; `step_test.py` also has the dual-task march, off by default |
| `voice.py` | macOS `say` in the background; on the mic, openWakeWord for "hey jarvis", then Vosk for the commands |
| `screen.py` | Decides what the TV says and shows, and which commands work right now, as plain data |
| `web.py` | Sends that and the camera picture to the TV page, and only the words to Renou's buttons. This computer only, at a secret address that changes every run |
| `web/` | The TV: `index.html`, `page.js`, `style.css`, and `figure.js` for the coach. Renou and the room: `room.html`, `room.js`, `room.css`. Shared: `link.js`, `renou.css`, `brand.css`. `FEED_MODE` in config: `video`, or `skeleton`/`silhouette` for a drawn figure |
| `overlay.py` | The old window (`--plain`) and the camera check |
| `results.py` | Saves numbers to `results/<participant>.jsonl`, compares with the last session measured the same way |
| `chair_check.py` | Optional YOLO chair check; runs only if `pip install ultralytics` |
| `sim.py` | Simulated person for `--sim` and the tests |
| `config.py` | All thresholds, camera index, wake word, exercise list |
| `setup_models.py` | Downloads the pose and wake word models (once) |

## How each exercise decides

"Torso" is the distance from shoulders to hips. It's the ruler for every distance, since legs may be out of view.

- **Sit and stand first:** hip height is stored sitting and standing. If the hips don't rise at least 0.4 torso, the person probably wasn't sitting, so it asks again.
- **Chair stand:** hips crossing 70% of the way from seated to standing height = 1 stand; must drop below 30% before the next. More than halfway up at 30 s counts.
- **Five stands (5x sit-to-stand):** "Go" to the top of the fifth stand. More than 15 s is flagged as "worth discussing" [1]. Replaces Up and Go where there's no room to walk.
- **Up and Go:** "Go" to the first frame seated again, after going at least 1 torso from the chair (or out of view) and coming back. 12 s or more is flagged.
- **Arm raise:** the highest angle each upper arm holds for half a second, out to the side. No cut-off.
- **Balance:** a hold starts after 1 s of stillness. It breaks if the hips shift more than 0.25 torso or the shoulders more than 0.4 for at least 0.2 s, or the helper presses `b`. The next stance only follows a full 10 s.
  *With feet in view:* also breaks if a standing ankle moves more than 0.17 torso or a lifted foot comes down.
- **Turn on the spot:** one circle each way, timed from the shoulders turning away, reversing and coming back. No cut-off.
- **Reach forward:** furthest the hand gets past its starting point; 3 tries, mean of the last 2. If the hips move forward more than 0.35 torso it was probably a step, and that try is repeated. 15 cm or less is flagged [2], only when a height was given.
- **Step test:** one side-to-side swing of the trunk = 1 right step, shown as "about". *With knees in view:* the right knee passing halfway between standing knee and hip, then dropping halfway back = 1 step.

## Confidence

Every saved result has a `method` (`upper_body` or `full_body`), a `confidence` (high, medium or low) and the reason.
They're printed in the terminal; the person only sees "about" on low-confidence numbers.

- `full_body` needs the legs in view for at least 80% of that exercise.
- Chair stands, Up and Go and arm raise reach high confidence from steady shoulder and hip tracking alone. Balance, turning and reaching are medium. Steps counted from sway are low.
- Results are only compared with earlier ones that used the same method.

**What it can't tell without the legs:** which balance stance someone is in, small foot movements, whether a lifted foot
touched down, and how high the knees go in the step test. Anyone rocking side to side would be counted as stepping.

## Re-testing without redoing the exercises

`python app.py --participant P01 --record runs/p01-try1.jsonl` saves keypoints only (no images)
plus when Renou was talking. `python app.py --replay runs/p01-try1.jsonl` re-runs the logic on it, so you can
change thresholds and compare. Keep a hand count next to each recording. This replaces the "test clips" idea
in the plan without saving video. Delete `runs/` after the build.

## Tests

`python -m pytest tests -q` runs 20 tests of the TV, buttons and voice commands (`test_screen.py`), one of the brand's contrast and 29 logic tests with the simulated person: full sessions in both spaces, with and
without legs in view; every exercise against a known truth; balance breaks; a step during reaching; a turn that can't be
timed; a jittery camera; standing still not counted as steps; pausing, skipping, and record/replay.
These prove the logic follows its rules, not that it matches real people. The plan's real tests
(10 trials per exercise against a stopwatch or hand count, wake word 17/20) are still to do.

## Known gaps

- **Not tried on a real TV yet**, including `--tv` opening the two windows on the right displays. If the TV window opens on the Mac,
  drag it across and press `f`.
- Voice commands have only been tested with four of the Mac's own voices: 79 of 80 heard, and none set off by 77 lines of ordinary chat and
  Renou's own speech. Real older voices, across a room, with the TV talking, will do worse. Test with `voice.py --test-commands`.
- A command only counts on its own ("skip", not "let's skip this one"), and it's hard to hear one while Renou is talking. The buttons always work.
- "Foot moved" is acted on up to about a second after it's said, so a foot that moves right at the end of a 10 s hold can be missed.
- The mic is now open during a session, not just while waiting for "hey jarvis". Sound is handled on this Mac and never kept, but tell people. Renou's "Listening" light shows when.
- The new screen has been checked with the simulated person and with a fake camera feeding the real pose software (30 fps, nobody in
  the picture). It hasn't been tried with a real person, or from 2 m away with older adults.
- Captions follow the voice by estimating its speed (`SAY_RATE`), so they can drift slightly within a long instruction.
- The rest length, the 15 seconds, is a guess. The gauges only show the measurements; they don't change them.
- Not tried yet: the real built-in camera, real microphone input, macOS permission prompts, and the optional
  chair check (`ultralytics` wasn't installed).
- The shutter check looks for a dark or a flat, featureless picture. Try it with your actual sticky note or
  cover; `pose_source.py --preview` shows the two numbers and says COVERED.
- Counting steps from sway needs checking first. Compare it with a hand count in 10 recorded tries, and keep "about" unless
  at least 8 of them are within 10%.
- Pose tracking can mistake a person's back for their front. Then a turn is reported as "not timed".
- Reach in cm assumes average body proportions, so it's an estimate.
- The pause button can't detect a long press (OpenCV keys), so Esc ends the session instead.
- Thresholds come from this README or are first guesses, not from real data. Loose clothes and dim light will hurt hips and knees most.
- STEADI wording and cut-offs should be checked against the STEADI forms before user testing.

## Sources for cut-offs

1. More than 15 s for five stands: the EWGSOP2 cut-off for low muscle strength, as summarised in
   [this table](https://pmc.ncbi.nlm.nih.gov/articles/PMC9219260/table/tbl2). It's a strength cut-off, not a fall-risk one.
2. Reach: [Duncan et al. 1992](https://pubmed.ncbi.nlm.nih.gov/1573190/) linked short reach with repeated falls in older men.
   The 6 inch (15 cm) band comes from secondary summaries; check it in the full paper before user testing.

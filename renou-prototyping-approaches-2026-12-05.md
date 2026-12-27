---
title: Ways to prototype Renou before the real build
date: 2026-12-05
status: draft for Arnav's review
related: renou-ato-sensor-stack-2026-12-05.md (R1–R5, compute), metric-coverage-map-2026-12-05.md
---

# Ways to prototype Renou before the real build

Five approaches, from cheapest and fastest to closest to the real device. Each one reuses the work of the one before, so they're steps, not alternatives you pick only one of.

Written for Arnav's MacBook Pro (Apple Silicon, macOS). That matters for the depth camera choice (see section 3).

**Recommendation in one line:** do Level 1 this week for free, run Level 0 with older adults in parallel, then buy the OAK-D Pro for Level 3. The laptop-plus-depth-camera rig is the demo version of Renou, and the same code moves to the Pi 5 later.

---

## 1. Comparison at a glance

| Level | What it is | Rough cost | Setup time | Shows | Can't show |
|---|---|---|---|---|---|
| **0. Wizard of Oz** | Clickable screens on a laptop or tablet; a teammate fakes the sensing and advances screens | $0 | Hours | The session flow, instructions, wording, trust moments (shutter, "camera on" light), how older adults react | Any real measurement |
| **1. Laptop only** | Webcam (or iPhone as webcam) + MediaPipe pose + laptop mic for the wake word + a key as the button | $0 | 1–2 days | Live feed with skeleton overlay, rep counting, sit-to-stand, TUG timing, knee lifts, balance-hold timing, wake word | True depth: joint angles in 3D, seat height in cm, sway in mm, the dot projector |
| **2. Laptop + iPhone depth** | Same as Level 1, plus depth streamed from an iPhone's LiDAR over USB (Record3D) | ~$0–15 if you own a Pro iPhone | 2–3 days | Real depth for the body at TUG distance, hip height vs seat height in metres | Lower-res, noisier depth than R2; not a dot projector at full-body range; not the final SDK |
| **3. Laptop + real depth camera + Arduino controls** ("Renou shell") | OAK-D Pro on a tripod or in a mock enclosure, Arduino for the button, servo shutter and "camera on" LED, USB mic and speaker | ~$480–560 | 1–2 weeks | Everything Renou senses, with the real R2 sensor, real controls and real privacy hardware | Pi 5 performance limits, final enclosure, Ato coordination (can be faked) |
| **4. Pi 5 bench rig** | The actual Renou parts list without the final enclosure | ~$700–850 total (Level 3 parts carry over) | 1–2 weeks more | Real compute, touchscreen, on-device everything | Nothing new for a demo; this is the device |

Prices are rough US retail in December 2026. Small parts weren't checked one by one.

---

## 2. Each approach

### Level 0: Wizard of Oz (no sensing)

- **Build:** Figma or ProtoPie prototype on a laptop or iPad, placed where Renou would sit. Show the laptop webcam feed full screen with a drawn-on overlay. A teammate on a second device (or a Bluetooth clicker) advances screens: "rep counted", "hold for 10 seconds", "nice, session done".
- **Physical touches:** a cardboard shell around the laptop, a real arcade button wired to nothing (the teammate reacts to the press), and a sliding cardboard shutter over the webcam.
- **Good for:** usability testing with older adults now, since the studio grades the UX, not the sensing. Tests instruction clarity, pacing, voice prompts, and whether the shutter and light build trust.
- **Limit:** tells you nothing about whether the measurements work.

### Level 1: Laptop only (free, real pose tracking)

- **Camera:** the built-in webcam works at the desk, but TUG needs Renou side-on to the chair about 4–5 m away. Two free fixes on a Mac:
  - **iPhone as Continuity Camera:** the iPhone becomes a wireless webcam on a tripod across the room. No cost if you have an iPhone and macOS Ventura or later.
  - **USB webcam on a tripod** with a long USB cable (~$30–60).
- **Pose:** Google **MediaPipe Pose Landmarker** (Python, runs on Apple Silicon). Gives 33 body keypoints per frame in the image, plus "world landmarks" in metres around the hips. Those world landmarks are the model's guess, not measured depth.
- **Chair:** an off-the-shelf detector such as **YOLO** (Ultralytics) finds "chair". Get seat height by asking the user to sit once at setup and recording hip height in the image, since there's no depth.
- **Wake word:** **openWakeWord** (Python, free) on the laptop mic. It ships with ready-made words; a custom "Hey Renou" needs a short training run. Picovoice Porcupine is the alternative with a custom-word console (check its current free-tier terms).
- **Button:** spacebar, or a USB keyboard key. A real arcade button comes in Level 3.
- **Speaker:** laptop speaker with macOS text-to-speech (`say`) or `pyttsx3`.
- **What works well:** counting chair stands and knee lifts, timing sit-to-stand and TUG (hip rises and falls in the image), timing the 4 balance stances (foot keypoints together or apart), dual-task prompts.
- **What it fakes:** 3D joint angles (2D angles from a side view are decent for knees and hips), seat height (taught at setup), and sway (pixel movement, not millimetres).

### Level 2: Laptop + iPhone depth (cheap real depth)

- **How:** the **Record3D** iOS app streams RGB + depth to the Mac over USB, and its Python library (`pip install record3d`) gives frames to your code. Supports macOS, Windows and Linux.
- **Which iPhone:** rear **LiDAR** on Pro models (iPhone 12 Pro and later) reaches room scale, which suits TUG and chair stands. The front **TrueDepth** camera is a real dot projector (the same idea as R2), but it only works at arm's length, so it can't see a whole body at 4 m.
- **Cost:** free if someone on the team has a Pro iPhone. USB streaming may need a small in-app purchase; check before relying on it.
- **Good for:** proving the depth logic before spending $430: hip height against seat height in metres, distance walked in the TUG, foot spacing for balance stances.
- **Limits:** LiDAR depth is low-resolution, and the phone is busy for the whole session.

**Budget dot projector, untested:** a used Xbox 360 **Kinect v1** (~$15–40 plus a ~$10 power adapter) is true structured light. It runs through `libfreenect`. Support on Apple Silicon Macs is uncertain, so treat it as a fallback only.

### Level 3: Laptop + OAK-D Pro + Arduino controls (recommended demo rig)

This is Renou with the laptop standing in for the Pi.

| Part | Role (spec ref) | Rough cost |
|---|---|---|
| **Luxonis OAK-D Pro** (USB-C) | R1 RGB + R2 depth with IR dot projector, already calibrated together | ~$429 |
| Tripod or 3D-printed / foam-board mock enclosure | Puts the camera at Renou height | $0–25 |
| **Arduino** (Uno R4, or a Pro Micro / Leonardo) | Reads the button, drives the shutter servo and LEDs | $10–27 |
| Large arcade button | R4 start/stop | $3–8 |
| SG90 servo + printed flap | Physical shutter over the camera and depth sensor | $3–5 |
| LED or small NeoPixel ring | "Camera on" light | $3–8 |
| USB conference mic | R3 wake word from across the room | $25–60 |
| USB or Bluetooth speaker | Spoken instructions | $0–25 |
| External HDMI monitor, optional | Big-screen view for user testing (touch optional) | borrow |

**Rough total:** ~$480–560, most of it the OAK-D Pro, which carries over to the real build.

- **Software:** Python app with **DepthAI** (`pip install depthai`, Luxonis's SDK) for synchronized RGB and depth. Run pose either with MediaPipe on the laptop (simplest, same code as Level 1) or as a model on the camera itself (closer to the Pi setup). Read each keypoint's depth to get 3D joint angles, seat height and sway.
- **Arduino link, two easy options:**
  - **Serial:** the Arduino prints `BTN` when pressed; Python reads it with `pyserial` and sends back `OPEN` / `CLOSE` to move the shutter servo and set the LED. One cable does it all.
  - **Keyboard:** a Pro Micro or Leonardo can act as a USB keyboard, so the button "types" a key and needs no host code. The shutter would then need a separate path, so serial is the better fit.
- **Shutter logic to demo:** shutter closed and LED off at idle; wake word or button → servo opens, LED on, session runs; session ends → shutter closes. This makes the "covered outside sessions" decision visible in the demo.
- **Ato stand-in:** fake Ato messages from a script over MQTT (Mosquitto runs on a Mac via Homebrew), so the Renou screen can show "hallway walk detected" without any Ato hardware.

### Level 4: Pi 5 bench rig

Same parts as the sensor-stack doc (Pi 5 8 GB, Pi Touch Display 2 or touch monitor, ReSpeaker, button on GPIO). Move the Level 3 code across. The button moves from Arduino to a Pi GPIO pin, and the servo and LED can too. Do this once the session flow is settled, since the Pi adds setup time without adding anything a demo audience can see.

---

## 3. What this means for the open depth-module decision

On a Mac, the **OAK-D Pro** is the easier choice for prototyping:
- DepthAI installs with `pip` and has macOS instructions.
- Orbbec's Python SDK (`pyorbbecsdk`) lists Windows and Linux (including ARM Ubuntu) but **not macOS**, so prototyping with the Astra 2 would need a Windows or Linux machine.

That doesn't settle the final device on its own, but it's a practical reason to buy the OAK-D Pro first.

---

## 4. How to build so each level carries over

- **One swappable "pose source".** Write the exercise logic against a small interface (frame in, keypoints with optional depth out). Plug in webcam + MediaPipe (Level 1), Record3D (Level 2) or DepthAI (Level 3) without touching the exercise code.
- **Exercise logic as simple state machines:** idle → wake → shutter open → instructions → test running → result → shutter closed.
- **UI in a browser page** served by the Python app (for example Flask or FastAPI with a live video stream), so the same screens run on the laptop now and on the Pi touchscreen later.
- **Record nothing.** Matching the privacy decision: process frames live, keep only numbers (reps, times, angles), never save video.

---

## 5. What to demo at each stage

| Demo | Level that's enough |
|---|---|
| Session flow and instructions with older adults | 0 |
| "It counts my chair stands and times my TUG" | 1 |
| Shutter opens on "Hey Renou", closes when done | 3 (or 1 with a manual flap) |
| Seat height, joint angles and sway in real units | 2 or 3 |
| Calibration walk feeding Ato (simulated) | 3 |
| Standalone device on a table, no laptop | 4 |

## Sources checked (5 Dec 2026)

- MediaPipe Pose Landmarker (Python): https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker/python
- Record3D library (macOS, Linux, Windows; USB streaming; LiDAR and TrueDepth): https://www.github.com/marek-simonik/record3d
- DepthAI v3 install: https://docs.luxonis.com/software-v3/depthai/
- pyorbbecsdk supported platforms (no macOS listed): https://orbbec.github.io/pyorbbecsdk/source/1_overview/Support_platform.html
- openWakeWord: https://raw.githubusercontent.com/dscripka/openWakeWord/HEAD/README.md
- OAK-D Pro price: https://shop.luxonis.com/products/oak-d-pro (from the sensor-stack doc)

Not checked: Record3D's in-app purchase price, Kinect v1 on Apple Silicon, and small-part prices (Arduino, servo, mic, webcam).

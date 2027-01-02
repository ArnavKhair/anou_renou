# Renou Level 1 (a Mac, and a TV if there is one)

Code for Level 1 in `renou-prototyping-approaches-2026-12-05.md`. One full Renou session on a Mac:
wake word or button → "are you on your own today?" → "would you like to hold on to your chair?" → with a helper, lift a hand → sit and stand once → the exercises → results →
back to the clock. Nothing is saved except numbers, that something happened, such as a dizzy spell, and from the setting up whether a doctor or a chair comes first.
The one exception is **test mode**, below: only for the team, and it records video and sound.

**Renou is used by talking to it (1 Jan 2027).** The buttons are there for when that doesn't work. Nothing on the TV can be clicked.
- **Renou asks for words.** "Say yes or no." Only if that doesn't work does it say which button does the same. The TV shows what can be said, in quotes, with a small ring beside it for the button.
- **Nobody has to say it exactly.** "Can we stop, please" is "stop", and after a question "no, my daughter's here" is a no. While someone exercises, only a short, clear command counts, so chatting doesn't skip anything. What counts when is in `understand.py`.
- **Three teal bars say it's listening,** and they move while it hears someone.
- **"What can I say?"** works at any time. Renou reads out the choices of that moment.
- **Without a microphone** everything turns round: Renou and the TV talk about the buttons, and it says so if the microphone stops in the middle.
- One thing is still only a click: starting the next session (below).

| Say (once a session has begun) | Does | The button that does the same | Key on the Mac |
|---|---|---|---|
| "Yes"; "Just me"; "With my chair"; "Pause" or "Stop"; "Carry on"; "Start now"; "Keep going"; "Try again"; "I'm all right"; "Done" | Start; the first answer to every question; pause and carry on; end a rest; close the results | Big button, ringed by light | space |
| "Skip"; "That's enough"; "Move on" | Leaves this exercise, or says no to another minute or another try | Skip | `s` |
| "No"; "Someone's with me"; "Without it"; "More rest"; "Help"; "Send" | **Help** all through a session: Renou stops and asks if they're all right. The other answer to a question; 15 more seconds of rest; results to a phone | Plus (+) | `m` |
| "Finish" | Pauses and asks. Saying it again ends the session, and what's done is kept | Stop (■), set apart from the others | Esc |
| "What can I say" | Reads out what can be said now | (none) | |
| "Set up", at the first question | Finds a new place for Renou | Plus, at the clock | `m` |
| "I'm dizzy"; "My chest hurts"; "It hurts"; "I'm out of breath" | At any time: see "When someone isn't well" below | (none) | |
| "Say that again"; "Louder"; "Quieter" | At any time. The loudness is remembered | (none) | |
| "With my chair" or "Without it", in a rest or while paused | Changes to the other session from here on. Giving the chair up is asked about first, and no answer keeps it | (none) | |
| "Foot moved" | For the helper, if there is one, during a balance hold | (none) | `b` |
| (nothing to say) | If Renou got "assisted" wrong: switches it on or off for this exercise, or during a rest the one before | (none) | `h` |

- "Hey Jarvis" starts a session. After that no wake word is needed. More ways to say each command: `ALSO_SAY` in `config.py`.
- The big button is orange, and so is its label on the TV. A small button that does something now is white with a dark edge; the rest fade into the body. The ring round the big button lights up when it does something, and breathes slowly while Renou waits.
- **Without a TV**, one window shows the prototype: a TV on a stand, with Renou in front of it. Click Renou's buttons, or click a
  phrase to stand in for saying it. `f` fills the screen with the TV alone.
- **With a TV**, `--tv` puts the TV picture full screen on it and Renou's buttons in a window on the Mac.

**The camera opens by itself (1 Jan 2027).** Renou is only ever used for exercising, so starting the program is turning it on, and the camera's cover is open from then until it's closed. Nobody is asked to open or shut it.
- The first three sessions, Renou says what the camera is for, and that it keeps only numbers, before its first question. So does the setting up.
- If the camera can't see anything during a session, it pauses, says that something is in front of it, and goes on by itself once that's gone.
- On the Mac there's no motor: the cover only moves in the picture of Renou. **Take any sticky note or slide-on cover off before starting.** The Mac's own green light is on for as long as the program runs.

**On your own, or with someone.** Renou asks this first, every time, and nothing starts until it's answered (after 90 seconds without an answer it goes back to the clock).
"Yes, just me" is the big button, so a stray press gives the more careful session.
- *Someone's with me:* the helper is asked to stay close for balance, turning and reaching, and can say "foot moved".
- *Just me:* balance, turning, reaching and marching are done with the chair in reach, and nothing mentions a helper.
- Balance has three stances. Only the check-up with a helper adds the fourth, standing on one leg, because that needs someone beside them. The result is only compared with others measured the same way.

**Two everyday sessions, and a check-up.** The second question is "Would you like to hold on to your chair today?" The answer picks the session,
so the same person can take the gentler one on a bad day. After an unsteady session, Renou suggests the chair.

| | Exercises, in order | How long, with rests (simulated) |
|---|---|---|
| **Supported:** "With my chair" | arm raise sitting down, 5 easy stands pushing up with the hands, 10 heel raises, balance (3 stances), 10 side steps, 45-second march. Everything standing is done with one hand on the chair | about 10 minutes |
| **Confident:** "Without it" | arm raise, 30-second chair stand, 10 heel raises, balance, 10 side steps, 10 steps back with a hand on the chair, turn on the spot, 1-minute march. The chair stays in reach | about 14 minutes |
| **Check-up:** `--checkup` | the full set of tests, in the table further down, every few weeks. It doesn't ask about the chair | |

- Before they choose, the TV says what the answer changes, and about how long each takes. They can change their mind in any rest or pause; what's done stays done.
- Heel raises, steps and easy stands have a set number and no clock. There's nothing to beat, and stopping early is fine: after 20 quiet seconds Renou says how many it saw and asks if they'd like to do the rest.
- Holding on, the side steps go away from the chair: five, then round to the other side of it for five more.
- **One more minute? (28 Dec 2026)** After the 1-minute march Renou asks if they'd like another. Say "Keep going" or "yes", or press the big button. "That's enough" or Skip ends it. So does silence: it asks again after 15 seconds and gives up 25 seconds later.
  It isn't offered after fewer than 30 steps, and only once. The first minute is always the result, and it's safe once the question comes up: pausing, skipping or finishing after that can't lose it.
  The second minute is saved beside it as `more_steps`. Settings: `STEP_MORE_MIN`, `ASK_AGAIN_S` and `TRY_AGAIN_WAIT_S` in `config.py`; all are first guesses. The 45-second easy march doesn't ask.
- What's in each session, and the order, is `SESSIONS` in `config.py`.
- **Have a physiotherapist look over both sessions before older adults try them.** The choice of exercises follows common home programmes such as Otago, but the mix, order and numbers haven't been reviewed by anyone clinical.

**The next session, and getting harder (31 Dec 2026).** Which session it is, and how much of everything, is in `results/<participant>.plan.json` (`programme.py`).
- **A new session only begins when you click "Start next session"**, in the prototype's window beside the TV. It isn't on Renou or on the TV, it can't be said, and it has no key (except `n` in the `--plain` window).
  Opening the app, or pressing Renou's big button, does the same session again, and the last go is the one that counts. It can be clicked once the session has been done. The panel says what's different this time.
- **What's practised goes up:** easy stands 5 → 6 → 8 → 10, heel raises and side steps 10 → 12 → 14 → 16 → 20, steps back 10 → 12 → 14 → 16, the easy march 45 → 60 → 75 → 90 seconds. With the chair and without it have their own levels.
- **One exercise at a time, and only after it went well twice running:** finished, without a correction and without a helping hand. None go up after a stumble, or when anything was too much.
- **It comes down at once** if something was left unfinished, hurt, or made them stumble. After dizziness, a fall, chest pain or two weeks away, everything comes down a step.
- **What's measured stays the same**, so it can be compared: the 30-second stands, balance, the turn, the 1-minute march and the whole check-up.
- In the rest before it, Renou says "Twelve today, two more than before. Stop whenever you like."
- The steps and the rule are `GOALS` and `UP_AFTER` in `config.py`. They're first guesses: **have a physiotherapist look at them.** In the simulation (`--sim`) nothing is saved, so it always starts at session 1.

**When something isn't finished (30 Dec 2026).**
- **It says what happened, and no more.** A 7-second hold is called 7 seconds, its ring stays part-full, and it gets no tick or chime. Renou says why it stopped the clock.
- **One more try, if they want it.** The everyday sessions ask once, and ask again if there's no answer; after about 40 seconds of silence it moves on. Counted exercises carry on from the number they'd reached. The better of two balance tries is kept. The check-up never offers a second try, because that would change the test.
- **"I need help" is spelled out from then on, until the exercise is over.** At other times the same button says "Help".
- **Setting up only confirms what it saw.** "Perfect" needs to have seen them sit down. If it can't tell, it says "Thank you", and if it was wrong it goes back a step. If standing up doesn't happen, it offers to do the arm raise sitting and leave the rest.

**When someone isn't well (30 Dec 2026).**
- **"Are you all right?"** Renou asks after the plus button, "I'm dizzy" or "It hurts", after a sudden drop that doesn't end on the chair, when someone who should be standing is low down, or when they're gone from the picture.
  The big button or "yes" means fine. Plus or "no" brings up the help screen. No answer: it asks again, then shows the help screen, unless it can see them standing.
- **The help screen** says what to do, for the person alone or for the helper: 911 or an alarm, and don't lift them. **Renou can't phone anyone**, and says so. It speaks at most 5 times, then stays on the TV. If they're standing in front of it again, it asks how they are.
- **"My chest hurts" or "I can't breathe"** goes straight to "Call 911 now". "I'm out of breath" is a rest first, then a question.
- **Dizziness, a chest that hurts or a fall ends the day.** It comes first in the results and in the message to a phone, with no homework and no next date. Next time, Renou asks if they've told their doctor before it begins; "not yet" ends it there.
- **A stumble** leaves that exercise, and the rest are done with the chair. "It hurts" leaves that exercise too, and it isn't given as homework. A stumble is noted even when they say they're fine.
- Before the first exercise it says when to stop and tell it. Health questions belong to the setting up; if nobody did that, the first session says who should see a doctor first.
- **It isn't a fall detector.** It has never been tried with a fall; the numbers come from one recorded session with one stumble. Don't let anyone rely on it.
- At the clock only the wake word is heard, so calling "help" does nothing there. Plus says to call 911.

**One thing at a time (30 Dec 2026).** While they move, Renou gives at most one cue, only after seeing the same thing twice in a row, and says so once when it's better.
There are three: coming down fast from the toes, dropping into the chair, and leaning in a side step. The thresholds are first guesses from one recording.

**Finding a place for Renou (30 Dec 2026).** Once, when it's new, or if Renou or the chair moves: press plus at the clock, or start with `--setup`. After the first time it takes two presses, because someone who needs help may press it too. It never runs by itself.
The person stands, lifts their arms and sits inside an outline, and Renou says the one thing to change. At the end, whoever will use it says "stop", to check that Renou hears them.
Then come **four yes-or-no questions about their health**: chest pain or a heart problem, a bad fall or a blackout, an operation or being told not to exercise, and a frame or a stick. A yes to one of the first three means Renou asks,
before the first session, whether they've told their doctor; "not yet" ends it there. A frame or a stick means the chair is recommended. The answers aren't kept, only those two outcomes. The questions were written for this prototype, not taken from a checked questionnaire.
The code is `onboarding.py`.

**Without a chair, for testing only (28 Dec 2026).** `--no-chair` is for trying Renou out where there's no chair:
`python app.py --no-chair`, or `"./Start Renou.command" --no-chair` from Terminal. Everything is done standing: arm raise, 10 heel raises, balance, 10 side steps, 10 steps back, turn on the spot,
reach forward and the 1-minute march. Set-up is only standing still, facing Renou. It doesn't ask about holding on, and never mentions a chair.
The chair stand, five quick stands, easy stands, short walk and easy march are left out, because they need one. The list is `NO_CHAIR` in `config.py`.
It isn't a session for older adults: there's nothing to hold on to.

**With a helper, Renou follows only the person (27 Dec 2026).** Each has a tracker of their own (`second.py`), and `follow.py` decides who's who.
- **On the TV:** the person's skeleton is white. The helper's is thinner and gray: it's only used to see where they are and whether they help.
- **Lift a hand.** At the start, the person holds one hand up for a second. Renou follows them for the rest of the session. If lifting a hand is hard,
  the helper steps out of the picture for 3 seconds instead.
- **How it keeps hold of them:** where they just were, and the colour of their clothes (six numbers, kept in memory for the session). When it isn't sure, it measures nobody rather than guess.
- **In the way:** if the helper is in front for half a second during an exercise, Renou pauses, asks them to step to one side, and carries on by itself once it can see.
  Balance, turning and reaching repeat only the stance, turn or try that was interrupted; the others start again without the explanation. After 2 restarts of the same exercise it carries on and gives the result low confidence.
- **Lost track** (say both left the picture and they're dressed alike): it asks the person to lift a hand again.
- **Assisted:** Renou decides this by itself from the two skeletons; nobody has to say anything. An exercise is marked when, for half a second, the helper's hand is on the person or the person's hand is on
  the helper. If a hand is out of sight, behind someone's back or inside the other's hand, its place is worked out and it takes a full second. A ring on the TV shows where. Starting again doesn't undo a mark; `h` does.
  Renou says so at the end of the exercise, and the results show "(assisted)". Assisted results are only compared with other assisted ones. The cut-offs under "Sources" are for people doing it by themselves.
- **Where the helper stands:** to one side, never between the person and Renou; just behind the person for reaching; on the far side for the short walk.

**How Renou talks.** Every spoken line, and nearly every caption, is in `lines.py`, in plain English, with a helper and an on-your-own version where they differ.
Change the words there, then run `python setup_models.py` once to record the new ones. It speaks at about 164 words a minute, pauses included, for people who are hard of hearing, and counts aloud in exercises with a set number. The voice is [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M),
an open model that runs on this Mac with no internet. To slow it down, lengthen the pauses (`VOICE_COMMA_S` and `VOICE_PAUSE_S`), not `VOICE_SPEED`:
at 0.7 the voice broke up in the middle of words, which sounded like stuttering. To try another voice, change `VOICE` in `config.py` (`af_bella`, `bf_emma`…) and run setup again.
Lines that never change are recorded once into `voice-cache/`; lines with someone's numbers in them are made on the spot and never saved. Recording all of them again takes a while: there are about 800.

**What's on the TV.** Made to be read from across the room: the smallest words are about 38 pixels high on a 1080p TV, and
nothing important is near the edges, where some TVs cut the picture off.
- The camera fills the screen from set-up to the last exercise, as in Apple Fitness+. Everything else floats in small see-through windows. The dial and the caption are in one column on the left, and move to the right
  if the person stands on the left. Which exercise is top right, the buttons bottom right. The middle, where the body is, stays clear.
- During an exercise the buttons are marks only. When there's something to decide or time to read, they have their names on them.
- A drawn coach shows each movement in a large window while Renou explains it, with nothing to read beside it but the caption. The window then closes down to the dial. The coach holds the starting pose until "Go!", so there's one signal to begin. Starting a little early still counts.
- Colours and typeface are the team's, from their Figma file (`web/brand.css`), flat, no gradients; a test checks it. Warm grays do almost everything, orange 70
  (`#b05215`, "Brown" in the file) is only for the main button, and teal only says Renou is watching or an exercise is done.
- The windows' colour says what's happening from across the room: white = listen, rest or answer, dark = go. While paused, the camera picture fades.
- The dial's outer ring is time. Inside it is what's being measured: how far up you've stood, each arm's angle, sway, turn, reach, distance walked.
- 30 seconds of rest between exercises, shown as a ring with no number counting down. The big button starts sooner; "More rest" adds 15 seconds. Between the two turns it's 12.
- A pause ends the session after 7 minutes, and keeps what's done.
  The camera picture stays up, but Renou stops tracking the body, so there's no skeleton until the next exercise.
  With a helper it still takes a look about 3 times a second, only to keep up with who's who.
- Captions follow the voice one sentence at a time. Soft sounds mark each stand, each full balance hold and each finished exercise.
- **Results** start with one plain sentence, then what got better, one thing to practise and how often, and the next day to do this. Something that got lower is said gently; twice running, it says to mention it to a doctor. After two weeks away nothing is compared. The numbers are beside it, with a small trend line once there's an earlier session measured the same way.
- **Send** shows a square code with the results in it. A phone's camera opens it as a new email, written in their own words with the numbers for a physiotherapist underneath, and the person picks who gets it. Renou sends nothing itself. Apple's own code reader on the Mac read 60 of 60 in a test; it hasn't been tried with a real phone pointed at a TV.

**Only shoulders and hips need to be in view.** If the legs are visible too, Renou uses them for extra
accuracy and confidence, but it never asks for them.

The check-up:

| Space | Exercises, in order |
|---|---|
| `--checkup`, small space | arm raise, balance, stand and sit (chair stand), turn on the spot, five quick stands, reach forward, march on the spot (step test). Balance comes before the legs are tired. The quick stands, turn and reach are left out on a day that's already too much |
| `--space large` (always the check-up) | stand and sit, short walk (Timed Up and Go, 3 m), balance, march on the spot |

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

**Or double-click `Start Renou.command`.** It does the same through Terminal, with the results saved under `guest`. Use it if Renou can't open the camera:
macOS gives camera access to the app that starts Renou, and some apps, such as code editors, can't ask for it.

No camera or mic needed: `python app.py --sim`. Add `--sim-helper` for a helper who gets in the way during arm raise and lends a hand during balance. That shows a simulated person, not you. All the keys are listed in the next section.

If `.venv` is missing or broken, follow the full setup below.

## Test mode: recording it (31 Dec 2026)

For the team, not for general use. It's a sandbox: Renou works as always, but it's all recorded, and the results stay apart from the real ones.

**Double-click `Start Renou (test mode).command`**, or add `--test`: `python app.py --participant P01 --test`. It starts recording as soon as the window is open.
The panel to the left of the TV shows the time, stops the recording and starts another. "Show in Finder" opens the last one. Quitting saves too: leave Terminal open until it says "Saved".

Each recording is in `recordings/MM-DD-YYYY/`, in a folder named after the time it began: one from 8:34 PM on 5 January 2027 is in
`recordings/01-05-2027/20.34/`. A second one in the same minute is `20.34 (2)`. The participant isn't in the name.

| File | What's in it |
|---|---|
| `renou.mp4` | **The one to share.** Renou's window, with its voice, its sounds and the microphone. With `--tv` it's the TV's picture instead |
| `camera.mp4` | The whole camera picture from start to finish, also when the TV wasn't showing it, with the same sound |
| `microphone.m4a` | Only the microphone, for trying the wake word and the commands on |
| `body.jsonl` | The joints, for `--replay`. Only if the recording began at the clock |

- **Only Renou's window is recorded**, never the rest of the screen, so no notifications or other apps. "System audio" is Renou's own voice and sounds, not music or a call.
- It all stays on this Mac, and git ignores the folder. Up to about 50 MB a minute, and a 15-minute session takes about 20 seconds to save.
- Renou doesn't say "never video or sound" in test mode, because that wouldn't be true. Nothing on the TV shows that it's recording, so **tell whoever is in the picture, and ask before sharing**.
- Results go to `recordings/results/`, so test runs don't change anyone's session number or levels. That also means `P01` starts from session 1 here.
- If Terminal is closed or something crashes halfway, the next start in test mode finishes that recording.
- macOS may flash a question about recording the screen. Chrome asks for it, but it isn't needed: recording worked with it turned down.
- It needs Chrome or Edge, and `pip install -r requirements.txt` once more for `av`, which makes the videos.
- **Take off your AirPods, or disconnect them.** The recording, and Renou itself, use the microphone chosen in System Settings → Sound, and earphones hardly hear the room. The panel says which one it is.
- The microphone also hears Renou through the loudspeaker, so in the videos it's turned down while Renou talks (`ROOM` in `tape.py`). Someone who speaks over Renou is quiet there too; `microphone.m4a` keeps everything at full volume.
- With `--sim` there's no camera or microphone, so only the window is recorded. `--no-mic` leaves the microphone out.

## First-time setup and all the ways to run it

```bash
git clone https://github.com/ArnavKhair/anou_renou.git
cd anou_renou
python3.11 -m venv .venv && source .venv/bin/activate     # 3.11 or 3.12
pip install -r requirements.txt
python setup_models.py                  # pose models, voice, wake word, speech model for commands: about 440 MB, once

python app.py --sim                     # 1. no camera: watch a stick figure do a whole session
python pose_source.py --preview         # 2. built-in camera: skeleton + FPS; aim for 15+ fps
python voice.py --test-wake             # 3. does the wake word work on this Mac?
python voice.py --test-commands         #    and the commands?
python app.py --participant P01 --height-cm 165            # 4. the real thing, small space
python app.py --participant P01 --checkup                  #    or the full set of tests, every few weeks
python app.py --no-chair                                   #    or, for testing, everything that needs no chair
python app.py --participant P01 --space large              #    or the tests with a 3 m walk
```

The first time, macOS asks for camera and microphone access for Terminal (or VS Code).
If it doesn't, turn them on in System Settings → Privacy & Security.

**Keys** stand in for the buttons (see the table above). Also `f` = TV full screen, `q` = quit. Something in front of the camera mid-exercise pauses it; with that gone it goes on from there: counted exercises keep their count, timed ones start again.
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
- **Keep the head in the picture when standing.** Heel raises are measured in centimetres, and with the head cut off they were miscounted in tests.
- For the everyday sessions, leave room for a step on both sides of the chair and a clear way round the front of it. The confident session also needs about half a metre of clear floor behind the person for steps back.
- The chair gets held on to, so it must not slide, tip or fold.
- For reaching, the person turns side on and needs room for an outstretched arm.

**Large space**
- Tape line 3 m in front of the chair. Laptop at about hip height, side on to the chair, 4–5 m away.
  It's fine if the walk goes out of the picture. The person turns to face the camera for balance and the step test.

**Both**
- With a helper: they stand to one side of the person, never in front (just behind for reaching, on the far side for the walk). Clothes of a clearly different colour help Renou tell them apart. They say "foot moved" (or press `b`) during balance
  if one does. On your own: the chair goes right beside you, within reach. For user tests, have someone in the room either way. With the feet out of view, Renou can miss that.
- **Camera:** the Mac's built-in camera is the default.
- **Shutter:** none needed. Take any sticky note or slide-on cover off the built-in camera before starting.
- If an iPhone is nearby, macOS offers it as a camera too, and it can take number 0. Renou looks for the
  built-in camera by name, so this shouldn't matter; `pose_source.py --list` shows which one it picked. An iPhone or USB webcam on a
  tripod is still an option (`--camera N`) if the laptop can't sit far enough away.

## Files

| File | What it does |
|---|---|
| `app.py` | Session state machine, main loop, `--sim`, `--record`, `--replay` |
| `pose_source.py` | Camera + MediaPipe Pose Landmarker: the most accurate model on the Mac's graphics chip, or a smaller one if that won't run. Brightness, to notice something in front of the camera. Swap for depth in Level 2/3 |
| `steady.py` | Keeps the tracked body from jumping about: puts swapped left and right limbs back, ignores jumps no body could make, keeps limbs their real length, bridges short gaps, then smooths |
| `second.py` | With a helper: finds them, by painting the first person out of the picture and looking again |
| `follow.py` | With a helper: which body is the person's, whether the helper is in the way, and whether they're giving a hand |
| `lines.py` | Everything Renou says |
| `pose.py` | Keypoint helpers (torso length, facing, arm angle, what's in view) |
| `calibrate.py` | Lifting a hand, if there's a helper. Sitting and standing once, plus facing Renou in a large space |
| `onboarding.py` | Finding a place for Renou, only when asked for |
| `tape.py` | Test mode: records the window, the camera and the sound, and puts them together. The window records itself, in `web/tape.js` |
| `send.py` | Today's results as a square code for a phone |
| `exercises/` | One file per exercise. `base.py` has the shared flow and the confidence rules; `reps.py` has easy stands, heel raises, side steps and steps back; `step_test.py` also has the easy march, and the dual-task march, off by default |
| `voice.py` | Renou's voice: Kokoro, or the Mac's own voice if it isn't downloaded; on the mic, openWakeWord for "hey jarvis", then Vosk for the commands |
| `understand.py` | What someone meant, out of the words that were heard: how loosely they may say it, and when |
| `screen.py` | Decides what the TV says and shows, and which commands work right now, as plain data |
| `web.py` | Sends that and the camera picture to the TV page, and only the words to Renou's buttons. This computer only, at a secret address that changes every run |
| `web/` | The TV: `index.html`, `page.js`, `style.css`, `dial.js` for the dial and `figure.js` for the coach. Renou and the room: `room.html`, `room.js`, `room.css`. Shared: `link.js`, `renou.css`, `brand.css`. `FEED_MODE` in config: `video`, or `skeleton`/`silhouette` for a drawn figure |
| `overlay.py` | The old window (`--plain`) and the camera check |
| `programme.py` | Which session it is, and how much of each exercise: what goes up, what comes down, and when |
| `results.py` | Saves numbers to `results/<participant>.jsonl`, compares with the last session measured the same way. Saved after every exercise, so stopping halfway keeps the ones that are done |
| `chair_check.py` | Optional YOLO chair check; runs only if `pip install ultralytics` |
| `sim.py` | Simulated person for `--sim` and the tests |
| `config.py` | All thresholds, camera index, wake word, exercise list |
| `setup_models.py` | Downloads the models (once) and records Renou's lines (again after changing them) |

## How each exercise decides

"Torso" is the distance from shoulders to hips. It's the ruler for every distance, since legs may be out of view.

- **Sit and stand first:** hip height is stored sitting and standing. If the hips don't rise at least 0.4 torso, the person probably wasn't sitting, so it asks again.
- **Chair stand:** hips crossing 70% of the way from seated to standing height = 1 stand; must drop below 30% before the next. More than halfway up at 30 s counts.
- **Five stands (5x sit-to-stand):** "Go" to the top of the fifth stand. More than 15 s is flagged as "worth discussing" [1]. Replaces Up and Go where there's no room to walk.
- **Up and Go:** "Go" to the first frame seated again, after going at least 1 torso from the chair (or out of view) and coming back. 12 s or more is flagged.
- **Arm raise:** the highest angle each upper arm holds for half a second, out to the side. No cut-off.
- **Balance:** a hold starts after 1 s of stillness. It breaks if the hips shift more than 0.25 torso or the shoulders more than 0.4 for at least 0.2 s, or the helper presses `b`. The next stance only follows a full 10 s.
  *With feet in view:* also breaks if a standing ankle moves more than 0.17 torso or a lifted foot comes down.
- **Easy stands:** the same up and down as the chair stand, five times. Each counts once they're sitting again.
- **Heel raises:** the shoulders and the hips both rise at least 0.055 torso (about 2.5 cm) from the floor, then come back down. Needing both leaves out shrugging, leaning and lifted arms. It can't see that it's the heels doing it.
- **Side steps:** shoulders and hips go at least 0.25 torso (about 12 cm) to one side and come back, so a foot tapped out without any weight on it doesn't count. How many went each way is saved.
- **Steps back:** the person looks at least 3.5% smaller, then their usual size again. That's all one camera can see, so it's shown as "about".
- **Easy march:** counted like the step test, for 45 seconds, with no line for the knees to reach.
- **Turn on the spot:** one circle each way, timed from the shoulders turning away, reversing and coming back. No cut-off.
  It counts from the moment Renou asks for it, so setting off before "Go!" is fine. It ends when they face Renou again, or stop within about 60 degrees of it for a second.
  Which way the nose points side on tells a full circle from going halfway and coming back, which isn't timed.
- **Reach forward:** furthest the hand gets past its starting point; 3 tries, mean of the last 2. If the hips move forward more than 0.35 torso it was probably a step, and that try is repeated. 15 cm or less is flagged [2], only when a height was given.
- **Step test:** 1 minute (`STEP_S`). The clinical version is 2, so its norms don't apply, and counts are never compared with earlier 2-minute ones. One side-to-side swing of the trunk = 1 right step, shown as "about". *With knees in view:* the right knee passing halfway between standing knee and hip, then dropping halfway back = 1 step.

## Confidence

Every saved result has a `method` (`upper_body` or `full_body`), a `confidence` (high, medium or low) and the reason.
They're printed in the terminal; the person only sees "about" on low-confidence numbers.

- `full_body` needs the legs in view for at least 80% of that exercise.
- Chair stands, Up and Go and arm raise reach high confidence from steady shoulder and hip tracking alone. Balance, turning and reaching are medium. Steps counted from sway are low.
- Steps back are always low.
- Results are only compared with earlier ones that used the same method, and holding on is only compared with holding on.

**What it can't tell without the legs:** which balance stance someone is in, small foot movements, whether a lifted foot
touched down, and how high the knees go in the step test. Anyone rocking side to side would be counted as stepping.

## Re-testing without redoing the exercises

`python app.py --participant P01 --record runs/p01-try1.jsonl` saves keypoints only (no images),
with a helper also theirs and the average colour of what each is wearing, plus when Renou was talking. `python app.py --replay runs/p01-try1.jsonl` re-runs the logic on it, so you can
change thresholds and compare. Keep a hand count next to each recording. This replaces the "test clips" idea
in the plan without saving video. Delete `runs/` after the build.

## Tests

`python -m pytest tests -q` runs 430 tests:

- `test_screen.py` (35): the TV, buttons, voice and commands
- `test_steady.py` (7): the steadying
- `test_brand.py` (2): the look: readable whatever the camera puts behind a window, and only the team's colours
- `test_helper.py` (29): a helper in the picture
- `test_sessions.py` (41): the two everyday sessions and their exercises
- `test_no_chair.py` (13): the session without a chair
- `test_one_more_minute.py` (14): the offer of another minute
- `test_unfinished.py` (131): what happens when something isn't finished or someone isn't well, changing about the chair, setting up, results and sending
- `test_programme.py` (28): sessions that only move on when clicked, what gets harder or easier, and the health questions while setting up
- `test_tape.py` (15): test mode: everything on one clock, recordings that were cut off, and that none of it happens without `--test`
- `test_voice_first.py` (43): what someone can say and how loosely, Renou not being taken for a person, and what changes without a microphone
- `test_first_recording.py` (11): what went wrong in the first real recording, 1 January 2027: one microphone for everything, Renou not answering itself, sitting down told apart from leaning in, and a camera that's already open
- `test_layout.py` (5): no text over other text, measured in a hidden Chrome. Skipped without Chrome
- `test_logic.py` (56): logic, with the simulated person: full sessions in both spaces, with and without legs in view; every exercise against a known truth; balance breaks; a step during reaching; quick turns, early ones and ones that stop short; a turn that can't be timed; a jittery camera; standing still not counted as steps; pausing, skipping, and record/replay

These prove the logic follows its rules, not that it matches real people. The plan's real tests
(10 trials per exercise against a stopwatch or hand count, wake word 17/20) are still to do.

## Known gaps

- **"Are you all right?" and the three cues have only been tried with the simulated person and one recording.** Expect both false alarms and misses. Neither has been seen by a physiotherapist. The five design reviews of 30 Dec 2026, including the one for safety, were done by AI critics; they don't count as a clinician's review.
- **Heel raises, side steps and steps back haven't been tried with a real person.** With the real pose model on three 3D-drawn people, heel raises of 3 to 8 cm and side steps of 20 and 35 cm
  were all counted, with none counted by mistake. Steps back were usually right, sometimes one short, and now and then one was counted while someone swayed or bent their knees. Real clothes and a real room will be harder: compare with a hand count first.

- **Following the right person hasn't been tried with two real people.** It was checked with a simulated pair, and with the real pose model on two photos moved
  about in front of each other: over eight scenes the helper was never measured, dressed alike or not. With one walking up to the other, both were seen in every picture. The thresholds under "With a helper" in `config.py` are first guesses.
- **"Assisted" is a first guess that needs real trials.** On photos of real people swayed like video, it found a helper holding someone's hand, and marked none of seven scenes of people standing close without helping.
  It missed two: a hug, where the pose model sees one body, and a close-up without hips, which set-up wouldn't accept. The picture is flat, so a hand held close in front of someone, ready to catch them, can count as touching.
  Record the first sessions with a helper (`--record`), so the `TOUCH` settings can be tuned on them, and correct mistakes with `h`.
- Only one helper. A third person in the picture can confuse it.
- With a helper, each picture takes about 25 to 30 ms, measured without the camera, so there's little time to spare at 30 a second. It leaves about as much memory behind as for one person, because the picture is made smaller first.
- With very heavy camera jitter (about ten times what the real tracker showed), standing still can be counted as steps.

- **Not tried on a real TV yet**, including `--tv` opening the two windows on the right displays. If the TV window opens on the Mac,
  drag it across and press `f`.
- **Voice has only been tried with the Mac's own voices, never with a real person across a room.** With wordings and voices it hadn't been tuned on (1 January 2027), Renou understood
  81% of 236 answers in a quiet room, got 2 of them wrong, and ignored 84 of 88 lines of chat. With a fan's hum and some echo added it understood 50%, and one of the four voices hardly at all.
  The wordings it missed were added afterwards. A speech model five times the size did no better. So write down what people really say, and add it to `ALSO_SAY` in `config.py`. Try it with `voice.py --test-commands`.
- The speech library (Vosk 0.3.44) crashed a few times in a test that made a new recogniser for every sentence. Renou makes one and keeps it, and that ran through four hours of speech without a crash.
- **Renou mostly can't hear someone who talks over it, not even "stop".** Measured on 1 January 2027: of 180 short requests mixed into Renou's own lines, none got through (a whole "hold on please" did once, right at the end of a line).
  Loosening the rules doesn't help: about 1 in 10 would get through, and Renou's own "step" is sometimes heard as "stop". What would help is taking Renou's voice out of the microphone's sound (echo cancellation):
  a first try on this Mac's own speaker made it about 14 dB quieter and let more through, but not "help". It needs to be built properly and tuned on the real TV. Until then: wait for a pause, or use the buttons, which always work.
- "Foot moved" is acted on up to about a second after it's said, so a foot that moves right at the end of a 10 s hold can be missed.
- In the first real recording (1 January 2027) the microphone stopped after 8 seconds, just as the wake word let go of it. Everything now shares one microphone that stays open, and it's opened again if it goes quiet.
  Tried the same evening with the real microphone and loudspeaker: a whole 12-minute session on voice alone was recorded to the end, and nothing Renou said dropped out. The person was simulated, and answered with the Mac's own voices
  from its own loudspeaker. **Not yet tried:** a real person's voice, from across a room, or with the sound coming from a TV.
- The mic is now open during a session, not just while waiting for "hey jarvis". Sound is handled on this Mac and never kept, except in test mode, but tell people. Renou's "Listening" light shows when.
- The new screen has been checked with the simulated person and with a fake camera feeding the real pose software (30 fps, nobody in
  the picture). It hasn't been tried with a real person, or from 2 m away with older adults.
- The steadying was tuned on a made-up body with known joints and one clip of real people walking, not on older adults doing these exercises. The `STEADY_` values in `config.py` are first guesses.
- The skeleton runs up to about 0.07 s behind the picture. That's the price of steadiness; it's too little to matter for the timings here.
- Someone on their own could still fall. The on-your-own version is a design choice for the prototype, not a clinically checked one: have it reviewed before anyone uses it unattended.
- The voice used to crackle when the Mac was busy. It now keeps 0.2 s of sound in hand (`SOUND_RESERVE_S`); if it's ever heard again on a slower Mac, raise that to 0.3.
- The voice's sound is matched to nobody real. One of the parts it uses to work out pronunciation (espeak-ng) has a GPL licence, which matters if Renou is ever sold; the voice itself is Apache 2.0.
- The rest length, the 30 seconds, is a guess. The dial only shows the measurements; it doesn't change them.
- Not tried yet: macOS permission prompts, and the optional chair check (`ultralytics` wasn't installed).
- The check for something in front of the camera looks for a dark or a flat, featureless picture. Try it with your actual sticky note or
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

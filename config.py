"""Every threshold and setting in one place. Change numbers here, then use
`app.py --replay` to see what the change does to a recorded session.

[README] = the value comes from the project README.
[GUESS]  = a starting value chosen when the code was rebuilt. Tune it with real people.
"""

# ---- Session -------------------------------------------------------------
# "small" = laptop 1.5-2 m in front of the person, who faces it. Nothing needs a walk.
# "large" = side on at 4-5 m with a 3 m walk, then facing the camera.
SPACE = "small"                # or `app.py --space large`
# The two everyday sessions, both for the small space. Renou asks "Would you like to hold on to your chair today?":
# yes = "supported", no = "confident". Change what's in them, or the order, here.
SESSIONS = {
    "supported": ["arm_raise", "easy_stand", "heel_raise", "balance", "side_step", "short_march"],
    "confident": ["arm_raise", "chair_stand", "heel_raise", "balance", "side_step", "back_step", "turn", "step_test"],
}
# For trying Renou out where there's no chair: `app.py --no-chair`. Everything here is done standing, with nothing to hold.
NO_CHAIR = ["arm_raise", "heel_raise", "balance", "side_step", "back_step", "turn", "reach", "step_test"]
# The check-up, every few weeks: `app.py --checkup`. The large space only has this one.
# Remove a test by deleting its name. "dual_task" (march, then march while counting) can be added to either.
EXERCISES = {
    "small": ["chair_stand", "arm_raise", "five_stand", "balance", "turn", "reach", "step_test"],
    "large": ["chair_stand", "tug", "balance", "step_test"],
}
RESULTS_SHOW_S = 25.0          # results stay up this long, or until space
REST_S = 15.0                  # [GUESS] rest between exercises; the button starts sooner, M adds the same again
WHO_WAIT_S = 90.0              # [GUESS] no answer to "Is someone with you?" for this long: back to the clock
REPROMPT_S = 12.0              # repeat an instruction if nothing happens

# ---- Camera and feed -----------------------------------------------------
CAMERA = None                  # None = find the Mac's built-in camera; or an index from `pose_source.py --list`
CAMERA_SIZE = (1280, 720)
FEED_MODE = "video"            # "video", "skeleton" or "silhouette" (a drawn figure, no video)
HELPER_SIZE = (960, 540)       # with a helper two people are tracked, in a picture this size: as exact, and half the memory
SCREEN_VIDEO_W = 1120          # the camera picture is shrunk to this for the screen; measuring uses the full one
MIRROR = True                  # show the feed like a mirror (doesn't affect measurements)
POSE_MODEL_BEST = "models/pose_landmarker_heavy.task"   # most accurate; needs the Mac's graphics chip
POSE_MODEL = "models/pose_landmarker_full.task"         # used where that can't run
# On the graphics chip, MediaPipe leaves a picture's worth of memory behind for every person in every picture, and
# macOS stops the program at 16,384 of them, about 9 minutes (half that with a helper). Starting the tracker again (0.4 s) clears them.
# That happens at every rest, at the start of any other step after this many pictures, and at the latest after TRACKER_MAX.
TRACKER_TIDY = 1800            # [GUESS] about a minute
TRACKER_MAX = 6000             # over 3 minutes: longer than any one exercise, so none is interrupted
MIN_VISIBILITY = 0.5           # [GUESS] keypoints below this count as not seen

# Shutter. A dark picture OR a flat one (light glowing through a sticky note) counts as covered.
COVER_BRIGHTNESS = 25.0        # [GUESS] mean grey level, 0-255
COVER_CONTRAST = 12.0          # [GUESS] standard deviation of grey level
COVER_HOLD_S = 0.5             # must stay covered/uncovered this long

# Steadying the tracked body (steady.py). Lower CUTOFF = smoother but laggier; higher BETA = less lag when moving
STEADY_CUTOFF_TRUNK = 1.2      # [GUESS] shoulders and hips, Hz
STEADY_CUTOFF_LIMBS = 1.6      # [GUESS] everything else, Hz
STEADY_BETA = 1.2              # [GUESS] extra Hz for each torso-length per second
STEADY_SPEED_CUTOFF = 3.0      # [GUESS] Hz
STEADY_JUMP = 0.18             # [GUESS] torso-lengths a joint may land from where it was heading, per picture at 30 fps
STEADY_DOUBT_FRAMES = 4        # [GUESS] pictures that must agree before a jump is believed
STEADY_GAP_S = 0.25            # [GUESS] keep showing a joint this long after losing sight of it

# ---- With a helper: following the right person (follow.py) ----------------
# Distances are in torso-lengths. Colours are compared in Lab, where about 2 is the smallest difference anyone sees
HAND_UP = 0.30                 # [GUESS] a hand this far above the shoulders is up
HAND_UP_S = 1.0                # [GUESS] held this long, it says "it's me"
MEET_ALONE_S = 3.0             # [GUESS] if lifting a hand is hard: the only one in the picture for this long
HELPER_LOOK_S = 0.1            # [GUESS] while the helper is out of sight, look for them this often
SAME_BODY = 0.35               # [GUESS] middles closer than this = the same body found twice (second.py)
FOLLOW_SAME_LOOK = 15.0        # [GUESS] clothes this alike can be the same person's
FOLLOW_LOOKS_APART = 12.0      # [GUESS] two people's clothes must differ this much for colour to tell them apart
FOLLOW_CLOSE = 0.9             # [GUESS] the helper's middle this close sideways = they overlap
FOLLOW_UNSURE_S = 1.5          # [GUESS] someone's there but it may not be the person, for this long
BLOCKED_S = 0.5                # [GUESS] the helper in front for this long during an exercise: pause, and do it again
GLANCE_S = 0.3                 # [GUESS] a rest isn't tracked, but with a helper Renou looks this often to keep up with who's who
CLEAR_S = 1.0                  # [GUESS] in clear view this long before going again
REDO_MAX = 2                   # [GUESS] whole exercises are done again at most this often; after that, low confidence
TOUCH = 0.12                   # [GUESS] a hand this close to the other person is on them
TOUCH_S = 0.5                  # [GUESS] ...for this long: the exercise is marked as assisted
TOUCH_HIDDEN_S = 1.0           # [GUESS] ...or this long if one of the hands is out of sight, so it's worked out, not seen
TOUCH_HELD = 0.65              # [GUESS] the helper's raised hand this close to where the person's went out of sight: holding it
TOUCH_ARM_OUT = 25.0           # [GUESS] degrees; an arm nearer to straight down than this is just hanging
TOUCH_DEPTH = 0.30             # [GUESS] bodies differing more in size (this is about a third) are too far apart to touch

# ---- Voice ---------------------------------------------------------------
VOICE = "af_heart"             # try "af_bella" (American) or "bf_emma" (British); then run setup_models.py again
VOICE_SPEED = 0.95             # 1 = normal; a little slower is easier to follow
VOICE_PAUSE_S = 0.32           # breath between sentences
SOUND_RESERVE_S = 0.2          # sound kept ready for the loudspeaker, up to 0.3; raise it if the voice ever crackles
SOUND_IDLE_S = 5.0             # let go of the loudspeaker after this long without a word
VOICE_MODEL = ("models/kokoro-v1.0.onnx", "models/voices-v1.0.bin")
# Only if the natural voice isn't downloaded:
SAY_VOICE = None               # None = system voice; or a name from `say -v '?'`
SAY_RATE = 165                 # words per minute
WAKE_WORD = "hey_jarvis"       # ready-made openWakeWord model
WAKE_PHRASE = "Hey Jarvis"     # how it's written on screen
WAKE_THRESHOLD = 0.5
WAKE_COOLDOWN_S = 2.0
# Once a session has begun, no wake word is needed: say what's written on the TV. The words on the TV are
# also the words on Renou's buttons. These are other ways to say the same thing; `screen.py` decides which
# work when. Every word must be one the speech model knows.
ALSO_SAY = {
    "Just me": ["no", "i'm alone", "on my own", "nobody"],
    "Someone's with me": ["yes", "someone is with me", "i have a helper"],
    "Pause": ["stop"],
    "Carry on": ["continue", "keep going", "start"],
    "Start now": ["start", "i'm ready"],
    "Keep going": ["yes", "yes please", "another minute"],
    "That's enough": ["no", "no thank you", "stop", "i'm done"],
    "Done": ["i'm done", "finish"],
    "Skip": ["skip this", "skip it"],
    "More rest": ["more time"],
    "With my chair": ["yes", "with the chair", "hold on"],
    "Without it": ["no", "without", "without the chair"],
    "Finish": ["finish here", "not now"],
    "Foot moved": ["the foot moved"],
}
COMMAND_MODEL = "models/vosk-model-small-en-us-0.15"
COMMAND_CONFIDENCE = 0.8       # [GUESS] 0-1, for the least certain word
ECHO_S = 2.0                   # [GUESS] ignore a command Renou itself said this recently (the TV's speakers reach the mic)

# ---- Calibration ---------------------------------------------------------
CAL_STILL_S = 1.0
CAL_SETTLE_S = 2.5             # [GUESS] time to sit or stand after the instruction, before looking
CAL_STILL_TOL = 0.10           # [GUESS] movement allowed while "still", torso-lengths
STAND_MIN_RISE = 0.40          # [GUESS] standing hips must be this far above seated, torso-lengths
FACING_MIN = 0.40              # [GUESS] shoulder width / torso that counts as facing the camera

# ---- Every exercise ------------------------------------------------------
# Distances are in torso-lengths (shoulders to hips) because legs may be out of view.
# README values given in leg-lengths were converted at 1 leg = 1.7 torsos.
READY_HOLD_S = 1.0             # hold the start position this long before "Go"
STANDING_TOL = 0.35            # [GUESS] hips this close to their standing height = standing
FACING_AGAIN = 0.70            # [GUESS] share of full shoulder width that counts as facing
LEGS_SHARE = 0.80              # legs must be seen this much of a test for it to count as full body
STEADY_SHARE = 0.95            # [GUESS] joints seen this much = steady tracking
SHAKY_SHARE = 0.80             # [GUESS] joints seen less than this = lower confidence

# ---- 30-second chair stand ----------------------------------------------
CHAIR_S = 30.0                 # [README]
STAND_UP_AT = 0.70             # [README] share of the way from seated to standing
STAND_DOWN_AT = 0.30           # [README]
STAND_HALFWAY = 0.50           # [README] above this at 30 s counts

STRAIGHT_KNEE = 155.0          # [GUESS] degrees; only checked side on with legs in view
CHAIR_NEAR = 1.0               # [GUESS] hips this close to the chair sideways = at the chair

# ---- 5x sit-to-stand -----------------------------------------------------
FIVE_END_AT = 0.90             # [GUESS] the fifth stand ends this far up
FIVE_FLAG_S = 15.0             # EWGSOP2: more than 15 s points to low leg strength
FIVE_MAX_S = 60.0              # [GUESS] give up

# ---- Timed Up and Go (large space) ---------------------------------------
TUG_AWAY = 1.0                 # [README] 0.6 leg-lengths from the chair
TUG_SEATED_AT = 0.20           # [GUESS] rise below this = seated again
TUG_LOST_S = 0.5               # [GUESS] unseen this long after standing = walked out of view
TUG_FLAG_S = 12.0              # [README] STEADI cut-off
TUG_MAX_S = 90.0               # [GUESS] give up

# ---- 4-stage balance -----------------------------------------------------
HOLD_S = 10.0                  # [README]
BALANCE_STILL_S = 1.0          # [README]
BALANCE_STILL_TOL = 0.07       # [GUESS] movement allowed while settling
BALANCE_GET_READY_S = 3.0      # [GUESS] time to move the feet after the instruction
BALANCE_SETUP_MAX_S = 30.0     # [GUESS] can't get into the stance = 0 s
HIP_SHIFT = 0.25               # [README] 15% of leg length
SHOULDER_SHIFT = 0.40          # [GUESS] shoulders sway more than hips without the feet moving
ANKLE_MOVE = 0.17              # [README] 10% of leg length; only with feet in view
BREAK_S = 0.2                  # [README]
FOOT_LIFTED = 0.17             # [GUESS] ankle height difference that counts as one foot up
FOOT_DOWN = 0.085              # [GUESS] below this the lifted foot has come down
BALANCE_LOST_S = 1.0           # [GUESS] can't see the person: restart the stance, don't fail it

# ---- 1-minute step test --------------------------------------------------
STEP_S = 60.0                  # the clinical test is 2 minutes, which was too long for people here, so its norms don't apply
STEP_MORE_MIN = 30             # [GUESS] at least this many steps in that minute, or it just ends: no offer of another
STEP_MORE_WAIT_S = 10.0        # [GUESS] no answer to "one more minute?" for this long after asking = no
KNEE_UP_AT = 0.50              # [README] halfway between standing knee and hip
KNEE_DOWN_AT = 0.25            # [README] halfway back down
# Knees out of view: count side-to-side trunk sway instead
SWAY_SMOOTH_S = 0.10           # [GUESS] irons out camera jitter before counting
SWAY_MIN = 0.05                # [GUESS] smallest side-to-side swing that counts, torso-lengths (about 2.5 cm)
SWAY_SHARE = 0.35              # [GUESS] ...and at least this share of the person's usual swing
SWAY_MIN_PERIOD_S = 0.5        # [GUESS] faster than this isn't marching

# ---- Arm raise -----------------------------------------------------------
ARM_HOLD_S = 0.5               # [GUESS] an angle counts once held this long
ARM_UP = 60.0                  # [GUESS] degrees: the raise has started
ARM_DOWN = 40.0                # [GUESS] degrees: arms are back down
ARM_MAX_S = 20.0               # [GUESS] give up

# ---- Turn on the spot ----------------------------------------------------
TURN_EDGE = 0.90               # [GUESS] shoulder width share where the clock starts and stops
TURN_AWAY = -0.50              # [GUESS] shoulders this far reversed = back to the camera
TURN_NOSE = 0.10               # [GUESS] nose this far to one side of the shoulders, torso-lengths
TURN_STILL_S = 1.0             # [GUESS] standing still this long before setting off = that's how squarely they stand
TURN_END = 0.50                # [GUESS] all the way round, more or less facing Renou again...
TURN_STOP_S = 1.0              # [GUESS] ...and stopped for this long = finished, even if not quite square
TURN_STILL_TOL = 0.08          # [GUESS] change in shoulder width allowed while still
TURN_PAUSE_S = 3.0             # [GUESS] wait before speaking if the turn was lost
TURN_MAX_S = 25.0              # [GUESS] give up

# ---- Functional reach ----------------------------------------------------
REACH_TRIES = 3                # the result is the mean of the last 2
REACH_MAX_REDOS = 2            # [GUESS] extra tries after a possible step
REACH_SIDE_ON = 0.45           # [GUESS] shoulder width share below this = side on
REACH_HOLD_S = 0.3             # [GUESS]
REACH_MIN = 0.08               # [GUESS] torso-lengths before it counts as reaching
REACH_STEP_HIP = 0.35          # [GUESS] hips this far forward = probably a step
REACH_STEP_ANKLE = 0.20        # [GUESS] only with feet in view
REACH_MAX_S = 12.0             # [GUESS]
REACH_FLAG_CM = 15.0           # Duncan 1992: 6 inches or less
TORSO_PER_HEIGHT = 0.288       # shoulder-to-hip share of body height (standard body proportions)

# ---- Heel raises, side steps, steps back and easy stands (reps.py) ---------
# Tried with the real pose model on three 3D-drawn people, 2 to 2.6 m away. Heel raises: 3 cm up measured 0.07, lifting
# both arms up to 0.05, standing still under 0.01. A 20 cm step to the side measured 0.5. A 15 cm step back measured
# 0.04 to 0.06, and swaying hard up to 0.04, so steps back are only ever "about".
REPS = 10                      # Otago: 10 heel raises, 10 steps
EASY_STANDS = 5                # Otago level A: 5 stands with both hands for support
HEEL_UP = 0.055                # [GUESS] shoulders and hips both this much higher = up on the toes (about 2.5 cm)
HEEL_STILL = 0.02              # [GUESS] movement allowed while flat on the floor
SIDE_OUT = 0.25                # [GUESS] shoulders and hips this far to the side = a step (about 12 cm)
BACK_OUT = 0.035               # [GUESS] looking this much smaller = a step back (about 10 cm, from 2 m away)
BACK_STILL = 0.015             # [GUESS]
STEP_STILL = 0.06              # [GUESS] movement allowed between steps
REP_BACK = 0.45                # [GUESS] back to less than this share of how far they went = done
REP_BACK_MAX = 0.6              # [GUESS] ...and nearer than this share of the distance that counts
REP_STILL_S = 1.0              # [GUESS] still this long = this is where they rest
REP_STAYED_S = 4.0             # [GUESS] out for this long and still = they've moved, so start from here
REPS_STOPPED_S = 20.0          # [GUESS] nothing for this long = they've had enough
SIDE_SWAP_S = 3.0              # [GUESS] time to walk round to the other side of the chair

# ---- Easy march ----------------------------------------------------------
SHORT_MARCH_S = 45.0           # [GUESS]

# ---- Dual-task march (off unless listed in EXERCISES) ---------------------
DUAL_S = 30.0                  # [GUESS] length of each half
DUAL_KNEE_UP_AT = 0.30         # [GUESS] a march, not a high knee lift
DUAL_KNEE_DOWN_AT = 0.15       # [GUESS]
DUAL_START_NUMBER = 90

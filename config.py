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
# Asked for the chair halfway, or to go on without it: these are the same exercise with and without, so neither is done twice
TWINS = {"easy_stand": "chair_stand", "short_march": "step_test"}
MINUTES = {"supported": 10, "confident": 14}   # about how long each takes with its rests, from the simulator; shown before choosing
# For trying Renou out where there's no chair: `app.py --no-chair`. Everything here is done standing, with nothing to hold.
NO_CHAIR = ["arm_raise", "heel_raise", "balance", "side_step", "back_step", "turn", "reach", "step_test"]
# The check-up, every few weeks: `app.py --checkup`. The large space only has this one.
# Remove a test by deleting its name. "dual_task" (march, then march while counting) can be added to either.
EXERCISES = {
    "small": ["arm_raise", "balance", "chair_stand", "turn", "five_stand", "reach", "step_test"],      # balance before the legs are tired
    "large": ["chair_stand", "tug", "balance", "step_test"],
}
RESULTS_SHOW_S = 60.0          # results stay up this long after Renou has read them out, or until space
SEND_SHOW_S = 180.0            # ...and this long while someone's getting their phone
NEXT_DAYS = 2                  # "Let's do this again on Friday": every other day, as Otago does
REST_S = 30.0                  # [GUESS] rest between exercises, long enough to sit down for; the button starts sooner
MORE_REST_S = 15.0             # ...and More adds this
FIVE_MIN_STANDS = 5            # fewer than this in 30 seconds: the five quick ones are left out
WHO_WAIT_S = 90.0              # [GUESS] no answer to "Is someone with you?" for this long: back to the clock
REPROMPT_S = 12.0              # repeat an instruction if nothing happens

# ---- When something isn't finished ---------------------------------------
ASK_AGAIN_S = 15.0             # [GUESS] no answer to "another go?" or "another minute?" for this long: ask again, naming the buttons
TRY_AGAIN_WAIT_S = 25.0        # [GUESS] ...and still none for this long after that = no. Renou may be across the room
PRESS_GAP_S = 0.6              # [GUESS] a second press this soon is a shaky hand, not a second wish
HARD_TO_STAND = 3              # [GUESS] about this many times asked to stand up in set-up, and they haven't: offer to stay seated
BEGUN_S = 0.3                  # [GUESS] already lifting before "Go!" for this long: that counts
# "Are you all right?" Checked with one recorded session: a stumble dropped the shoulders 0.35 torso-lengths in half a second.
# Balancing otherwise moved them 0.15 at most, heel raises 0.17 and side steps 0.23. Sitting down: 0.53 to 0.98.
# It isn't a fall detector: it has never been tried with a fall, and someone out of the picture can't be seen falling.
SUDDEN_DROP = 0.30             # [GUESS] shoulders this much lower, torso-lengths...
SUDDEN_S = 0.5                 # [GUESS] ...within this long
LOW_DOWN = 0.60                # [GUESS] or this much lower than standing...
LOW_S = 3.0                    # [GUESS] ...for this long, in something that's done standing
SEAT_BELOW = 0.8               # [GUESS] how far sitting is below standing, torso-lengths, where nobody sat down in set-up
ON_THE_FLOOR = -0.5            # [GUESS] hips this far below sitting, as a share of the way from sitting up to standing
SEATED = 0.45                  # [GUESS] ...and between that and this they've sat down
NAGGED = 2                     # asked to get into place this often without anything happening: time to ask if they're all right
RECHECK_S = 60.0               # [GUESS] they say they're all right, but they aren't up: look again after this
PAUSE_ASK_S = 120.0            # [GUESS] paused this long: say how to go on
PAUSE_END_S = 420.0            # [GUESS] ...and this long: end the session, and keep what's done
SETTLE_S = 1.5                 # [GUESS] after a sudden drop, wait this long to see where they end up: on their chair, or not
SAT_STILL = 0.12               # [GUESS] ...sitting is this still, as a share of the way from sitting to standing, for the last part of it
HELP_TIMES = 5                 # what to do is said this often. After that it stays on the TV, without the voice
BACK_S = 2.0                   # [GUESS] out of sight, and now standing there again for this long: ask them
BREATH_S = 45.0                # [GUESS] "I'm out of breath": ask after this long if it's coming back
LET_GO_S = 25.0                # [GUESS] no answer to "keep your chair?" for this long = keep it
PLUS_AGAIN_S = 30.0            # at the clock, a second press of plus within this long starts the setting up
AWAY_DAYS = 14                 # [GUESS] this long since the last time: welcome them back, and don't compare
FEWER_SHARE = 0.15             # [GUESS] this much less than last time is worth a word. Twice running, worth a doctor
NTH = 5                        # every fifth session, say how many it's been
GONE_S = 4.0                   # [GUESS] or out of sight for this long
CHECK_AFTER_S = 1.5            # [GUESS] still watched for this long after an exercise that ended early
CHECK_AGAIN_S = 8.0            # [GUESS] no answer: ask again
CHECK_GIVE_UP_S = 20.0         # [GUESS] still none: the help screen, unless they're plainly standing there
HELP_AGAIN_S = 20.0            # [GUESS] say what to do again this often
EMERGENCY = "9-1-1"            # where Renou is used. It can't phone anyone: this is only what it says
EMERGENCY_WRITTEN = "911"      # ...and what the TV shows, as it's dialled

# ---- One thing to do better (Coach in exercises/base.py) -------------------
CUE_AFTER = 2                  # [GUESS] it has to happen this many times running
CUE_TIMES = 2                  # each is said at most this often in one exercise
CUE_GAP_S = 6.0                # [GUESS] at least this long between two
CUE_SHOW_S = 4.0               # how long it's on the TV
LEAN_MAX = 24.0                # [GUESS] degrees sideways during a side step. Recorded: 28-40 leaning, up to 18 done well
HEEL_DROP_S = 0.22             # [GUESS] down from the toes faster than this = dropping
SIT_DROP_S = 0.45              # [GUESS] from nearly up to nearly down faster than this = dropping into the chair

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

# Something in front of the camera. A dark picture OR a flat one (light glowing through a sticky note) counts as covered.
COVER_BRIGHTNESS = 25.0        # [GUESS] mean grey level, 0-255
COVER_CONTRAST = 12.0          # [GUESS] standard deviation of grey level
COVER_HOLD_S = 0.5             # must stay covered/uncovered this long
GOODBYE_S = 5.0                # the goodbye stays up at least this long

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
GLANCE_S = 0.3                 # [GUESS] a rest or a pause isn't tracked, but Renou looks this often: to see that nobody's on the floor, and with a helper who's who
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
# Slower than about 0.85 and the voice breaks up inside words, as if it stutters: at 0.7 there were three times as many holes of
# 60 ms or more as at 0.9. So the words are spoken at nearly their own speed, and the time to follow them comes from the pauses
VOICE_SPEED = 0.9
VOICE_COMMA_S = 0.25           # a comma is this much longer than the voice makes it
VOICE_PAUSE_S = 0.7            # breath between sentences
SIM_VOICE_RATE = 13            # characters a second, about as fast as the real voice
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
# Voice is how Renou is used, and the buttons are there for when that doesn't work. Once a session has begun, no wake word
# is needed. What the TV offers can be said as it's written, and these are other ways to say the same thing. `screen.py` decides
# which work when, and `understand.py` takes off the politeness. Every word must be one the speech model knows.
# First, what a word often sounds like to the speech model when it's said by itself. These only count when they're all that was said
SOUNDS_LIKE = {"help": ["helper", "a helper"], "chest pain": ["just pain"], "stop": ["start", "start now"]}
_PARTS = ["knee", "hip", "back", "shoulder", "leg", "foot", "ankle", "neck", "arm", "wrist", "hand", "side"]
ALSO_SAY = {
    "Just me": ["yes", "yeah", "yep", "yes i am", "i'm alone", "on my own", "i'm on my own", "by myself", "i'm by myself", "nobody", "nobody else", "nobody is with me", "no one is with me",
                "nobody is here", "no one is here", "nobody's here", "there's nobody here", "only me", "it's only me", "just myself", "all alone", "i'm all alone", "all on my own",
                "i'm all on my own", "i am alone", "i am on my own", "i live alone", "no one else", "nobody here",
                "no one here but me", "nobody here but me", "i'm here by myself", "i'm here on my own"],
    "Someone's with me": ["no", "nope", "no i'm not", "someone is with me", "someone is here", "someone's here", "i have a helper", "i'm not alone", "i'm not on my own", "is here with me",
                          "is with me", "here with me", "is here", "there's someone with me", "my friend is here", "i've got company", "i have company", "i've got someone here",
                          "i have someone here", "come round", "come over"],
    "Pause": [*SOUNDS_LIKE["stop"], "stop", "stop stop", "stop it", "wait", "wait a minute", "hold on", "hang on", "one moment", "i'm tired", "i need a rest", "i need a break",
              "take a break", "i need to rest", "can i rest", "i need to sit down", "i want to sit down", "can i sit down", "let me sit down", "i have to sit down", "give me a minute",
              "give me a moment", "just a minute", "just a moment"],
    "Stay seated": ["yes", "yeah", "yep", "yes please", "yes it is", "stay sitting", "stay in my chair", "i can't stand", "i can't", "i'd rather sit", "i'll stay sitting", "i'll stay here"],
    "I'll try again": ["no", "nope", "no it isn't", "try again", "i'll try", "let me try", "i can stand"],
    "Louder": ["speak up", "i can't hear you", "a bit louder", "turn it up", "can you speak up", "i can't hear", "can't hear you", "i didn't hear you"],
    "Quieter": ["not so loud", "a bit quieter", "turn it down", "too loud",
                "you're too loud", "you are too loud", "that's too loud", "it's too loud"],
    "Carry on": ["continue", "keep going", "start", "start again", "okay", "i'm ready", "go on", "let's go", "go ahead", "ready", "ready to go", "ready to go on", "i'm ready to go",
                 "i'm ready to go on", "i'm ready to carry on", "let's continue", "resume", "i can go on", "i'm okay now", "i'm all right now",
                 "get started", "let's start", "let's get started", "let's keep going"],
    "Start now": ["start", "i'm ready", "let's go", "go ahead", "next", "carry on", "ready", "ready to go", "ready to start", "i'm ready to go", "i'm ready to start", "ready when you are",
                  "go on", "keep going",
                  "get started", "let's start", "let's get started"],
    "Keep going": ["yes", "yes please", "yeah", "yep", "okay", "sure", "another minute", "one more minute", "one more", "let's do it", "go on", "go on then", "why not", "i'll keep going",
                   "i can do more", "a bit more", "carry on"],
    "That's enough": ["no", "nope", "no thank you", "no thanks", "stop", "i'm done", "leave it there", "not today", "i'm tired", "that's plenty", "i've had enough", "no more",
                      "i'm finished", "not now"],
    "Try again": ["yes", "yes please", "yeah", "yep", "okay", "sure", "again", "one more time", "another go", "have another go", "let's do it", "go on", "go on then", "why not",
                  "try it again", "i'll try again", "let me try again", "i'll have another go", "give it another go", "i'll give it another go", "one more", "one more go"],
    "Move on": ["no", "nope", "no thank you", "no thanks", "stop", "leave it there", "leave it", "that's enough", "not today", "i'm tired", "next", "next one", "next exercise",
                "the next one", "i've had enough", "no more", "i can't", "skip it", "go to the next one"],
    "I'm all right": ["i'm fine", "i'm okay", "okay", "yes", "yeah", "yep", "yes i am", "yes i'm fine", "yes i'm okay", "yes i'm all right", "all right", "i'm good", "i am fine",
                      "i am okay", "don't worry", "yes don't worry", "yes i'm good", "no problem"],
    "I need help": [*SOUNDS_LIKE["help"], "help", "help help", "help me", "please help", "please help me", "i've fallen", "i've fallen over", "i fell", "i fell over", "get help",
                    "call someone", "get someone", "i'm hurt", "i'm not all right", "i'm not okay", "i can't get up", "no i'm not", "i need some help", "i need a hand", "someone help me",
                    "somebody help me", "can someone help me", "call for help", "call an ambulance", "i'm stuck", "not really", "not very well", "no not really", "no i've fallen",
                    "i can't move",
                    "need help"],
    "I'm dizzy": ["i feel dizzy", "i'm feeling dizzy", "i feel unwell", "i don't feel well", "i feel faint", "i feel sick", "i'm going to faint", "i feel funny", "i feel ill",
                  "i'm feeling unwell", "i'm not feeling well", "i don't feel right", "i don't feel good", "my head is spinning", "the room is spinning", "i'm light headed",
                  "i feel light headed"],
    "My chest hurts": [*SOUNDS_LIKE["chest pain"], "chest pain", "i have chest pain", "my heart hurts", "i can't breathe", "i can't get my breath", "pain in my chest", "pains in my chest",
                       "my chest is tight", "my chest feels tight", "pressure in my chest", "my chest is hurting",
                       "my chest"],
    "I'm out of breath": ["i'm breathless", "i need to get my breath back", "let me get my breath back", "i'm short of breath", "i need to catch my breath", "let me catch my breath",
                          ],
    "I fell": ["yes", "yeah", "yep", "yes i did", "yes i fell", "i did"],
    "I didn't fall": ["no", "nope", "no i didn't", "i did not", "i didn't"],
    "It's easier": ["much easier", "yes", "yeah", "yep", "yes it is", "i'm fine", "i'm all right"],
    "Yes": ["yeah", "yep", "yes i do", "yes i have", "i do", "i have"],
    "No": ["nope", "no i don't", "no i haven't", "i don't", "i haven't"],
    "I've told them": ["yes", "yeah", "yep", "i have", "yes i have", "i told them"],
    "Not yet": ["no", "nope", "no not yet", "no i haven't", "i haven't", "no it isn't", "not really"],
    "It hurts": ["that hurts", "it's painful", "that's painful", "this hurts", "i'm in pain", "it's hurting", "it's sore", "my knees hurt", "my feet hurt", "my legs hurt", "my hands hurt",
                 *(f"my {part} {hurts}" for part in _PARTS for hurts in ("hurts", "is hurting", "is sore", "aches")), *(f"pain in my {part}" for part in _PARTS)],
    "Say that again": ["pardon", "what", "what was that", "repeat that", "can you repeat that", "can you say that again", "say it again", "what do i do", "what did you say",
                       "i didn't catch that", "i didn't hear that", "can you repeat", "come again", "sorry what was that", "i don't understand"],
    "What can I say": ["what can i do", "what are my options", "what are my choices", "what should i say", "what do i say"],
    "Go back": ["back"],
    "Send": ["send it", "send it to my phone"],
    "Set up": ["set up", "set me up", "find a new place"],
    "Done": ["i'm done", "that's done", "it's done", "all done", "ready", "i'm ready", "that's it", "i'm finished", "okay"],
    "Skip": ["skip this", "skip it", "skip this one", "skip that one", "i can't do this", "i can't do this one", "i can't", "move on", "next one", "next", "next exercise", "the next one",
             "skip this exercise", "i don't want to", "i don't want to do this", "i don't want to do this one", "not this one", "leave this one", "leave it"],
    "More rest": ["more time", "wait", "hold on", "i'm tired", "a bit longer", "a little longer", "i need more time", "not yet", "i'm not ready", "longer", "a longer rest",
                  "i need a longer rest", "a bit more", "a little more", "another minute", "one more minute", "give me a minute", "give me another minute", "give me more time",
                  "i need another minute", "wait a minute", "not ready",
                  "not ready yet", "i'm not ready yet", "a little more rest", "a bit more rest", "some more rest"],
    "With my chair": ["yes", "yes please", "yeah", "yep", "yes i would", "okay", "sure", "with the chair", "my chair", "can i have my chair", "i want my chair", "keep it", "keep my chair",
                      "hold on", "hold on to my chair", "with it", "i'd like my chair", "i need my chair", "i need the chair", "i'll use my chair", "i'll use the chair", "use the chair",
                      "i'll hold on", "i'd better hold on", "i think so", "yes i think so", "i want to hold on",
                      "like the chair", "like my chair", "like that", "that would be safer"],
    "Without it": ["no", "nope", "no thanks", "no thank you", "without", "without the chair", "without my chair", "go on without it", "i don't need it", "i don't need my chair",
                   "i don't need the chair", "i'll do it without", "do it without", "i can do without", "i'll do without", "i'll manage", "i can manage", "i'll manage without",
                   "i'll try without", "not today", "i don't think so"],
    "Finish": ["finish here", "finish there", "finish for today", "finish now", "not now", "stop for today", "that's enough for today", "i'm done", "i'm done for today", "i'm finished",
               "i'm finished for today", "i've finished", "i've had enough", "i've had enough for today", "that's all for today", "that's it for today", "no more today", "no more",
               "stop here", "stop there"],
    "Foot moved": ["the foot moved"],
}
# Politeness, and the small words people begin with. Left off before looking a command up
POLITE_BEFORE = ["please", "okay", "well", "oh", "um", "right", "and", "can we", "can you", "could we", "could you", "can i", "let's", "let's just", "let me", "i want to",
                 "i'd like to", "i think i'd like to", "i need to", "i have to", "i think", "we can", "just", "i'd like", "i'll", "yes", "no", "hey", "so", "but", "oh no", "oh dear", "i am", "actually", "sorry"]
# Small words that change nothing in between: "I'm a bit dizzy", "I'm very tired"
SOFT = ["a bit", "a little", "a little bit", "very", "really", "quite", "so", "rather", "still"]
# ...and a word by itself often comes back with one of these stuck to it ("is stop", "finish you")
STRAY = ["a", "i", "let", "it", "is", "i'm", "you"]
POLITE_AFTER = ["please", "now", "then", "today", "thank you", "thanks", "for now", "for a moment", "for a minute", "for a bit", "okay", "for today", "thank you very much", "again", "for me", "if you don't mind", "i think", "dear"]
COMMAND_MODEL = "models/vosk-model-small-en-us-0.15"
COMMAND_CONFIDENCE = 0.8       # [GUESS] 0-1, for the least certain word
ANSWER_CONFIDENCE = 0.55       # [GUESS] ...for a plain yes or no, right after a question
MUMBLED = 0.4                  # [GUESS] ...for one word in a phrase of three or more
STOP_CONFIDENCE = 0.6          # [GUESS] ...for "stop": pausing for nothing does no harm
HELP_CONFIDENCE = 0.5          # [GUESS] ...for "help", a chest that hurts and feeling dizzy, where a false alarm is better than a miss
ECHO_S = 1.0                   # [GUESS] ignore a command in a sentence Renou is saying, or said this recently (the TV's speakers reach the
                               # mic). A person's answer takes longer: it's only heard half a second after they've finished it
ECHO_TAIL_S = 0.15             # [GUESS] a word that began sooner than this after Renou stopped was Renou's own, a little late from the TV
MIC_DEAD_S = 3.0               # the microphone is open but hasn't sent anything for this long: open it again
UNCLEAR_TIMES = 2              # "I didn't catch that" at most this often for one question
LOUDNESS = [0.5, 0.75, 1.0, 1.5, 2.2, 3.0]     # "louder" and "quieter" go along these. Loud parts are rounded off, not cut
LOUDNESS_FILE = "voice-cache/loudness.txt"     # remembered here

# ---- Calibration ---------------------------------------------------------
CAL_STILL_S = 1.0
CAL_SETTLE_S = 2.5             # [GUESS] time to sit or stand after the instruction, before looking
SIT_DROP = 0.70                # [GUESS] shoulders this much lower than they've just been = they've sat down. Recorded: over 1.0,
SIT_WITHIN_S = 5.0             # [GUESS] ...and "just" is this long ago at most. Leaning in to the Mac and walking away from it looked like 0.5 to 0.68
SIT_LEGS_S = 2.0               # [GUESS] legs seen standing this recently still count: at the edge of the picture, knees come and go
SEAT_HELD_S = 0.7              # [GUESS] asked to stand up, and instead they're this much lower for this long: that's the seat, and it was wrong before
SIT_THIGH = 0.60               # [GUESS] no such drop, and knees this far below the hips = still standing. Recorded: 0.62-0.80
CAL_STILL_TOL = 0.10           # [GUESS] movement allowed while "still", torso-lengths
STAND_MIN_RISE = 0.40          # [GUESS] standing hips must be this far above seated, torso-lengths
FACING_MIN = 0.40              # [GUESS] shoulder width / torso that counts as facing the camera

# ---- Finding a place for Renou (onboarding.py) -----------------------------
# In picture heights. The outline on the TV is drawn to the middle of these
FIT_TORSO = (0.15, 0.30)       # [GUESS] shoulders to hips: any smaller is too far away, any bigger too close
FIT_HEAD = 0.03                # [GUESS] nose at least this far below the top
FIT_HIPS = 0.90                # [GUESS] hips at least this far above the bottom
FIT_STANDING = (0.42, 0.70)    # [GUESS] hips between these when standing...
FIT_SEATED = (0.58, 0.86)      # [GUESS] ...and between these when sitting
FIT_SIDE = 0.13                # [GUESS] middle of the body this close to the middle of the picture
FIT_HOLD_S = 1.5               # [GUESS] everything right for this long
FIT_ARMS = 100.0               # [GUESS] degrees; arms at least this high to see whether they fit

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
ARM_SOME = 25.0                # [GUESS] degrees: as high as a stiff shoulder may go. Hanging, they're at 10 to 20
ARM_SOME_S = 1.0               # [GUESS] ...and then lowered for this long
ARM_MAX_S = 20.0               # [GUESS] give up

# ---- Turn on the spot ----------------------------------------------------
TURN_EDGE = 0.90               # [GUESS] shoulder width share where the clock starts and stops
TURN_AWAY = -0.50              # [GUESS] shoulders this far reversed = back to the camera
TURN_NOSE = 0.10               # [GUESS] nose this far to one side of the shoulders, torso-lengths
TURN_REST_S = 12.0             # [GUESS] standing still between the two turns, until the room stops moving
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
SHORT_MARCH_S = 45.0           # [GUESS]
# How much of what's practised, from the start to the most, over the weeks (programme.py). One exercise goes up per session, and
# only after it went well UP_AFTER times running. Steps to the side need an even number: half of them each way.
GOALS = {                      # [GUESS] up to about Otago's two sets of ten. Have a physiotherapist look at it
    "easy_stand": [EASY_STANDS, 6, 8, 10],
    "heel_raise": [REPS, 12, 14, 16, 20],
    "side_step": [REPS, 12, 14, 16, 20],
    "back_step": [REPS, 12, 14, 16],
    "short_march": [SHORT_MARCH_S, 60.0, 75.0, 90.0],              # seconds
}
HOLDABLE = ("heel_raise", "side_step", "back_step", "short_march")      # with a hand on the chair or without: each has its own level
UP_AFTER = 2                   # [GUESS] the usual rule of thumb: twice running before more is added
REP_TAKES_S = 3.0              # [GUESS] about how much longer one more takes, for "about 10 minutes"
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
SIDE_SWAP_S = 3.0              # [GUESS] time to walk round to the other side of the chair, at least
SIDE_SWAP_MAX_S = 60.0         # [GUESS] ...and at most
REMIND_S = 8.0                 # [GUESS] no more of them for this long: say what to do again

# ---- Dual-task march (off unless listed in EXERCISES) ---------------------
DUAL_S = 30.0                  # [GUESS] length of each half
DUAL_KNEE_UP_AT = 0.30         # [GUESS] a march, not a high knee lift
DUAL_KNEE_DOWN_AT = 0.15       # [GUESS]
DUAL_START_NUMBER = 90

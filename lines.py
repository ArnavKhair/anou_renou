"""Everything Renou says. Change the words here and nowhere else, then run `python setup_models.py` so the new
lines are ready to play straight away.

How Renou talks: like a calm friend who does this with you. Short sentences, one thing at a time, everyday words.
It says why, it doesn't hurry anyone, and it never makes a fuss about a low number.

Each sentence is also a caption on the TV, so keep it under about 100 characters.
Where there are two versions, HELPER is for someone who has a person with them and ALONE for someone who doesn't.
HOLDING is for someone who's holding on to their chair today, whoever is there, and FREE for someone who isn't.
NO_CHAIR takes the place of a version that mentions the chair, when testing without one (`--no-chair`).
Talking is how Renou is used, so it asks for words. It names a button only when words haven't worked, or when the microphone
is off: those versions are in PRESS."""
import re

import config as C

HELPER, ALONE = "helper", "alone"
HOLDING, FREE = "holding", "free"            # holding on to the chair today, or not
NO_CHAIR = "no_chair"


def welcome(back=False, new=False, taped=False):
    """Hello, what Renou does with what it sees if they're new, and the first question."""
    hello = WHO_BACK if back else WHO
    return hello.replace(_ALONE, f"{WATCHING_TAPED if taped else WATCHING} {_ALONE}") if new else hello


def pick(text, alone, hold=False, chair=True):
    """The right version for whether someone's there, whether they're holding on, and whether there's a chair at all."""
    if not isinstance(text, dict):
        return text
    if not chair and NO_CHAIR in text:
        return text[NO_CHAIR]
    if hold and HOLDING in text:
        return text[HOLDING]
    return text[FREE] if FREE in text else text[ALONE if alone else HELPER]


def fill(text, n):
    """With today's number in it."""
    for name, value in (("n", number(n)), ("half", number(n // 2))):
        text = text.replace("{%s}" % name, value).replace("{%s}" % name.capitalize(), value.capitalize())
    return text


def split(text):
    """Sentences. Each is spoken, and shown, by itself."""
    return re.split(r"(?<=[.!?])\s+", text.strip())


# ---- Hello ---------------------------------------------------------------
# Asked again, it's "say yes or no". Only after that does Renou say which button is which: not everyone can read the TV
YES_OR_NO = "Say yes or no."
YES_OR_NO_PRESS = "The big button is yes, and plus is no."
_ALONE = "Are you on your own today?"
WHO = f"Hello, it's good to have you here. {_ALONE}"
WHO_BACK = f"Welcome back, it's good to see you. We'll take it gently. {_ALONE}"      # after a couple of weeks
# The camera is open as soon as Renou is on, so the first few times it says what it's for before it asks anything
WATCHING = "I'll watch you move, and listen for a few words. I only keep numbers, never video or sound."
WATCHING_TAPED = "I'll watch you move, and listen for a few words. This is a test, so there may be a recording."      # test mode
WHO_AGAIN = f"{_ALONE} {YES_OR_NO}"
WHO_ALONE = {
    ALONE: "Just you, then.",
    NO_CHAIR: "Just you, then. Take it gently, and stop whenever you like."}
WHO_HELPER = "The two of you, then. Ask them to stay close."
CHECKUP_ALONE = "The check-up is safest with someone beside you. Say finish if you'd rather wait for them."
LEFT_FIVE = "We'll leave the five quick stands for another day."
LEFT_TURN = "We'll leave the turn and the reach for a day when someone's with you."
SUPPORT = "Would you like to hold on to your chair today? It's gentler, and you can change your mind any time."
SUPPORT_WOBBLY = "After last time, I'd hold on to your chair today. Shall we do that?"
SUPPORT_GENTLE = "I'd hold on to your chair today, to begin gently. Shall we do that?"      # because of what they said when setting up
SUPPORT_AGAIN = f"Would you like to hold on to your chair? {YES_OR_NO}"
SUPPORT_YES = "With your chair, then."
SUPPORT_NO = "Without holding on, then. Keep the chair in reach."
# They've changed their mind halfway
SWITCH = {HOLDING: "Of course. From here on, you'll have your chair to hold.",
          FREE: "All right, without holding on from here. Keep the chair in reach."}
# Giving the chair up is asked twice, because "no, thanks" can mean anything
LET_GO = "Without your chair it's a little longer, and harder. Keep it, or go on without it?"
LET_GO_NOW = "Keep it, or go on without it?"
KEEP = "With your chair, then."
WOBBLED = "That was a wobbly one, so let's use your chair from here."
SUGGEST_CHAIR = "If you'd like to hold on from here, ask for your chair."
THANKS = "Thank you, that's better."
# The first time only: the two words that matter most
FIRST_TIME = "Just talk to me. If you say stop, I'll stop. If you say help, I'll tell you what to do. If I don't hear you, use my buttons."

# The first time of all, if nobody went through the setting up, where Renou asks about their health
DOCTOR_FIRST = ("One more, as it's your first time. "
                "See your doctor first if you've had a blackout, a bad fall, chest pain, or an operation lately. "
                "If you use a walking frame, keep it for walking. "
                "Here, hold a heavy chair instead, and never pull yourself up on the frame.")
# They were told to see a doctor before the next time, and this is the next time
DOCTOR_ASK = {"chest": "Last time your chest or your breathing wasn't right. Have you told your doctor?",
              "fall": "Last time you'd been down on the floor. Have you told your doctor?",
              "dizzy": "Last time you felt dizzy or unwell. Have you told your doctor?",
              "health": "When we set up, something came up that your doctor should know. Have you told your doctor?"}
DOCTOR_AGAIN = f"Have you told your doctor? {YES_OR_NO}"
DOCTOR_YES = "Good. Then we'll take it gently."
DOCTOR_NO = "Let's wait until you have. I'll be here."

# Someone who isn't up to standing. The arms can be done sitting down
SEATED = "Is standing hard today? If it is, we can stay in your chair."
SEATED_AGAIN = f"Shall we stay in your chair today? {YES_OR_NO}"
SEATED_YES = (f"That's fine. You can stay right where you are. If this is new for you, call your doctor today. "
              f"If your face, arm or speech is different too, call {C.EMERGENCY}.")
SEATED_NO = "All right. There's no hurry."
# It heard them, but not what. The first time it says what it's listening for, and the second time the buttons are the way out
UNCLEAR = "Sorry, I didn't catch that."
YES_OR_NO_AGAIN = "Was that a yes, or a no?"
SAY_DONE, SAY_FINISH, SAY_KEEP = "Say done when you're ready.", "Say finish, or carry on.", "Say keep it, or without it."
SKIP_PRESS = "The big button is yes, and skip is no."
HELP_PRESS = "The big button is yes, and plus is for help."
GO_ON_PRESS = "The big button goes on."
KEEP_PRESS = "The big button keeps it."
LOUDNESS = "Is this better?"

# Every session, before anything else
STOP_IF = "If your chest hurts, you feel faint, or you can't get your breath, sit down and tell me."
STOP_IF_SEATED = "If your chest hurts, you feel faint, or you can't get your breath, stop and tell me."

# ---- Getting set up ------------------------------------------------------
SIT = {"front": "Shoes on, floor clear, and take a seat facing me. Use a heavy chair, one without wheels.",
       "side": "Shoes on, floor clear, and take a seat side on to me. Use a heavy chair, one without wheels."}
SAT = "Perfect."
SAT_MAYBE = "Thank you."                      # it couldn't tell, so it doesn't say well done
SIT_WHEN_READY = "Take a seat whenever you're ready."
STILL_STANDING = "It looks like you're still standing. Take a seat whenever you're ready."
STAND = "Now lean forward, push with your hands, and stand up."
STAND_NEW = "Now shuffle forward, with your feet back under your knees. Lean forward, push with your hands, and stand up."
STOOD = "Great. Stand still until you feel steady."
FACE = "Now turn to face me, and stand up tall."
STAND_FIRST = "First, let's get you settled. Stand up tall, facing me, with clear space all around you."     # without a chair
FACED = "That's perfect."
NO_RISE = "I haven't seen you stand up, so I think I got the first part wrong. Let's go back a step."
SIT_AGAIN = "If you're standing now, take a seat facing me, and we'll go on from there."
STAY = "Good. Stay just like that."
# Only with a helper: Renou learns which of the two people to follow
MEET = "First, let me see who's who. Lift one hand up high, and hold it there."
MEET_AGAIN = "Lift one hand up high, and hold it there, so I know it's you."
MEET_BOTH = "Just one of you, please. The person doing the exercises lifts a hand."
MEET_OTHERWISE = "If that's hard, the person with you can step out of the picture for a moment instead."
MET = ("There you are. I'll only follow you now. "
       "The person with you can stay close, to one side, but not between us. "
       "If they give you a hand, that's fine. It'll say so in your results.")
CANT_SEE = "I can't quite see you yet."
NO_SHOULDERS = "I can't see your shoulders. Could you tilt me back a little?"
NO_HIPS = "I can't see your hips. Could you move back a little?"
TURN_TO_ME = "Could you turn to face me?"
UP_WHEN_READY = "Whenever you're ready, stand up for me."

NO_CHAIR_SEEN = "I can't see a chair. Please check that it's in the picture."

# ---- The helper gets in the way, or helps ---------------------------------
TROUBLE = {"blocked": "I can't see you past the person with you. Could they step to one side?",
           "unsure": "I'm not sure who's who. Lift one hand up high for me again?"}
TROUBLE_NOW = {"blocked": "Could the person with you step to one side?", "unsure": "Lift one hand up high"}
AGAIN = "Thank you. Let's do that one again."
ASSISTED = "You had a hand with that one, and that's fine."

# ---- Every exercise ------------------------------------------------------
READY = "Ready?"
GO = "Go!"
MOVE_ON = "That's all right. Let's move on."

# ---- Stopping for a moment, and stopping for the day
PAUSED = "Paused. Say carry on when you're ready."
SHUT = "Something is in front of my camera. Move it away, and we'll go on."
# Not a question: the big button is yes everywhere, and here it carries on
FINISH_ASK = "To finish for today, say finish. To keep going, say carry on."
FINISH_NOW = "Say “finish”, or “carry on”"

# ---- When something isn't finished: say what was, say why it stopped, and leave it up to them
TRY_AGAIN_ASK = "Would you like to give it another go?"
REST_ASK = "Would you like to do the rest, or leave it there?"
ASK_AGAIN = "Yes, or no? The big button is yes, and skip is no. If I don't hear from you, we'll move on."
AGAIN_NOW = "Another go"
ANOTHER_GO = "Let's have another go."
SAW_NONE = "I didn't see that one. That may well be me, and not you."
THERE_IT_IS = "That's the full ten seconds."
STOPPED_MOVED = "You moved to catch yourself, and that's right, so I stopped the clock."
STOPPED_FOOT = "A foot moved, and that's fine, so I stopped the clock."
NEVER_STILL = "I didn't see you settle into that one, so the clock never started."


def held_for(seconds):
    """What a hold came to, in words: never better than it was."""
    whole = int(seconds)
    if seconds < 1:
        return "You held that for just a moment."
    if seconds - whole >= 0.5:
        return f"You held that for nearly {whole + 1} seconds."
    return f"You held that for {whole} {'second' if whole == 1 else 'seconds'}."


def count(n):
    """Counting along, out loud."""
    return f"{number(n).capitalize()}."


def so_far(n, goal):
    return f"That's {n} of {goal}."


# ---- Are they all right? ---------------------------------------------------
# The big button, and yes, always mean that all is well. Silence never does
ALL_RIGHT = "Are you all right?"
ALL_RIGHT_AGAIN = f"Are you all right? {YES_OR_NO} {HELP_PRESS}"      # both ways at once: this is no time to find out one by one
THERE_YOU_ARE = "There you are. Are you all right?"
# Lower than a chair for a while, and up again: a fall, or a shoelace? Only they know
DID_FALL = "Did you fall?"
DID_FALL_AGAIN = f"Did you fall? {YES_OR_NO} {YES_OR_NO_PRESS}"
# After a march it's what should happen, so it isn't an emergency. Not getting it back would be
BREATH = "Sit down and get your breath back. Carry on when you're ready."
BREATH_BACK = "Breathing easier?"
BREATH_AGAIN = f"Is your breathing easier now? {YES_OR_NO} {YES_OR_NO_PRESS}"
STILL_DOWN = "All right. Take your time. I'll ask you again in a minute."
SIT_NOW = "Sit down if you can."
DIZZY = f"{SIT_NOW} {ALL_RIGHT}"
HURTS_TOO = f"{SIT_NOW} We'll leave that one. {ALL_RIGHT}"
HURTS = "Stop there, then. We'll leave that one out today."
STOP_HERE = "We'll stop there for today. Stay sitting until you feel like yourself again."
AFTER_STUMBLE = "Good. Sit down for a moment if you like. We'll leave that one, and go on when you're ready."
AFTER_HURT = "All right. We'll leave that one, and go on when you're ready."
SAT_DOWN = "Good idea, have a rest. Carry on when you're ready, or we can leave this one."
LONG_PAUSE = "I'm still here. Say carry on, or say finish. The big button carries on too."
ALL_RIGHT_YES = "Good. Take your time. We'll go on when you're ready."
ALL_RIGHT_QUIET = "I can see you, so I'll wait here. Carry on whenever you're ready."
# By how they are: on the floor (or there's no telling), still up, or something with their chest or their breath
_CANT = "I can't phone anyone for you."
_WHEN = f"Call {C.EMERGENCY} if they hit their head, take blood thinners, are in bad pain, or can't get up."
HELP = {
    ALONE: (f"Stay where you are, and don't rush to get up. If you wear an alarm, press it. "
            f"Or call {C.EMERGENCY}, or call out to someone near you. {_CANT}"),
    HELPER: f"Stay where you are. Could the person with you come over? Please don't lift them. {_WHEN} {_CANT}"}
HELP_UP = {
    ALONE: (f"Sit down now, or hold on to something solid. If you wear an alarm, press it. "
            f"Or call {C.EMERGENCY}, or call out to someone near you. {_CANT}"),
    HELPER: f"Sit down now, or hold on to something solid. Could the person with you come and stay with you? If it doesn't pass, call {C.EMERGENCY}. {_CANT}"}
HELP_CHEST = {
    ALONE: f"Stop, and sit down. Call {C.EMERGENCY} now. If you wear an alarm, press it. {_CANT}",
    HELPER: f"Stop, and sit down. Could the person with you call {C.EMERGENCY} now? {_CANT}"}
HELPS = {"down": HELP, "up": HELP_UP, "chest": HELP_CHEST}
# On the TV, the largest first: what to do, how, and what Renou can't
_911 = C.EMERGENCY_WRITTEN
HELPS_NOW = {
    "down": {ALONE: [f"Call {_911}", "Or press your alarm, or call out to someone near you. Stay where you are.", _CANT],
             HELPER: ["Don't lift them", f"Call {_911} for bad pain, a hit head or blood thinners, or if they can't get up.", _CANT]},
    "up": {ALONE: ["Sit down now", f"Then press your alarm, call {_911}, or call out to someone near you.", _CANT],
           HELPER: ["Help them sit down", f"Stay with them. If it doesn't pass, call {_911}.", _CANT]},
    "chest": {ALONE: [f"Call {_911} now", "Sit down, and stay still.", _CANT], HELPER: [f"Call {_911} now", "Help them sit down, and stay with them.", _CANT]}}
HELP_NOW = HELPS_NOW["down"]

# ---- One thing to do better, said while they do it
CUES = {"lean": ["Smaller steps. Stay tall.", "Put a hand on your chair, and take smaller steps."],
        "drop": "Slower on the way down.",
        "plop": "Sit down slowly, all the way."}
BETTER = "That's it, just like that."

CHAIR = ("Cross your arms over your chest, and keep your feet flat. "
         "When I say go, stand all the way up, feel the chair behind your legs, then sit down slowly. "
         "Do as many as feels right in 30 seconds, at your own pace.")
CHAIR_SIT = "Have a seat, and we'll begin."
CHAIR_NOW = "Stand all the way up, then sit back down"
CHAIR_WAITING = "Whenever you're ready, stand up tall."
CHAIR_CHEER = "That's it. Nice and steady."
CHAIR_LAST = "Ten seconds left."


def chair_done(n):
    return f"And that's time. You did {n}. Nicely done." if n else "And that's time. That one's hard today, so we'll leave it."


FIVE = ("Sit down again, cross your arms, and keep your feet flat. "
        "When I say go, stand up and sit down five times, as quickly as feels safe.")
FIVE_LAST = "One more!"
FIVE_STOPPED = "Let's leave it there. That one's hard today."


def five_done(seconds):
    return f"That's five, in about {seconds:.0f} seconds. Well done. Get your breath back."


_ARMS = "When I say go, lift both arms out and up, as high as feels good, then lower them slowly. One arm is fine too."
ARMS = f"Let's warm up your arms. Stay where you are, facing me. {_ARMS}"
ARMS_SEATED = f"Let's warm up your arms. Sit down again, and sit up tall. {_ARMS}"
ARMS_STAY = f"Let's warm up your arms. Sit up tall, facing me. {_ARMS}"            # they never stood up
ARMS_READY = "Face me, and let your arms hang by your sides."
ARMS_NOW = "Lift your arms out and up, then slowly lower them"
ARMS_DONE = "Good. Let your arms relax."
ARMS_SOME = "That's as high as feels good today. Let your arms relax."

# ---- Set numbers, nothing to beat. {n} is how many today, and {half} half of that: it goes up over the weeks (programme.py)
REPS_HALFWAY = "{Half}. That's halfway."
REPS_STOPPED = "Let's leave it there. That was good work."

EASY = ("Shuffle forward, with your feet back and your hands on the seat beside you. "
        "When I say go, lean forward and push up to standing. "
        "Feel the chair behind your legs, then sit down slowly. "
        "We'll do that {n} times. There's no clock, so take all the time you want.")
EASY_NOW = "Push up to standing, then sit down slowly"
EASY_DONE = "That's all {n}. Your legs did well there."

HEELS = {
    HOLDING: ("Stand facing me, beside your chair, with one hand on its back. "
           "When I say go, rise up on your toes, wait a moment, and come down slowly. "
           "We'll do {n}. Small ones are just as good."),
    FREE: ("Stand facing me, with your chair in reach. "
           "When I say go, rise up on your toes, wait a moment, and come down slowly. "
           "We'll do {n}. Try them without holding on, but hold on if you wobble."),
    NO_CHAIR: ("Stand facing me, with your feet a little apart. "
               "When I say go, rise up on your toes, wait a moment, and come down slowly. "
               "We'll do {n}. Small ones are just as good.")}
HEELS_NOW = "Up on your toes, then slowly down"
HEELS_WAITING = "Whenever you're ready, lift both heels off the floor."
HEELS_DONE = "That's {n}."
HEELS_DONE_NEW = "That's {n}. Strong ankles help you catch yourself."

SIDE = {
    HOLDING: ("Stand facing me, beside your chair, with one hand on its back. "
           "When I say go, take a small step out, away from the chair. Put your weight on it, then step back in. "
           "We'll do {half} like that, and then change sides."),
    FREE: ("Stand facing me, with room for one step each way, and your chair just past that. "
           "When I say go, take a small step out to your right. Put your weight on it, then step back in. "
           "Then the same to your left. We'll do {n} altogether."),
    NO_CHAIR: ("Stand facing me, with clear space on both sides. "
               "When I say go, take a small step out to your right. Put your weight on it, then step back in. "
               "Then the same to your left. We'll do {n} altogether.")}
SIDE_NOW = {HOLDING: "Step out, away from the chair, then back in", FREE: "Step out to one side, back in, then the other side"}
SIDE_WAITING = "Whenever you're ready, take one step out to the side."
SIDE_SWAP = ("Now go round to the other side of your chair, and put your other hand on it. "
             "If that hand isn't strong enough, say skip. {Half} is plenty.")
SIDE_SWAP_NOW = "Change to the other side of your chair, then face me"
SIDE_DONE = "That's {n}."
SIDE_DONE_NEW = "That's {n}. Side steps are good practice for your balance."

BACK = {
    HELPER: ("Stand beside your chair, with one hand on its back, and clear floor behind you. "
             "When I say go, step back with one foot. Put your weight on it, then step forward again. "
             "Then the same with the other foot. We'll do {n} altogether."),
    ALONE: ("Stand beside your chair, with one hand on its back, and clear floor behind you. "
            "When I say go, step back with one foot. Put your weight on it, then step forward again. "
            "Then the same with the other foot. We'll do {n} altogether."),
    NO_CHAIR: ("Stand facing me, with clear floor behind you. "
               "When I say go, step back with one foot. Put your weight on it, then step forward again. "
               "Then the same with the other foot. We'll do {n} altogether.")}
BACK_NOW = "One foot back, weight on it, then forward again"
BACK_WAITING = "Whenever you're ready, take one step back."
BACK_DONE = "That's about {n}. Very nice."

BALANCE = {
    HOLDING: ("Stand facing me, right beside your chair, with one hand on its back. "
               "We'll hold three ways of standing, ten seconds each. "
               "If you feel steady, let your hand hover just above the chair."),
    HELPER: ("Stand facing me, right beside your chair, with someone at your other side. "
               "We'll hold four ways of standing, ten seconds each. "
               "If you wobble, step or grab the chair. That's always right."),
    ALONE: ("Stand facing me, right beside your chair, so you can hold on any time. "
               "We'll hold three ways of standing, ten seconds each. "
               "If you wobble, step or grab the chair. That's always right."),
    NO_CHAIR: ("Stand facing me, with clear space all around you. "
               "We'll hold three ways of standing, ten seconds each. "
               "If you wobble, take a step. That's always right.")}
STANCES = ["Put your feet side by side, so they're touching.",
           "Now slide one foot half a step forward, with your feet still touching.",
           "Now put one foot right in front of the other, heel to toe, as if you're on a line.",
           "Last one. Stand on one leg, with the other foot just off the floor."]
STAND_FACING = "Stand up and face me, whenever you're ready."
HOLD = "And hold."
HOLD_NOW = "Steady, and keep breathing"
HOLD_HALF, HOLD_NEARLY = "Halfway.", "Three more seconds."
HELD = ["Ten seconds. That's the full time.", "That's ten again.", "And that's ten."]
LOST_YOU = "I lost sight of you for a moment. Let's do that one again."
BALANCE_AGAIN_ASK = {FREE: "Would you like another go? You can hold your chair this time.", HOLDING: "Would you like to give it another go?",
                     NO_CHAIR: "Would you like to give it another go?"}
BALANCE_ALL = "That's all of them. Really well done."
BALANCE_STOP = "We'll stop balancing there for today."

TURN = {
    HELPER: ("Stand facing me, close enough to touch your chair, with someone at your other side. "
             "If turning makes you dizzy, say skip. "
             "Go all the way round, until you're facing me again. Use lots of small steps, and lift your feet."),
    ALONE: ("Stand facing me, close enough to touch your chair. "
            "If turning makes you dizzy, say skip. "
            "Go all the way round, until you're facing me again. Use lots of small steps, and lift your feet."),
    NO_CHAIR: ("Stand facing me, with clear space all around you. "
               "If turning makes you dizzy, say skip. "
               "Go all the way round, until you're facing me again. Use lots of small steps, and lift your feet.")}
TURN_SIDE = {"right": "To your right first. Ready?",
             "left": "And now to your left. Ready?"}
TURN_NOW = {"right": "Turn to your right, all the way round", "left": "Turn to your left, all the way round"}
TURN_REST = "Good. Stand still, until the room has stopped moving."
TURN_REST_NOW = "Stand still for a moment"
TURN_MISSED = "I missed the timing on that one, but that's fine. Stand still, until the room has stopped moving."
TURN_DONE = "Well done. That's both ways."
TURN_UNTIMED = "Well done. I couldn't time those, so we'll leave them out."

REACH = {
    HELPER: ("Stand side on to me, with your chair close enough to grab. Have someone beside you, a little in front. "
             "Lift one arm straight out in front, at shoulder height. "
             "When I say reach, lean forward as far as feels safe, then come back up. Keep your feet where they are."),
    ALONE: ("Stand side on to me, with your chair close enough to grab. "
            "Lift one arm straight out in front, at shoulder height. "
            "When I say reach, lean forward as far as feels safe, then come back up. Keep your feet where they are."),
    NO_CHAIR: ("Stand side on to me, with clear space in front of you. "
               "Lift one arm straight out in front, at shoulder height. "
               "When I say reach, lean forward as far as feels safe, then come back up. Keep your feet where they are.")}
REACH_SIDE_ON = "Turn side on to me, so I can see you reach."
REACH_ARM = "Hold one arm out in front of you."
REACH_AGAIN = "Good. And again, arm out in front."
REACH_STEPPED = "I think your feet moved, so let's do that one again. Arm out in front."
REACH_HELP = "Stand side on to me, with one arm straight out in front."
REACH_CUE = "And reach."
REACH_ARM_NOW = "One arm straight out in front, at shoulder height"
REACH_NOW = "Reach forward, keep your feet still, then come back"
REACH_DONE = "Well done. Let your arm relax."
REACH_STOPPED = "Let's leave that one there. You can relax."

STEPS = {
    HELPER: ("Stand facing me, with your chair in reach. "
             "When I say go, lift your knees one after the other, about halfway to your hips. "
             "We'll keep going for one minute. Slow down, sit down or hold on any time you like."),
    ALONE: ("Stand facing me, with your chair in reach. "
            "When I say go, lift your knees one after the other, about halfway to your hips. "
            "We'll keep going for one minute. Slow down, rest or hold on any time you like."),
    NO_CHAIR: ("Stand facing me. "
               "When I say go, lift your knees one after the other, about halfway to your hips. "
               "We'll keep going for one minute. Slow down or rest any time you like.")}
MARCH = ("Stand facing me, beside your chair, with one hand on its back. "
         "When I say go, lift your knees one after the other, as high as feels comfortable. "
         "We'll go for {time}, and you can stop any time you like.")
_MARCH_TIME = {45: "less than a minute", 60: "a minute", 75: "a little over a minute", 90: "a minute and a half"}
def march(seconds):
    return MARCH.replace("{time}", _MARCH_TIME.get(seconds, f"about {seconds:g} seconds"))


STEPS_NOW, STEPS_LINE = "March on the spot, knees up", "March on the spot, knees up to the line"
STEPS_CHEERS = {30: "Thirty seconds to go. Nice rhythm.",
                10: "Nearly there. Ten more seconds."}      # seconds left: what to say


# Only after a good first minute. No answer means no
STEPS_ASK = "If you can still talk easily, would you like one more minute?"
STEPS_MORE = "All right. The same again, at your own pace."
STEPS_ENOUGH = "That's plenty for today. Well done."


def steps_done(n, about, again=False):
    if not n:
        return "And stop. I didn't manage to count any steps that time."
    return (f"And stop. That was {'another ' if again else ''}{'about ' if about and not again else ''}{n} "
            f"{'step' if n == 1 else 'steps'} with each leg. Great work.")


TUG = {
    HELPER: ("This one's a short walk. When I say go, stand up and walk to the line, at your normal pace. "
             "Turn around, come back, and sit down again. "
             "The person with you can walk along, on the far side, so I can still see you."),
    ALONE: ("This one's a short walk. When I say go, stand up and walk to the line, at your normal pace. "
            "Turn around, come back, and sit down again.")}
TUG_OUT, TUG_BACK = "Walk to the line, turn, and come back", "Walk back and sit down"
TUG_STOPPED = "Let's leave that one there. I couldn't time it."


def tug_done(seconds):
    return f"Well done. That took about {seconds:.0f} seconds."


DUAL = "Now an easy march on the spot, facing me, at your own pace. Start when I say go."
DUAL_NOW, DUAL_COUNT_NOW = "March at your own pace", "March and count back by threes, out loud"
DUAL_COUNT = "Good. Now the same again, counting back by threes from ninety, out loud. Ready?"
DUAL_DONE = "And stop. Thank you, that's a tricky one."

# ---- In between and at the end -------------------------------------------
# What comes next, said in the rest before it, or on the way when there's no rest. The explanation doesn't say it again
NEXT = {"face": "Next, a few things standing up.",
        "chair_stand": "Next, standing and sitting, for your legs.",
        "five_stand": "Next, five quick stands.",
        "tug": "Next, a short walk.",
        "arm_raise": "Next, something gentle for your arms.",
        "balance": "Next, your balance.",
        "turn": "Next, a slow turn on the spot.",
        "reach": "Next, how far you can reach.",
        "step_test": "Next, a march on the spot.",
        "dual_task": "Next, we'll march and count.",
        "easy_stand": "Next, standing up, with your hands to help.",
        "heel_raise": "Next, up on your toes, for your ankles.",
        "side_step": "Next, a few steps to the side.",
        "back_step": "Next, a few steps back.",
        "short_march": "Last one, an easy march."}


def coming_up(name, change=None):
    """What's next, and what's different about it since last time. `change`: (last time, today)."""
    if not change:
        return NEXT[name]
    was, now = change
    if name == "short_march":
        how = "It's a little longer today." if now > was else "It's a little shorter today."
    else:
        how = f"{number(now).capitalize()} today, {number(now - was)} more than before." if now > was else f"{number(now).capitalize()} today, a little less, so it stays comfortable."
    return f"{NEXT[name]} {how}" + " Stop whenever you like." * (now > was)


RESULTS_NONE = "We'll leave it there today. Starting is what counts."
SEND = "Point your phone's camera at the square, and it'll open a message with today's results. You choose who gets it."
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
# Under the clock
TODAY = "Today's the day we planned."
READY_WHEN_YOU_ARE = "Ready when you are."
ANY_DAY = "A few gentle movements, to keep you steady."
# The last thing it says. The camera's cover isn't mentioned: it opens when Renou is turned on, and shuts when it's turned off
GOODBYE = "That's us done for today. See you next time."
GOODBYE_LATER = "That's us done for today. Take care of yourself."
GOODBYE_SETUP = "That's the setting up done. I'm ready when you are."
# The plus button at the clock. Someone who needs help may well press it too
PLUS_AT_CLOCK = f"I can't phone anyone for you. If you need help, call {C.EMERGENCY}. To set me up in a new place, press plus again."
PLUS_AT_CLOCK_NOW = f"Need help? Call {C.EMERGENCY_WRITTEN}. To set me up again, press + once more."


NUMBERS = ("none one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen "
           "nineteen twenty").split()
NUMBERS += [f"{tens}{'-' * bool(n)}{n and NUMBERS[n] or ''}" for tens in ("twenty", "thirty") for n in range(10)][1:]


def number(n):
    return NUMBERS[n] if n < len(NUMBERS) else str(n)


# Something that happened, worth more than any number. After the first three, no homework and no next date
EVENTS = {
    "chest": "Your chest or your breathing wasn't right today. See a doctor before we do this again.",
    "fall": "You were down on the floor today. Tell your doctor before we do this again.",
    "dizzy": "You felt dizzy or unwell today. Tell your doctor before we do this again.",
    "stumble": "It looked like you lost your balance today. That's worth telling your doctor.",
    "pain": "Something hurt today. Rest it for a day or two, and if it still hurts, tell your doctor.",
    "seated": "Standing was hard today. If that's new for you, call your doctor."}
SERIOUS = ("chest", "fall", "dizzy")
DID_SEATED = "You did what you could from your chair today."


def did(done, total, tried=None):
    """The one plain sentence about today. Trying counts: `tried` is how many they did at least part of."""
    tried = done if tried is None else tried
    n = [number(v) for v in (done, tried, total)]
    if done >= total:
        return "You did every exercise today."
    if not tried:
        return "You made a start today."
    if tried == done:
        return f"You did {n[0]} of today's {n[2]} exercises."
    finished = f", and finished {n[0]}." if done else " today."
    if tried >= total and total > 1:
        return ("You tried both" if total == 2 else f"You tried all {n[2]}") + finished
    return f"You tried {n[1]} of today's {n[2]}" + (finished if done else " exercises.")


def about_session(checkup, hold, alone, seated):
    """What kind of day it was, kept with the numbers."""
    how = "sitting down" if seated else "holding a chair" if hold else "without holding on"
    return f"{'Check-up' if checkup else 'Everyday session'}, {how}, {'alone' if alone else 'with someone there'}"


# ---- The message to family or a physiotherapist. The person sends it, so it's in their words
ME = {"chest": "My chest or my breathing wasn't right. I'm to see a doctor before I do this again.",
      "fall": "I was down on the floor. I'm to tell my doctor before I do this again.",
      "dizzy": "I felt dizzy or unwell. I'm to tell my doctor before I do this again.",
      "stumble": "I may have lost my balance once. I'll tell my doctor.",
      "pain": "Something hurt, so I'm resting it for a day or two.",
      "seated": "Standing was hard today."}


def my_day(checkup, hold, alone, seated):
    how = "sitting down" if seated else "holding my chair" if hold else "without holding on"
    return f"I did my Renou {'check-up' if checkup else 'exercises'} today, {how}{', on my own' if alone else ', with someone there'}."


def as_me(text):
    """"You tried all six" as they'd say it themselves."""
    return re.sub(r"\byour\b", "my", re.sub(r"\bYou\b", "I", text))


FEWER = {"chair_stand": "Fewer stands than last time. One day doesn't mean much.",
         "step_test": "Fewer steps than last time. One day doesn't mean much.",
         "short_march": "Fewer steps than last time. One day doesn't mean much."}
AFTER_A_BREAK = "It's normal to do a little less after a break."


def nth(n):
    return f"That's {number(n)} sessions now."


def better(title, note):
    return f"{title}: {note}."


def next_time(day):
    return f"Let's do this again on {DAYS[day]}."


# One thing to practise. The same words are on the results screen
PRACTISE = {
    # by which one was hard: the one before it, which they can do, and always holding on
    "balance": [f"{how}, holding the kitchen counter. Ten seconds, three times a day." for how in (
        "Standing with your feet a little apart", "Standing with your feet together",
        "Standing with one foot half a step ahead", "Standing heel to toe")],
    "easy_stand": "Standing up from your chair without rushing, a few times a day.",
    "chair_stand": "Standing up from your chair without rushing, a few times a day.",
    "heel_raise": "Rising up on your toes, holding the kitchen counter. Five times, twice a day.",
    "side_step": "Small steps to the side, holding the kitchen counter. Five each way, once a day.",
    "back_step": "Small steps back, holding the kitchen counter. Five times, once a day.",
    "lean": "Staying tall as you step to the side, holding the kitchen counter.",
    "drop": "Coming down slowly from your toes, holding the kitchen counter.",
    "plop": "Sitting down slowly, without dropping into the chair."}
PRACTISE_LEAD = "One thing to practise."
NEXT_CHECKUP = "The next check-up is in a few weeks."
SHOW_DOCTOR = "What's in bold is worth showing your doctor next time. It isn't a diagnosis."
SIT_FOR_IT = "Sit down if you like."
BREATHER = "Take a breather."                 # where there's no chair to sit on
MORE_REST = f"{number(int(C.MORE_REST_S)).capitalize()} more seconds."

# ---- Finding a place for Renou: only when asked for ------------------------
PLACE = ("Let's find a good place for me. Put me on something steady, about as high as your hips, by the TV. "
         "Then put a heavy chair, one without wheels, about two big steps away from me. "
         "If you can, put its back against a wall. "
         "Say done when you're ready.")
FIT_STAND = "Stand next to your chair, facing me, so that you fit inside the outline."
FIT_ARMS = "Now lift both arms up high, so I can check there's room for them."
FIT_ARMS_AGAIN = "Stand up again, and lift both arms up high."
FIT_TILTED = "That fits. You tilted me just now, so let's check standing once more."
FIT_SIT = "Good. Now sit down in your chair, facing me."
FIT_OK = "Good, that fits."
FIT_CLOSER = "You're a little far away. Move closer to me."
FIT_BACK = "You're a little close. Move back a step."
FIT_LEFT = "Move a little to your left."
FIT_RIGHT = "Move a little to your right."
FIT_UP = "I can't see all of your head. Tilt me back a little."
FIT_DOWN = "I can't see your hips. Tilt me down a little."
FIT_HIGH = "You're near the top of the picture. Tilt me back a little."
FIT_LOW = "You're near the bottom of the picture. Tilt me down a little."
FIT_HANDS = "Your hands go out of the picture. Move back a step."
FIT_LIFT = "Lift both arms up high."
FIT_DONE = "That's a good place for me. Leave me and your chair right here."
# Whoever will use it says one word, so they've done it once, and Renou knows it can hear them from there
TRY_VOICE = "Now, whoever is going to use me, please say stop."
TRY_VOICE_AGAIN = "Please say stop, so I know I can hear you."
VOICE_HEARD = "I heard you."
VOICE_NOT_HEARD = "I didn't hear it. Try turning the TV down, or moving me a little closer. My buttons always work too."
# Then their health, once, and only here. Three questions that send them to a doctor first, and one about how they walk.
# Written for this prototype, not taken from a checked questionnaire: have a physiotherapist look at them
HEALTH_WHY = ("Now four short questions, for the person who'll do the exercises. "
              "I don't keep the answers. I only remember if a doctor comes first, and if you'll want your chair.")
HEALTH_WHY_TAPED = ("Now four short questions, for the person who'll do the exercises. "
                    "This is a test, so your answers may be in a recording.")
HEALTH = ["Do you get chest pain, or have a heart problem?",
          "In the last year, have you had a bad fall, or blacked out?",
          "Had an operation lately, or been told not to exercise?",
          "Do you walk with a frame or a stick?"]
HEALTH_AGAIN = YES_OR_NO
HEALTH_FRAME = "Keep it for walking. Here, hold a heavy chair instead, and never pull yourself up on a frame."
HEALTH_ASK = "Thank you. Please talk to your doctor before our first session. I'll ask you about it then."
HEALTH_OK = f"Thank you. That's all I need to know. Whenever you'd like to exercise, say {C.WAKE_PHRASE}."

# The microphone is off or broken, so the buttons are all there is
MIC_GONE = "I can't hear you any more, so please use my buttons."
PRESS = {
    FIRST_TIME: "Two things to know. The big button makes me stop, and carry on. Plus is for help.",
    PAUSED: "Paused. Press the big button when you're ready.",
    FINISH_ASK: "To finish for today, press stop again. Or press the big button to carry on.",
    ASK_AGAIN: f"{SKIP_PRESS} If I don't hear from you, we'll move on.",
    ALL_RIGHT_AGAIN: f"Are you all right? {HELP_PRESS}",
    DID_FALL_AGAIN: f"Did you fall? {YES_OR_NO_PRESS}",
    BREATH_AGAIN: f"Is your breathing easier now? {YES_OR_NO_PRESS}",
    LONG_PAUSE: "I'm still here. Press the big button to carry on.",
    PLACE: PLACE.replace(split(PLACE)[-1], "Press the big button when that's done."),
    HEALTH_OK: HEALTH_OK.replace(split(HEALTH_OK)[-1], "Whenever you'd like to exercise, press the big button."),
    FINISH_NOW: "Press stop again to finish"}


def unless_heard(text, hears):
    """What to say when Renou can't hear. `text` may have something else in front of it."""
    if not hears:
        for voice, press in PRESS.items():
            text = text.replace(voice, press)
        text = text.replace(f" {YES_OR_NO}", "" if YES_OR_NO_PRESS in text else f" {YES_OR_NO_PRESS}")
    return text


def can_say(labels):
    """"What can I say?" The words on the TV, as a sentence."""
    words = [{"I need help": "help", "Without it": "without my chair"}.get(w, w if w.startswith("I'") else w.lower()) for w in labels]
    words = list(dict.fromkeys(words))
    return f"You can say {', '.join(words[:-1])}{',' * (len(words) > 2)} or {words[-1]}." if len(words) > 1 else f"You can say {words[0]}."


# The usual ones, so that they're ready. See `Session.can_say`
CAN_SAY = [["yes", "no"], ["With my chair", "Without it"], ["Done"], ["Done", "Send"], ["Done", "Go back"], ["I'm all right", "Finish"],
           *([*some, "Help", "Finish"] for some in (
               [], ["Done"], ["Pause"], ["Pause", "Skip"], ["Carry on"], ["Carry on", "Skip"], ["Carry on", "With my chair"], ["Carry on", "Without it"],
               ["Carry on", "With my chair", "Skip"], ["Carry on", "Without it", "Skip"], ["With my chair", "Without it"],
               ["Start now", "More rest"], ["Start now", "With my chair", "More rest"], ["Start now", "Without it", "More rest"]))]


def fixed():
    """Every sentence that's always the same. These are turned into sound ahead of time."""
    def texts(v):
        if isinstance(v, str):
            yield from split(v)
        elif isinstance(v, (list, tuple)):
            for x in v:
                yield from texts(x)
        elif isinstance(v, dict):
            yield from texts(list(v.values()))
    said = [v for k, v in globals().items() if k.isupper() and not k.endswith("NOW") and not k.startswith("_") and k not in (
        "C", "HELPER", "ALONE", "HOLDING", "FREE", "NO_CHAIR", "STEPS_LINE", "TUG_OUT", "TUG_BACK", "STAY", "DAYS", "NUMBERS", "SERIOUS", "ME", "PRESS")]
    said += [text for voice, text in PRESS.items() if voice != FINISH_NOW]
    said += [can_say(labels) for labels in CAN_SAY]
    # The ones with today's number in them, for every number it can be
    counted = {k: v for k, v in C.GOALS.items() if k != "short_march"}
    lines = {"easy_stand": (EASY, EASY_DONE), "heel_raise": (HEELS, HEELS_DONE, HEELS_DONE_NEW), "side_step": (SIDE, SIDE_SWAP, SIDE_DONE, SIDE_DONE_NEW),
             "back_step": (BACK, BACK_DONE)}
    said += [fill(text, n) for name, goals in counted.items() for n in goals for text in texts([lines[name], REPS_HALFWAY])]
    said += [march(seconds) for seconds in C.GOALS["short_march"]]
    said += [coming_up(name, change) for name, goals in C.GOALS.items() for a, b in zip(goals, goals[1:]) for change in ((a, b), (b, a))]
    # The few with a number in them that can only ever be a handful of sentences, so they can be ready too
    said += [held_for(n / 2) for n in range(20)] + [so_far(n, goal) for goal in sorted({g for v in counted.values() for g in v}) for n in range(1, goal)]
    said += [*(count(n) for n in range(1, 31)), *(nth(n) for n in range(5, 40, 5))]
    said += [f"{now}." for now in (HEELS_NOW, *SIDE_NOW.values(), BACK_NOW, EASY_NOW)]          # said again if someone's lost the thread
    said += [next_time(day) for day in range(7)] + [did(1, 1), did(0, 1)]
    for total in range(1, 1 + max(map(len, (*C.SESSIONS.values(), *C.EXERCISES.values(), C.NO_CHAIR)))):       # some may be left out on the way
        said += [did(done, total, tried) for tried in range(total + 1) for done in range(tried + 1)]
    parts = texts([*said, chair_done(0), "And that's time.", "Nicely done.", "Well done.", "Get your breath back.",
                   "And stop.", "Great work."])
    return [part for part in dict.fromkeys(parts) if "{" not in part]

"""Everything Renou says. Change the words here and nowhere else, then run `python setup_models.py` so the new
lines are ready to play straight away.

How Renou talks: like a calm friend who does this with you. Short sentences, one thing at a time, everyday words.
It says why, it doesn't hurry anyone, and it never makes a fuss about a low number.

Each sentence is also a caption on the TV, so keep it under about 100 characters.
Where there are two versions, HELPER is for someone who has a person with them and ALONE for someone who doesn't."""
import re

HELPER, ALONE = "helper", "alone"


def pick(text, alone):
    """The right version for whether someone's there."""
    return text[ALONE if alone else HELPER] if isinstance(text, dict) else text


def split(text):
    """Sentences. Each is spoken, and shown, by itself."""
    return re.split(r"(?<=[.!?])\s+", text.strip())


# ---- Hello ---------------------------------------------------------------
WHO = "Hello, it's good to see you. Is someone with you today?"
WHO_AGAIN = "Is someone with you today, or is it just you?"
WHO_ALONE = "Just the two of us, then. Keep a sturdy chair close, and hold on to it whenever you like."
WHO_HELPER = "Lovely. Ask them to stay close, especially when you're balancing or turning."
UNCOVER = "Could you open the camera cover for me? I only keep your numbers, never any video."
UNCOVERED = "Thank you, that's better."

# ---- Getting set up ------------------------------------------------------
SIT = {"front": "First, let's get you settled. Take a seat facing me, with both feet flat on the floor.",
       "side": "First, let's get you settled. Take a seat side on to me, with both feet flat on the floor."}
SAT = "Perfect."
STAND = "Now stand up nice and tall, right there by the chair."
STOOD = "Great. I've got everything I need."
FACE = "Now turn to face me, and stand up tall."
FACED = "That's perfect."
ONCE_MORE = "Let's try that once more."
STAY = "Good. Stay just like that."
# Only with a helper: Renou learns which of the two people to follow
MEET = "First, let me see who's who. Lift one hand up high, and hold it there."
MEET_AGAIN = "Lift one hand up high, and hold it there, so I know it's you."
MEET_BOTH = "Just one of you, please. The person doing the exercises lifts a hand."
MEET_OTHERWISE = "If that's hard, your helper can step out of the picture for a moment instead."
MET = ("There you are. I'll only follow you now. "
       "Your helper can stay close, to one side of you, but never between us. "
       "If they give you a hand, that's fine. I'll see it, and make a note.")
CANT_SEE = "I can't quite see you yet."
NO_SHOULDERS = "I can't see your shoulders. Could you tilt me back a little?"
NO_HIPS = "I can't see your hips. Could you move back a little?"
TURN_TO_ME = "Could you turn to face me?"
UP_WHEN_READY = "Whenever you're ready, stand up for me."

# ---- The helper gets in the way, or helps ---------------------------------
TROUBLE = {"blocked": "I can't see you past your helper. Could they step to one side?",
           "unsure": "I'm not sure who's who. Lift one hand up high for me again?"}
TROUBLE_NOW = {"blocked": "Helper, please step to one side", "unsure": "Lift one hand up high"}
AGAIN = "Thank you. Let's do that one again."
ASSISTED = "I'll note that you had some help with that one."

# ---- Every exercise ------------------------------------------------------
READY = "Ready?"
GO = "Go!"
MOVE_ON = "That's all right. Let's move on."

CHAIR = ("This one's for your legs. Cross your arms over your chest, and keep your feet flat. "
         "When I say go, stand all the way up, then sit back down. "
         "See how many you can do in 30 seconds. Go at your own pace, and rest if you need to.")
CHAIR_SIT = "Have a seat, and we'll begin."
CHAIR_NOW = "Stand all the way up, then sit back down"
CHAIR_WAITING = "Whenever you're ready, stand up tall."
CHAIR_CHEER = "That's it. Lovely and steady."
CHAIR_LAST = "Ten seconds left."


def chair_done(n):
    return f"And that's time. You did {n}. Nicely done." if n else "And that's time. No problem at all, let's move on."


FIVE = ("Back to your chair for this one. Cross your arms again, and keep your feet flat. "
        "When I say go, stand up and sit down five times, as quickly as feels safe.")
FIVE_LAST = "One more!"
FIVE_STOPPED = "Let's leave it there. That was a good effort."


def five_done(seconds):
    return f"That's five, in about {seconds:.0f} seconds. Well done. Get your breath back."


ARMS = ("Now for your arms. Stay where you are, facing me. "
        "When I say go, lift both arms out to the sides, and up as high as feels good. "
        "Hold them there for a moment, then let them float back down.")
ARMS_READY = "Face me, and let your arms hang by your sides."
ARMS_NOW = "Lift your arms out and up, then slowly lower them"
ARMS_DONE = "Lovely. Give your arms a little shake."

BALANCE = {
    HELPER: ("Let's try your balance. Stand facing me, with your helper at your side, not in front. "
             "There are four ways of standing, and we'll hold each one for ten seconds. "
             "Move your arms all you like, but try to keep your feet still."),
    ALONE: ("Let's try your balance. Stand facing me, right beside your chair, so you can hold on any time. "
            "There are three ways of standing, and we'll hold each one for ten seconds. "
            "Move your arms all you like, but try to keep your feet still.")}
STANCES = ["Put your feet side by side, so they're touching.",
           "Now slide one foot half a step forward, so it sits beside your other big toe.",
           "Now put one foot right in front of the other, heel to toe, as if you're on a line.",
           "Last one. Stand on one leg, with the other foot just off the floor."]
STAND_FACING = "Stand up and face me, whenever you're ready."
HOLD = "And hold."
HOLD_NOW = "Hold still"
HELD = ["Lovely, that's ten seconds.", "Very good.", "Beautifully done."]
LOST_YOU = "I lost sight of you for a moment. Let's do that one again."
BALANCE_ALL = "That's all of them. Really well done."
BALANCE_STOP = "We'll stop there. That was good work."

TURN = {
    HELPER: ("Next, a slow turn. Stand facing me, with your helper at your side, not in front. "
             "You'll go all the way round on the spot, until you're facing me again. "
             "There's no hurry. If turning makes you dizzy, please skip this one."),
    ALONE: ("Next, a slow turn. Stand facing me, close enough to touch your chair. "
            "You'll go all the way round on the spot, until you're facing me again. "
            "There's no hurry. If turning makes you dizzy, please skip this one.")}
TURN_SIDE = {"right": "Let's go to your right first, all the way round. Ready?",
             "left": "And now to your left, all the way round. Ready?"}
TURN_NOW = {"right": "Turn to your right, all the way round", "left": "Turn to your left, all the way round"}
TURN_REST = "Good. Take a moment."
TURN_MISSED = "I missed the timing on that one, but that's fine."
TURN_DONE = "Well done. That's both ways."
TURN_UNTIMED = "Well done. I couldn't time those, so we'll leave them out."

REACH = {
    HELPER: ("Let's see how far you can reach. Stand side on to me, with your helper just behind you. "
             "Lift one arm straight out in front, at shoulder height. "
             "When I say reach, lean forward as far as feels safe, then come back up. Keep your feet where they are."),
    ALONE: ("Let's see how far you can reach. Stand side on to me, with your chair close enough to grab. "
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
    HELPER: ("Let's go for a march, right where you are. Stand facing me. "
             "When I say go, lift your knees one after the other, about halfway to your hips. "
             "We'll keep going for two minutes. Slow down, rest or hold on to something any time you like."),
    ALONE: ("Let's go for a march, right where you are. Stand facing me, with your chair in reach. "
            "When I say go, lift your knees one after the other, about halfway to your hips. "
            "We'll keep going for two minutes. Slow down, rest or hold on any time you like.")}
STEPS_NOW, STEPS_LINE = "March on the spot, knees up", "March on the spot, knees up to the line"
STEPS_CHEERS = {90: "You're doing really well.", 60: "That's halfway. Nice rhythm.", 30: "Thirty seconds to go.",
                10: "Nearly there. Ten more seconds."}      # seconds left: what to say


def steps_done(n, about):
    return f"And stop. That was {'about ' if about else ''}{n} {'step' if n == 1 else 'steps'}. Great work."


TUG = {
    HELPER: ("This one's a short walk. When I say go, stand up and walk to the line, at your normal pace. "
             "Turn around, come back, and sit down again. "
             "Your helper can walk with you, on the far side, so I can still see you."),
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
NEXT = {"face": "Take a breather. Then we'll do a few things standing up.",
        "chair_stand": "Take a breather. Next, we'll stand and sit.",
        "five_stand": "Get your breath back. Next, it's five quick stands.",
        "tug": "Take a breather. Next, a short walk.",
        "arm_raise": "Take a breather. Next, something gentle for your arms.",
        "balance": "Have a rest. Next, we'll try your balance.",
        "turn": "Have a rest. Next, a slow turn on the spot.",
        "reach": "Have a rest. Next, let's see how far you can reach.",
        "step_test": "Catch your breath. Next, we'll march on the spot.",
        "dual_task": "Take a breather. Next, we'll march and count."}
RESULTS = "Here's how you did today. It's worth sharing with your doctor, or someone you trust."
COVER = "That's us done for today. You can close the camera cover now."
COVERED = "Thank you. See you next time."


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
    said = [v for k, v in globals().items() if k.isupper() and not k.endswith("NOW")
            and k not in ("HELPER", "ALONE", "STEPS_LINE", "TUG_OUT", "TUG_BACK", "STAY")]
    parts = texts([*said, chair_done(0), "And that's time.", "Nicely done.", "Well done.", "Get your breath back.",
                   "And stop.", "Great work."])
    return list(dict.fromkeys(parts))

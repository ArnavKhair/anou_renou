"""Voice is how Renou is used, and the buttons are for when it doesn't work. So: people can say it their own way, Renou doesn't
take the TV or a conversation for an answer, and it only talks about buttons when words haven't worked."""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config as C  # noqa: E402
import lines as L  # noqa: E402
from app import END, FREE, MORE, OPTIONS, REPEAT, SETUP, SKIP, SPACE, STOP, UNCLEAR, Session  # noqa: E402
from screen import commands, state  # noqa: E402
from sim import SimPerson, SimVoice  # noqa: E402
from test_unfinished import go, press, running  # noqa: E402
from understand import OTHER, answer, understand  # noqa: E402
from voice import Said  # noqa: E402

BUTTON = re.compile(r"\b(button|press|plus)\b", re.I)


def at(name, **more):
    """A session that's waiting for the answer to a question, or in the middle of something."""
    person = SimPerson(legs_visible=False, **more)
    until = {"who": lambda s: s.step.name == "who" and s.step.phase == "running", "go": running("heel_raise"),
             "support": lambda s: s.step.name == "support" and s.step.phase == "running",
             "rest": lambda s: s.step.name == "rest", "check": lambda s: s.paused == "check"}[name]
    act = lambda s, t: [MORE] if s.step.name == "who" and name != "who" and s.step.phase == "running" else \
        [SPACE] if s.step.name == "support" and name != "support" and s.step.phase == "running" else []        # noqa: E731
    session, _, _, _ = go(person, program=None, helper=None, act=act, until=until)
    return session, person


def said(session, text, sure=1.0):
    hit = understand([(w, sure) for w in text.replace("...", OTHER).split()], commands(session, False), session.asking is not None)
    return hit and hit[1]


# ---- in their own words
@pytest.mark.parametrize("text, key", [
    ("yes", SPACE), ("yes it's just me today", SPACE), ("yes ... by myself ...", SPACE), ("no", MORE), ("no my ... is here", MORE), ("my ... is here with me", MORE),
    ("no it's just me", SPACE),                                      # what they name counts for more than the no
    ("nobody is with me", SPACE), ("no one is here", SPACE),
    ("... ... ...", None), ("yes no", None), ("... yes", None), ("just me no someone's with me", None)])
def test_are_you_on_your_own(text, key):
    session, _ = at("who")
    assert said(session, text) == key


@pytest.mark.parametrize("text, key", [
    ("stop", SPACE), ("okay stop please", SPACE), ("can we stop", SPACE), ("i need to stop now", SPACE), ("let's skip this one", SKIP), ("can we skip it please", SKIP),
    ("... could skip ...", None), ("don't stop", None), ("yes", None), ("no my ... is here", None), ("... carry on ...", None), ("did you finish ...", None)])
def test_while_moving_it_has_to_be_all_they_said(text, key):
    session, _ = at("go")
    assert said(session, text) == key


def test_all_right_is_only_believed_when_its_all_they_said():
    session, _ = at("check", scare=("heel_raise", 6.0, "stumble"))
    assert said(session, "yes") == said(session, "yes i'm fine thank you") == said(session, "i'm okay") == SPACE
    assert said(session, "yes but ...".replace("but", OTHER)) is None and said(session, "no i'm fine") is None
    assert said(session, "no") == said(session, "no not ...") == said(session, "no i'm not") == said(session, "please help me") == MORE
    assert said(session, "yes ... my knee hurts") == "hurts"


def test_the_chair_isnt_taken_away_on_half_a_word():
    session, _ = at("support")
    assert said(session, "no") == said(session, "no thank you") == said(session, "without my chair please") == MORE
    assert said(session, "no ... my chair") == SPACE and said(session, "no ... ...") is None
    assert said(session, "yes i'd like to hold on") == SPACE


def test_feeling_unwell_counts_in_any_sentence():
    session, _ = at("go")
    assert said(session, "oh ... i'm dizzy") == "dizzy" and said(session, "... my chest hurts ...") == "chest"
    assert said(session, "i'm not dizzy") is None and said(session, "my chest hurts", sure=C.HELP_CONFIDENCE) == "chest"
    assert said(session, "i helped ...") is None


def test_small_words_and_half_heard_ones():
    session, _ = at("go")
    assert said(session, "i'm a bit dizzy") == said(session, "i'm feeling very dizzy") == "dizzy" and said(session, "someone ... help me") == "help"
    assert said(session, "hold on a ...") == SPACE and said(session, "start now") == SPACE          # what "stop now" sounds like to it
    assert said(session, "my ankle is sore") == said(session, "... that hurts") == "hurts" and said(session, "i don't need help ...") is None
    now = commands(session, False)
    assert understand([("i", 1), ("can't", .5), ("do", 1), ("this", 1), ("one", 1)], now)[1] == SKIP             # one of five was mumbled
    session, _ = at("support")
    assert said(session, "no i don't need it") == MORE and said(session, "yes i don't need it") is None


def test_how_sure_it_has_to_be():
    """Being unsure about "please" is no reason not to stop."""
    session, _ = at("go")
    now = commands(session, False)
    assert understand([("please", .1), ("stop", .7)], now) and not understand([("please", 1), ("skip", .7)], now)
    session, _ = at("who")
    assert said(session, "yes", sure=.6) == SPACE and said(session, "by myself", sure=.6) is None


# ---- and not the TV's
def test_renou_isnt_taken_for_a_person():
    session, _ = at("who")
    now, yes, told = commands(session, False), [("yes", 1.0)], []

    def echoes(phrase):
        told.append(phrase)
        return True
    assert answer(Said(yes, yes), now, True, echoes) == (["Just me", SPACE], False) and not told           # it was quiet before they began
    assert answer(Said(yes, []), now, True, echoes) == (None, False) and told == ["yes"]         # Renou's own "say yes or no"
    assert answer(Said(yes, []), now, True, lambda p: False)[0] == ["Just me", SPACE]                 # over something else Renou was saying
    question = [(w, 1.0) for w in "are you on own today".split()]
    assert answer(Said(question + yes, yes), now, True, echoes) == (["Just me", SPACE], False)           # straight after the question
    just, me = [("just", 1.0)], [("me", 1.0)]                # so soon after it that the first word is dated while Renou was still sounding
    assert answer(Said(question + just + me, me, just), now, True, lambda p: p in "are you on your own today")[0] == ["Just me", SPACE]
    no, other = [("no", 1.0)], [(OTHER, 1.0)]
    assert answer(Said(question + no + other, other, no), now, True, lambda p: p == "no") == (None, False)     # "yes or no", and a cough
    chest = [(w, 1.0) for w in "do you get chest pain".split()]
    assert answer(Said(chest, []), now, True, lambda p: False) == (None, False)        # Renou's own question
    other = [(OTHER, 1.0)]
    assert answer(Said(other, other), now, True, echoes) == (None, True)


# ---- what Renou asks for
def test_buttons_are_only_mentioned_when_words_havent_worked():
    """A whole session where everything is answered the first time never mentions one."""
    def act(session, t):
        return [SPACE] if session.step.name in ("who", "support") and session.step.phase == "running" and t > 3 else []
    _, lines, _, _ = go(SimPerson(legs_visible=False), program=None, helper=None, act=act)
    assert len(lines) > 30 and not [line for line in lines if BUTTON.search(line)]


def test_first_the_words_and_then_the_buttons():
    session, person = at("who")
    asked = []
    while session.step.name == "who":
        asked += session.update(person.read(session))
    assert not BUTTON.search(asked[0]) and "yes or no" in asked[0] and L.YES_OR_NO_PRESS in asked[1]


@pytest.mark.parametrize("name, key, words, button", [("go", END, L.SAY_FINISH, L.GO_ON_PRESS), ("check", None, L.YES_OR_NO_AGAIN, L.HELP_PRESS)])
def test_not_understood_says_what_would_be(name, key, words, button):
    session, person = at(name, scare=("heel_raise", 6.0, "stumble")) if name == "check" else at(name)
    if key:
        press(session, person, key)
    out = [session.update(person.read(session), False, [UNCLEAR]) for _ in range(3)]
    assert out == [[f"{L.UNCLEAR} {words}"], [f"{L.UNCLEAR} {button}"], []]


def test_without_a_microphone_its_about_the_buttons():
    talk = re.compile(r"\b(say|tell me|talk to me)\b", re.I)
    person, session, keys, voice, lines = SimPerson(legs_visible=False), Session(program=None, new=True, hears=False), [SPACE], SimVoice(), []
    while session.step.name != "heel_raise" or session.step.phase != "running":
        frame = person.read(session)
        voice.now = frame.t
        new = session.update(frame, voice.speaking, keys)
        for line in new:
            voice.say(line)
        lines += new
        keys = [SPACE] if session.step.name in ("who", "support") and session.step.phase == "running" and session.t - session.entered > 30 else []
    lines += press(session, person, END)
    press(session, person, SPACE)
    lines += press(session, person, SPACE)
    assert L.PRESS[L.PAUSED] in lines and L.PRESS[L.FINISH_ASK] in lines and L.PRESS[L.FIRST_TIME] in lines
    assert f"Are you on your own today? {L.YES_OR_NO_PRESS}" in lines
    allowed = ("when i say go", L.STOP_IF.lower())
    assert not [line for line in lines if talk.search(line) and not any(a in line.lower() for a in allowed)]
    session.hears = True                                             # and it can go at any moment, or come back
    assert press(session, person, SPACE) is not None and session.cal.hears


def test_everything_said_instead_is_ready_to_play():
    fixed = set(L.fixed())
    for text in (*(t for v, t in L.PRESS.items() if v != L.FINISH_NOW), L.MIC_GONE, L.UNCLEAR, L.YES_OR_NO_AGAIN, L.SKIP_PRESS, L.HELP_PRESS, L.GO_ON_PRESS, L.KEEP_PRESS):
        assert set(L.split(text)) <= fixed, text


# ---- everything a button does can be said
def test_what_can_i_say():
    session, person = at("who")
    assert session.update(person.read(session), False, [OPTIONS]) == ["You can say yes or no."]
    session, person = at("go")
    out = session.update(person.read(session), False, [OPTIONS])
    assert out == ["You can say pause, skip, help, or finish."] and not session.paused and set(out) <= set(L.fixed())
    for word in ("pause", "skip", "help", "finish"):
        assert said(session, word)
    press(session, person, SPACE)
    assert session.update(person.read(session), False, [REPEAT]) == [L.PAUSED]


def test_what_it_offers_is_always_ready():
    fixed, missing = set(L.fixed()), set()

    def act(session, t):
        if session.step.name != "idle" and (not session.step.phase == "ready"):
            keep = session.say, session.hush
            session.say = []
            session._can_say()
            missing.update(set(session.say) - fixed)
            session.say, session.hush = keep
        return [SPACE] if session.step.name in ("who", "support") and session.step.phase == "running" else []
    go(SimPerson(legs_visible=False), program=None, helper=None, act=act)
    assert not missing


def test_setting_up_can_be_asked_for():
    """After the wake word, to the first question, and never in the middle of a session."""
    session, person = at("who")
    assert said(session, "set up") == said(session, "set me up please") == SETUP
    session.update(person.read(session), False, [SETUP])
    assert session.step.name == "where" and session.hush
    session.update(person.read(session))
    assert said(session, "it's done") == said(session, "okay i'm ready") == SPACE
    session, person = at("go")
    assert said(session, "set up") is None and session.update(person.read(session), False, [SETUP]) == [] and session.step.name == "heel_raise"


def test_the_tv_says_so_while_it_hears_someone():
    session, person = at("go")
    s = state(person.read(session), session, SimVoice(), commanding=True, hearing=True)
    assert s["hearing"] and s["commanding"] and not state(person.read(session), session, SimVoice())["hearing"]


def test_every_word_it_listens_for_is_one_it_can_hear():
    """The speech model leaves out words it doesn't know, without a sound."""
    from understand import grammar
    model = Path(__file__).resolve().parents[1] / C.COMMAND_MODEL
    if not model.exists():
        pytest.skip("needs the speech model")
    from vosk import Model
    known = Model(str(model))
    assert not {w for phrase in grammar() if phrase != OTHER for w in phrase.split() if known.vosk_model_find_word(w) < 0}


def test_letting_go_of_the_chair_is_answered_in_words():
    session, person = at("rest")
    press(session, person, FREE)
    assert session.letting_go and said(session, "keep it") == SPACE and said(session, "go on without it") == MORE and said(session, "yes") == "repeat"
    press(session, person, SPACE)
    assert STOP == said(session, "stop") and said(session, "hold on") == MORE

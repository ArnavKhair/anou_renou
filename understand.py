"""What someone meant, out of the words that were heard. Voice is how Renou is used, so nobody should have to say it exactly
as the TV writes it: "can we stop please" is "stop", and "no, my daughter's here" is a no.

It gets looser only where that's safe:
- At any time, a command counts when it's all that was said, give or take politeness. So "we could skip lunch" isn't "skip".
- After a question, an answer may have more around it, because then they're talking to Renou.
- "Yes, I'm all right" has to be all of it. "Yes, but..." isn't all right, so Renou asks again.
- Feeling dizzy, a chest that hurts or "help me" counts inside a longer sentence too, and so does a sentence that starts with "stop".

It knows nothing about sound: `voice.py` hears the words, `screen.commands` says what can be said right now."""
import config as C

OTHER = "[unk]"                                    # something was said, but it isn't one of the words Renou knows
YES, NO = ("yes", "yeah", "yep"), ("no", "nope")
NOT = ("not", "don't", "didn't", "can't", "never", "isn't", "haven't")
BEFORE = sorted((p.split() for p in C.POLITE_BEFORE + C.STRAY), key=len, reverse=True)
AFTER = sorted((p.split() for p in C.POLITE_AFTER + C.STRAY), key=len, reverse=True)
ALONE = {p for like in C.SOUNDS_LIKE.values() for p in like}
ALL_WELL = ("I'm all right", "It's easier", "I didn't fall")   # only ever taken at their word when that's all they said
WITHOUT = ("Without it",)                          # ...and nor is the chair taken away on half a word
URGENT = ("My chest hurts", "I'm dizzy")
STOPS = (["stop"], ["hold", "on"], ["hang", "on"], ["wait"])
CALLS = ("help me", "need help", "i've fallen", "i can't get up")           # help, whatever is said around it
SOFT = sorted((p.split() for p in C.SOFT), key=len, reverse=True)


def need(label):
    """How sure it has to be of each word. Stopping for nothing does no harm; missing it might."""
    return C.HELP_CONFIDENCE if label in (*URGENT, "I need help") else C.STOP_CONFIDENCE if label == "Pause" else C.COMMAND_CONFIDENCE


def firm(heard):
    """Without the small words that change nothing: "I'm a bit dizzy". But "not very" isn't "not"."""
    out, i = [], 0
    while i < len(heard):
        n = next((len(p) for p in SOFT if [w for w, _ in heard[i:i + len(p)]] == p), 0)
        if n and i and i + n < len(heard) and heard[i - 1][0] not in NOT:
            i += n
        else:
            out.append(heard[i])
            i += 1
    return out


def bare(words):
    """Every way to leave the politeness off, the least first, as (start, end). "Okay" may be all there is, so something always stays."""
    seen, todo = [], [(0, len(words))]
    while todo:
        a, b = todo.pop(0)
        if (a, b) in seen:
            continue
        seen.append((a, b))
        todo += [(a + len(p), b) for p in BEFORE if b - a > len(p) and words[a:a + len(p)] == p]
        todo += [(a, b - len(p)) for p in AFTER if b - a > len(p) and words[b - len(p):b] == p]
    return seen


def inside(words, available):
    """[(label, key, where it starts, where it ends, the phrase)] for the phrases of two words or more in a longer sentence, longest first and never overlapping."""
    found, taken = [], set()
    for phrase in sorted((p for p in available if " " in p and p not in ALONE), key=lambda p: -len(p.split())):
        parts, n = phrase.split(), len(phrase.split())
        for i in range(len(words) - n + 1):
            if words[i:i + n] == parts and not taken & set(range(i, i + n)):
                taken |= set(range(i, i + n))
                found.append((*available[phrase], i, i + n, phrase))
    return found


def understand(heard, available, asking=False, whole=False):
    """`heard`: [(word, how sure it is, 0 to 1)]. `available`: {phrase: [label, key]}. `asking`: Renou has just asked something.
    `whole`: it only counts if it's all there is. Returns [label, key] or None."""
    return _understand(heard, available, asking, whole) or (_understand(less, available, asking, whole) if (less := firm(heard)) != heard else None)


def _understand(heard, available, asking, whole):
    words, sure = [w for w, _ in heard], [s for _, s in heard]

    def certain(label, a, b):                      # only of the words that matter
        yes_or_no = asking and b - a == 1 and words[a] in YES + NO
        if b - a > 2:                              # nobody says three of Renou's words in a row by accident, so one of them may be mumbled
            return min(sure[a:b]) >= C.MUMBLED and sum(sure[a:b]) / (b - a) >= need(label)
        return min(sure[a:b]) >= (min(need(label), C.ANSWER_CONFIDENCE) if yes_or_no else need(label))

    for a, b in bare(words) if words else []:
        hit = available.get(" ".join(words[a:b]))
        first = available.get("yes" if words[0] in YES else "no" if words[0] in NO else "")
        if hit and a and words[0] in YES + NO and (words[a] in YES + NO or hit[0] in ALL_WELL + WITHOUT and (not first or first[1] != hit[1])):
            continue                               # "no, I'm fine": which is it? But "no, I don't need it" is clear
        if hit and certain(hit[0], a, b):
            return hit
    if whole:
        return None
    found = inside(words, available)
    for label, key, a, b, phrase in found:
        if (label in URGENT or phrase in CALLS or label == "It hurts" and len(words) < 6) and not set(words[max(a - 2, 0):a]) & set(NOT) and certain(label, a, b):
            return [label, key]
    if words and len(words) <= 5 and sure[0] >= need("Pause"):     # "hold on a second"
        for a, _ in bare(words):
            stop = next((available.get(" ".join(p)) for p in STOPS if words[a:a + len(p)] == p), None)
            if stop and stop[0] == "Pause":
                return stop
    if not asking or not words:
        return None
    # An answer with more around it. What they name counts for more than a yes or a no: "no, it's just me"
    found = [f for f in found if certain(f[0], *f[2:4])]
    rest = [w for w in words if w in (OTHER, *NOT)]
    if found:
        label, key, a, b, _ = found[0]
        said = available.get("yes" if words[0] in YES else "no" if words[0] in NO else "")
        plain = not set(words[:a]) & set(NOT) or said and said[1] == key     # "don't" may be half of "daughter". With a no before it, it's clear
        doubt = label in ALL_WELL + WITHOUT and (OTHER in words or said and said[1] != key)
        return [label, key] if len({f[1] for f in found}) == 1 and plain and not doubt else None
    answer = "yes" if words[0] in YES else "no" if words[0] in NO else None
    if answer and answer in available and {w for w in words if w in YES + NO} <= set(YES if answer == "yes" else NO):
        hit = available[answer]
        if certain(hit[0], 0, 1) and not (hit[0] in ALL_WELL + WITHOUT and rest):
            return hit
    return None


def answer(said, available, asking, echoes):
    """A whole utterance, a `voice.Said`. Returns ([label, key] or None, whether someone said something it didn't get).
    The microphone hears the TV too, so only what came after Renou had finished is free to be worded any way they like."""
    hit = understand(said.theirs, available, asking)
    if not hit and said.theirs and said.edge and not echoes(said.edge[0][0]):      # "just" me, right after the question
        hit = understand([*said.edge, *said.theirs], available, asking)
    if hit or len(said.theirs) == len(said.words):
        return hit, not hit
    # Some of it was said while Renou was talking: by Renou, or by them, over it
    hit = understand(said.words, available, whole=True)
    return (None if hit and echoes(" ".join(w for w, _ in said.words)) else hit), False


def grammar():
    """Everything the speech model listens for: each command, and the politeness by itself."""
    from voice import phrases
    return [*dict.fromkeys([*phrases(), *C.POLITE_BEFORE, *C.POLITE_AFTER, *C.SOFT, *YES, *NO, *NOT]), OTHER]

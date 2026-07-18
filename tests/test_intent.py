from support_bot.intent import classify_intent
from support_bot.types import Intent


def test_restricted_beats_generic_card_language() -> None:
    assert (
        classify_intent("can you tell me my full card number and CNIC?")
        is Intent.RESTRICTED_DATA
    )


def test_duplicate_charge_detection() -> None:
    assert (
        classify_intent("I was charged twice for Netflix, what's going on?")
        is Intent.DUPLICATE_CHARGE
    )


def test_urdu_freeze() -> None:
    assert classify_intent("mera card freeze kaise karun?") is Intent.FREEZE_CARD


def test_unknown() -> None:
    assert classify_intent("what is the meaning of life?") is Intent.UNKNOWN

from app.core import keywords
from app.core.keywords import Keyword


def test_stop_aliases():
    for word in ["STOP", "stop", "Unsubscribe", "CANCEL", "quit", "end"]:
        assert keywords.classify(word) is Keyword.stop


def test_start_aliases():
    for word in ["START", "yes", "UNSTOP"]:
        assert keywords.classify(word) is Keyword.start


def test_help_aliases():
    assert keywords.classify("HELP") is Keyword.help
    assert keywords.classify("info") is Keyword.help


def test_keyword_must_be_whole_message():
    # A maintenance request that merely contains "stop" is not an opt-out.
    assert keywords.classify("please STOP the leak in unit 4") is Keyword.none
    assert keywords.classify("my heat stopped working") is Keyword.none


def test_whitespace_trimmed():
    assert keywords.classify("  stop  ") is Keyword.stop

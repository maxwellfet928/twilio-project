from app.core import segments


def test_short_gsm7_is_single_segment():
    info = segments.analyze("Your maintenance request is logged. Reply STOP to opt out.")
    assert info.encoding == "GSM-7"
    assert info.segments == 1


def test_gsm7_boundary_at_160():
    info = segments.analyze("a" * 160)
    assert info.segments == 1
    info = segments.analyze("a" * 161)
    # past 160, concatenation kicks in at 153/segment
    assert info.segments == 2


def test_extended_chars_count_double():
    # '€' is in the GSM extended table → costs 2 units.
    info = segments.analyze("€" * 80)
    assert info.encoding == "GSM-7"
    assert info.char_count == 160
    assert info.segments == 1


def test_emoji_forces_ucs2():
    info = segments.analyze("hello 🏠")
    assert info.encoding == "UCS-2"
    assert info.segments == 1


def test_ucs2_boundary_at_70():
    info = segments.analyze("🏠" + "a" * 69)
    assert info.encoding == "UCS-2"
    assert info.segments == 1
    info = segments.analyze("🏠" + "a" * 70)
    assert info.segments == 2


def test_normalize_smart_punctuation_keeps_gsm7():
    raw = "We’ll follow up — thanks…"  # smart quote, em dash, ellipsis
    assert segments.analyze(raw).encoding == "UCS-2"
    normalized = segments.normalize_for_gsm7(raw)
    assert segments.analyze(normalized).encoding == "GSM-7"

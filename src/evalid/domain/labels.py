"""The one rule for a label read from evaluation data: a case id, tag, class or predicted
label (DR-0047 amendment, 2026-12-22)."""

MAX_LABEL = 128


def label_shaped(text: str) -> str | None:
    """The text without surrounding whitespace if it could be a label, else None.

    A label is one line of at most MAX_LABEL printable characters. `str.isprintable` refuses
    control characters (C0, DEL and C1), line and paragraph separators, format characters
    such as zero-width spaces and bidirectional overrides, and every space but the ASCII
    one, so two labels that look the same on screen are the same label, and no label can
    reorder or hide the text around it in a report.
    """
    label = text.strip()
    if not label or len(label) > MAX_LABEL or not label.isprintable():
        return None
    return label


def visible(text: str) -> str:
    """The text with each non-printable character except CR and LF shown as `\\uXXXX`, or
    `\\UXXXXXXXX` above U+FFFF, for output that must not hide or reorder what surrounds a
    value read from a file."""
    return "".join(c if c.isprintable() or c in "\r\n" else _escape(c) for c in text)


def _escape(character: str) -> str:
    code = ord(character)
    return f"\\u{code:04x}" if code <= 0xFFFF else f"\\U{code:08x}"

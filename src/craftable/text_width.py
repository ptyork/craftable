"""Measure, cut and wrap text by the columns it occupies in a terminal.

Most characters occupy one column, but East Asian characters and emoji occupy two,
and combining marks none. Some emoji are sequences of several characters that are
drawn as one. Terminals differ on a few of those, so these are best estimates.
"""

from functools import lru_cache
from textwrap import TextWrapper, wrap
from unicodedata import category, east_asian_width

# Text with only characters below this has no wide or zero-width characters
_FIRST_COMBINING = "̀"

_ZERO_WIDTH_JOINER = "‍"
_EMOJI_PRESENTATION = "️"


@lru_cache(maxsize=4096)
def _char_width(char: str) -> int:
    if char < _FIRST_COMBINING:
        return 1
    if category(char) in ("Mn", "Me", "Cf") or "ᅠ" <= char <= "ᇿ":
        # Combining marks, format characters, and trailing parts of Hangul syllables
        return 0
    return 2 if east_asian_width(char) in "WF" else 1


def _is_emoji_base(char: str) -> bool:
    return category(char) in ("So", "Sm") or char in "#*0123456789‼⁉ℹ"


def _is_flag_letter(char: str) -> bool:
    return len(char) == 1 and "\U0001f1e6" <= char <= "\U0001f1ff"


def _is_skin_tone(char: str) -> bool:
    return "\U0001f3fb" <= char <= "\U0001f3ff"


def _clusters(text: str) -> list[tuple[str, int]]:
    """Split text into (characters drawn as one, width) pairs."""
    clusters: list[tuple[str, int]] = []
    for char in text:
        width = _char_width(char)
        if clusters:
            cluster, cluster_width = clusters[-1]
            emoji = _is_emoji_base(cluster[0])
            if width == 0:
                if char == _EMOJI_PRESENTATION and emoji:
                    cluster_width = 2
                clusters[-1] = (cluster + char, cluster_width)
                continue
            if (
                (emoji and _is_skin_tone(char))
                or (emoji and cluster[-1] == _ZERO_WIDTH_JOINER)
                or (_is_flag_letter(char) and _is_flag_letter(cluster))
            ):
                clusters[-1] = (cluster + char, 2)
                continue
        clusters.append((char, width))
    return clusters


def _is_simple(text: str) -> bool:
    return text.isascii() or max(text) < _FIRST_COMBINING


def text_width(text: str) -> int:
    """Return the number of terminal columns that text occupies."""
    if _is_simple(text):
        return len(text)
    return _sum_widths(text)


@lru_cache(maxsize=1024)  # Each cell is measured several times in a row
def _sum_widths(text: str) -> int:
    return sum(width for _, width in _clusters(text))


def cut_text(text: str, width: int) -> str:
    """Return as much of the start of text as fits in width columns."""
    if _is_simple(text):
        return text[: max(width, 0)]
    end = 0
    for cluster, cluster_width in _clusters(text):
        width -= cluster_width
        if width < 0:
            break
        end += len(cluster)
    return text[:end]


class _Chunk(str):
    """A piece of text whose len() is its width, which is what TextWrapper adds up."""

    def __len__(self) -> int:
        return text_width(str(self))


class _WidthWrapper(TextWrapper):
    def _split(self, text: str) -> list[str]:
        return [_Chunk(chunk) for chunk in super()._split(text)]

    def _handle_long_word(
        self,
        reversed_chunks: list[str],
        cur_line: list[str],
        cur_len: int,
        width: int,
    ) -> None:
        chunk = str(reversed_chunks[-1])
        head = cut_text(chunk, width - cur_len)
        if not head:
            if cur_line:
                return  # Continue on the next line
            # A wide character in a one-column cell: overflow rather than lose it
            head = _clusters(chunk)[0][0]
        cur_line.append(_Chunk(head))
        rest = chunk[len(head) :]
        if rest:
            reversed_chunks[-1] = _Chunk(rest)
        else:
            reversed_chunks.pop()


def wrap_text(text: str, width: int) -> list[str]:
    """Like textwrap.wrap(), but measured in terminal columns."""
    if _is_simple(text):
        return wrap(text, width=width)
    return [str(line) for line in _WidthWrapper(width=width).wrap(text)]

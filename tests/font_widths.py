"""How wide the client draws a text, to find labels that don't fit their box: it ends those with three dots."""

import re


# The game's own letters against Fira Sans Medium, measured on screenshots of the hub's window: 1.16 to 1.21.
GAME_FONT = 1.2


class FontWidths:
    """How wide text is in a TrueType font, as the client reckons it: every letter measured once in a cell
    64 px high, then scaled to the size asked for."""

    def __init__(self, path):
        data = path.read_bytes()
        number = lambda at: int.from_bytes(data[at:at + 2], "big")
        table = {data[at:at + 4].decode("latin-1"): int.from_bytes(data[at + 8:at + 12], "big")
                 for at in range(12, 12 + 16 * number(4), 16)}
        self.cell = number(table["OS/2"] + 74) + number(table["OS/2"] + 76)
        self.advance = lambda glyph: number(table["hmtx"] + 4 * min(glyph, number(table["hhea"] + 34) - 1))
        maps = [table["cmap"] + int.from_bytes(data[at + 4:at + 8], "big")
                for at in range(table["cmap"] + 4, table["cmap"] + 4 + 8 * number(table["cmap"] + 2), 8)]
        letters = next(at for at in maps if number(at) == 4)
        ends, size = letters + 14, number(letters + 6)

        def glyph(code):
            for at in range(ends, ends + size, 2):
                if code <= number(at):
                    start, delta, offset = number(at + size + 2), number(at + 2 * size + 2), number(at + 3 * size + 2)
                    if code < start:
                        return 0
                    if not offset:
                        return (code + delta) % 65536
                    return (number(at + 3 * size + 2 + offset + 2 * (code - start)) + delta) % 65536
            return 0

        self.glyph, self.widths = glyph, {}

    def width(self, text, size):
        total = 0
        for letter in text or "":
            if letter not in self.widths:
                self.widths[letter] = round(self.advance(self.glyph(ord(letter))) * 64 / self.cell) / 64
            total += self.widths[letter]
        return total * size

    def lines(self, text, size, room):
        """How many lines the client's word wrap makes of text."""
        count, used = 1, 0
        for part in re.findall(r"\n| |[^ \n]+", text):
            wide = self.width(part, size)
            if part == "\n":
                count, used = count + 1, 0
            elif used + wide <= room + 0.1:
                used += wide
            elif part == " ":
                used = room   # the space at the end of a line is not carried over
            else:
                count, used = count + 1 + int(wide / (room + 0.1)), wide % (room + 0.1)
        return count

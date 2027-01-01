"""Small treble-staff preview drawn with Tk primitives, independent of music fonts."""
from .score import name, symbols

INK = "#15344b"
TEAL = "#00776a"
PAPER = "#fffdf6"


def rest(c, x, size):
    if size in (16, 8):
        y = 73 if size == 16 else 80
        c.create_rectangle(x-7, y, x+7, y+5, fill=INK, outline="")
    elif size == 4:
        c.create_line(x-3, 70, x+4, 78, x-2, 84, x+4, 90, x-4, 89, x, 96,
                      width=3, fill=INK)
    else:
        c.create_line(x+4, 77, x-2, 94, width=2, fill=INK)
        for i in range(1 if size == 2 else 2):
            y = 78+i*6
            c.create_line(x-4, y+2, x+4-i*2, y, width=2, fill=INK)
            c.create_oval(x-7, y-2, x-2, y+3, fill=INK, outline="")


def draw(c, notes, settings, select, selected=None):
    c.delete("all")
    glyphs = list(symbols(notes, settings.bar))
    width = 120 + 56 * len(glyphs)
    c.configure(scrollregion=(0, 0, width, 195))
    for y in range(60, 109, 12):
        c.create_line(12, y, width-12, y, fill="#9aa6a9")
    c.create_line(41, 105, 33, 98, 44, 86, 55, 97, 48, 110, 29, 109,
                  22, 95, 32, 81, 48, 65, 44, 40, 34, 57, 46, 122,
                  38, 130, 30, 124, 35, 120, smooth=True, width=3, fill=INK)
    c.create_text(76, 84, text=settings.meter.replace("/", "\n"),
                  font=("Georgia", 15, "bold"), fill=INK)
    positions = {}
    for i, (span, index, before, after) in enumerate(glyphs):
        x = 132 + 56*i
        if span.start % settings.bar == 0:
            c.create_line(x-30, 60, x-30, 108, fill=INK)
            c.create_text(x-30, 43, text=str(1 + span.start // settings.bar), fill=TEAL)
        size = span.end - span.start
        if index is None:
            rest(c, x, size)
            continue
        positions.setdefault(index, x)
        label = name(span.pitch)
        degree = (span.pitch // 12 - 5)*7 + "CDEFGAB".index(label[0])
        y = 120 - degree * 6
        color = TEAL if index == selected else INK
        if 18 <= y <= 150:
            for yy in [*range(120, y+1, 12), *range(48, y-1, -12)]:
                c.create_line(x-12, yy, x+12, yy, fill=color)
            if "#" in label:
                c.create_text(x-16, y, text="#", fill=color, font=("Arial", 13))
            c.create_oval(x-7, y-5, x+7, y+5, outline=color, width=2,
                          fill=color if size < 8 else PAPER)
            direction = 1 if y > 84 else -1
            stem = x + direction*7
            top = y - direction*32
            if size < 16:
                c.create_line(stem, y, stem, top, width=2, fill=color)
            for k in range({1: 2, 2: 1}.get(size, 0)):
                start = top + direction*6*k
                c.create_line(stem, start, stem+11, start+direction*6,
                              stem+9, start+direction*13, smooth=True, width=2, fill=color)
            if after:
                offset = 9*direction
                c.create_line(x+5, y+offset, x+28, y+offset*2, x+51, y+offset,
                              smooth=True, width=2, fill=color)
        else:
            c.create_text(x, 84, text=label, fill=color)
        tag = f"event{index}"
        c.create_text(x, 174, text=label if not before else "—", fill=color,
                      font=("Arial", 10, "bold"), tags=tag)
        if selected == index:
            c.create_line(x-13, 187, x+13, 187, width=3, fill=TEAL)
        c.create_rectangle(x-24, 5, x+24, 190, outline="", fill="", tags=tag)
        c.tag_bind(tag, "<Button-1>", lambda _, n=index: select(n))
    c.create_line(width-12, 60, width-12, 108, fill=INK, width=2)
    if selected in positions:
        c.xview_moveto(max(0, (positions[selected] - c.winfo_width()/2) / width))
    else:
        c.xview_moveto(0)

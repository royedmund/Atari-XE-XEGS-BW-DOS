"""Franz Gruber, STILLE NACHT, traditional melody in C, 6/8.
Public-domain tune, Hymns of the Living Church (1910), no. 122.
https://hymnary.org/hymn/HoLC1910/122
Each tuple gives the pitch number and duration in sixteenths.
The player uses one POKEY pair. No generated harmony or MIDI is needed.
"""
BPM = 40  # dotted quarters per minute
opening = [(67,3),(69,1),(67,2),(64,6)]
middle = [[(69,4),(69,2),(72,3),(71,1),(69,2)], opening]
bars = [
    opening, opening,
    [(74,4),(74,2),(71,6)],
    [(72,4),(72,2),(67,6)],
    *middle, *middle,
    [(74,4),(74,2),(77,3),(74,1),(71,2)],
    [(72,6),(76,6)],
    [(72,2),(67,2),(64,2),(67,3),(65,1),(62,2)],
    [(60,12)],
]

def events():
    """Send the melody to AUDF3/4, with a small gap for articulation."""
    unit = 60 / (6 * BPM)
    elapsed = 0
    for bar in bars:
        assert sum(duration for _,duration in bar) == 12
        for note,duration in bar:
            yield elapsed*unit,4,note,72
            elapsed += duration
            gap = 0 if elapsed == len(bars)*12 else 0.055
            yield elapsed*unit-gap,4,note,0

def row(note):
    """Map the range C4 to F5 onto the 15 decorated rows."""
    return round((note-60)*14/17)

#!/usr/bin/env python3
"""Total running time of the ISLV library, by part, for size estimates.

Input: a tab-separated inventory of the public ISLV YouTube channel (video id,
seconds, title), one line per video. Output: a small JSON with hours per part
and the method, which lane-plot.py puts on the page.

  python3 content-durations.py INVENTORY.tsv OUT.json [--date YYYY-MM-DD]

The Old Testament is not fully on the channel. The missing books are estimated
from the measured Old Testament signing rate (seconds per verse) and the
standard Protestant verse counts below. Everything estimated is marked so.
"""
import json, re, sys

NT = 'Matthew Mark Luke John Acts Romans Corinthians Galatians Ephesians Philippians Colossians Thessalonians Timothy Titus Philemon Hebrews James Peter Jude Revelation'.split()
OT = ('Genesis Exodus Leviticus Numbers Deuteronomy Joshua Judges Ruth Samuel Kings Chronicles Ezra Nehemiah Esther Job Psalm Psalms Proverbs '
      'Ecclesiastes Song Isaiah Jeremiah Lamentations Ezekiel Daniel Hosea Joel Amos Obadiah Jonah Micah Nahum Habakkuk Zephaniah Haggai Zechariah Malachi').split()
OT_VERSES = 23145
# Verses not on the channel at the inventory date: book, verses in book, verses already published, what is published.
MISSING = [('Numbers', 1288, 54, 'chapter 1 only'), ('Deuteronomy', 959, 0, 'nothing'),
           ('Isaiah', 1292, 0, 'nothing'), ('Jeremiah', 1364, 56, 'chapters 1 and 2 only')]


def main():
    inv, out = sys.argv[1], sys.argv[2]
    date = sys.argv[sys.argv.index('--date') + 1] if '--date' in sys.argv else None
    parts = {k: [0, 0.0] for k in ('nt', 'ot', 'dict', 'stories', 'other')}
    seen = set()
    for line in open(inv):
        f = line.rstrip('\n').split('\t')
        if len(f) < 3 or f[0] in seen:
            continue
        seen.add(f[0])
        sec, title = float(f[1]), f[2]
        if 'Indian Sign Language Version' in title:
            book = next((b for b in NT + OT if re.search(r'\b' + b + r'\b', title, re.I)), None)
            k = 'nt' if book in NT else 'ot' if book in OT else 'stories'
        elif 'Bible Dictionary' in title:
            k = 'dict'
        elif 'Open Bible Stories' in title:
            k = 'stories'
        else:
            k = 'other'
        parts[k][0] += 1
        parts[k][1] += sec
    missing_verses = sum(v - p for _, v, p, _ in MISSING)
    published_verses = OT_VERSES - missing_verses
    rate = parts['ot'][1] / published_verses  # seconds per verse, book introductions included
    h = lambda s: round(s / 3600, 2)
    json.dump(dict(
        source='Public ISLV YouTube channel inventory (video id, duration, title), every video on the channel',
        date=date, videos=len(seen),
        nt=dict(videos=parts['nt'][0], hours=h(parts['nt'][1]), estimated=False),
        ot_published=dict(videos=parts['ot'][0], hours=h(parts['ot'][1]), verses=published_verses, estimated=False),
        ot_missing=dict(hours=h(missing_verses * rate), verses=missing_verses, estimated=True, seconds_per_verse=round(rate, 2),
                        books=[dict(book=b, verses=v - p, published=w, hours=h((v - p) * rate)) for b, v, p, w in MISSING]),
        ot_full=dict(hours=h(parts['ot'][1] + missing_verses * rate), verses=OT_VERSES, estimated=True),
        dictionary=dict(videos=parts['dict'][0], hours=h(parts['dict'][1]), estimated=False),
        stories=dict(videos=parts['stories'][0], hours=h(parts['stories'][1]), estimated=False),
        other=dict(videos=parts['other'][0], hours=h(parts['other'][1]), estimated=False),
    ), open(out, 'w'), indent=1)
    print(open(out).read())


main()

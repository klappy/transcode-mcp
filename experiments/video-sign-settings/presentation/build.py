#!/usr/bin/env python3
"""Build the presentation page: put data.json into template.html as index.html.

data.json comes from extract-data.mjs, run on the published lane plot page's index.html:
  node extract-data.mjs LANE_PLOT_INDEX.html lanes-avg.json
then reshaped to {lanes:[{k, cells:[[w,h,fps,fingers,text,blocks,sharpness,combined,passes]]}], hours:{nt,ot,dict}}.
Scores are the "Average of both" clips view with the page's default rules (lenient floors 65/50/20/80,
order fingers, text, blocks and banding, sharpness, motion; weights 40/25/15/10/10).
"""
import os
here = os.path.dirname(os.path.abspath(__file__))
t = open(os.path.join(here, 'template.html')).read()
d = open(os.path.join(here, 'data.json')).read()
open(os.path.join(here, 'index.html'), 'w').write(t.replace('/*DATA*/', d, 1))
print('index.html written')

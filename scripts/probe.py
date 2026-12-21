"""Probe 5: fill surface Elo for the whole field from Tennis Abstract player pages."""
import sys
sys.path.insert(0, 'scripts')
import fetch
fetch.ta_elo(pages=True)

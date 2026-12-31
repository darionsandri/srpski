"""Checks that this machine can fetch YouTube captions (prints OK or the reason)."""
import sys
from youtube_transcript_api import YouTubeTranscriptApi

VIDEO = "dQw4w9WgXcQ"  # a long-lived public video with captions
try:
    langs = [t.language_code for t in YouTubeTranscriptApi().list(VIDEO)]
    print(f"OK: captions reachable ({len(langs)} tracks)")
except Exception as e:
    print(f"BLOCKED or failed: {type(e).__name__}: {str(e).splitlines()[0][:200]}")
    sys.exit(1)

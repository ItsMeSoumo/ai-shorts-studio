"""Long video -> shortlist of 30 s / 60 s moments -> one edit job per picked clip (ADR-0006).

audio.py       probe, FLAC extract, silence-based chunk plan (each chunk under the Groq upload limit)
transcribe.py  Groq whisper-large-v3 word timestamps per chunk, merged into one transcript
transcript.py  transcript loading and sentence units (what the finder and the UI work with)
finder.py      Claude reads the sentence list and proposes moments with a score and reasons
select.py      pure rules: length range, word snapping, no overlap, "up to N" / Max
pipeline.py    analyze a source folder, cut picked clips
"""

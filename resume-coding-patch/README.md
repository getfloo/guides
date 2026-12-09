# Recover a coding task from a saved patch

With Git and Python 3, run `bash resume-coding-patch/check.sh` from the repo root. A disposable worker saves its patch, and a fresh checkout at the recorded base applies it and passes a test. The temporary repositories are cleaned up. No hosted code is used.

# Temporary encrypted JobApplier recovery transfer

This isolated branch contains an encrypted recovery archive and a downloader for its owner.
The archive includes private settings and is intentionally not published in plaintext.
The password is delivered privately and is not stored in this repository.

Download `download.py`, then run it with Python 3.9 or later and OpenSSL available:

```bash
python3 download.py --destination /srv/dev/projects/jobapplier
```

The downloader prompts for the password, checks every downloaded part and the full
archive, and extracts into a new directory. It refuses to overwrite an existing
project. It does not install dependencies, start the worker or submit applications.

The recovered folder includes Ubuntu and orchestrator handoff instructions, dependency
locks and bundled wheels. The engine/panel is v3.8.3 with the recovered patches through
v1.9.9.1. The private runtime snapshot is from October 27, 2026; later runtime records
and the original Chrome profile were not available in the recovered materials.

This transfer branch does not contain or change the AI-Orchestrator application.

#!/usr/bin/env python3
"""Privacy guard: fail if the owner's legal name appears in any file of the repository.

The name is stored only as SHA-256 hashes of normalised words, so this file does not publish it.
Lines containing 'data controller' are allowed (UK GDPR privacy notices must name the controller).
Run: python3 .github/name-guard.py   (exit 1 lists file:line for each hit)
"""
import hashlib
import itertools
import os
import re
import sys

# sha256 of the lower-cased first name, and of "first last" / "last first" word pairs
SINGLE = {'fcd2b45b8eda145e115dbb448441653fd3575661b8cd5dcc623353444ff9d99d'}
PAIRS = {'4ea70ab7edf19c6d598bfe2b2f0e1ff5cd5dbabe664664d3dc974a6831b0a00f', 'ca0304cc9f95ab380ef358480eb190cd3b278f31e43dd30e0f32be25397c435f'}
WORD = re.compile(r"[a-zà-ÿ]+")


def h(s):
    return hashlib.sha256(s.encode('utf-8')).hexdigest()


def hits(line):
    words = WORD.findall(line.lower())
    for w in words:
        if h(w) in SINGLE:
            return True
    for a, b in itertools.pairwise(words):
        if h(f'{a} {b}') in PAIRS:
            return True
    return False


SKIP_DIRS = {'.git', 'node_modules', '.venv', 'venv', '__pycache__'}


def files():
    for root, dirs, names in os.walk('.'):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in names:
            yield os.path.join(root, name)[2:]


def main():
    bad = []
    for f in sorted(files()):
        try:
            with open(f, 'rb') as fh:
                raw = fh.read()
            if b'\0' in raw[:4096]:
                continue
            text = raw.decode('utf-8')
        except (OSError, UnicodeDecodeError):
            continue
        for n, line in enumerate(text.splitlines(), 1):
            if 'data controller' in line.lower():
                continue
            if hits(line):
                bad.append(f'{f}:{n}')
    if bad:
        print("Privacy guard: the owner's legal name appears in these places. Use the handle instead.")
        print('\n'.join(bad[:200]))
        return 1
    print('Privacy guard: no legal name found.')
    return 0


if __name__ == '__main__':
    sys.exit(main())

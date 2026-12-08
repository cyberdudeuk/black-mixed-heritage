#!/usr/bin/env python3
"""Privacy guard: fail if the owner's legal name appears in any tracked file.

The name is stored only as SHA-256 hashes of normalised words, so this file does not publish it.
Lines containing 'data controller' are allowed (UK GDPR privacy notices must name the controller).
Run: python3 .github/name-guard.py   (exit 1 lists file:line for each hit)
"""
import hashlib
import re
import subprocess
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
    for a, b in zip(words, words[1:]):
        if h(f'{a} {b}') in PAIRS:
            return True
    return False


def main():
    files = subprocess.run(['git', 'ls-files', '-z'], capture_output=True, check=True).stdout.split(b'\0')
    bad = []
    for f in filter(None, files):
        try:
            text = open(f, 'rb').read()
            if b'\0' in text[:4096]:
                continue
            text = text.decode('utf-8')
        except (OSError, UnicodeDecodeError):
            continue
        for n, line in enumerate(text.splitlines(), 1):
            if 'data controller' in line.lower():
                continue
            if hits(line):
                bad.append(f'{f.decode()}:{n}')
    if bad:
        print("Privacy guard: the owner's legal name appears in these places. Use the handle instead.")
        print('\n'.join(bad[:200]))
        return 1
    print('Privacy guard: no legal name found.')
    return 0


if __name__ == '__main__':
    sys.exit(main())

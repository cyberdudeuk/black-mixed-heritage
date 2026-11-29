#!/usr/bin/env python3
"""Every check the main ruleset requires must start on every pull request (D-REQ-01).

A required check that a pull request never triggers stays "pending" for ever, so the merge is blocked
with nothing to fix: pull request 41, which changed only documentation, waited on the two CodeQL analyse
jobs because codeql.yml ran on pull requests only when code changed. This reads .github/rulesets/main.json,
finds the workflow job behind each required check, and fails if that workflow's pull_request trigger is
missing or narrowed by paths, paths-ignore or branches.

Usage: python3 tests/check_required_runs.py [--self-test]
"""
import glob, json, os, re, sys

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def required(ruleset):
    return [c["context"] for r in ruleset["rules"] if r["type"] == "required_status_checks"
            for c in r["parameters"]["required_status_checks"]]


def job_names(job_id, job):
    """The check names a job reports: its name, or its id, with a matrix suffix in brackets."""
    base = str(job.get("name", job_id))
    base = re.sub(r"\s*\$\{\{.*?\}\}", "", base).strip()
    matrix = ((job.get("strategy") or {}).get("matrix") or {})
    names = {base}
    for values in matrix.values():
        if isinstance(values, list):
            names |= {f"{base} ({v})" for v in values}
    return names


def problems(ruleset, workflows):
    out = []
    for ctx in required(ruleset):
        owners = [(path, wf) for path, wf in workflows.items()
                  for jid, job in (wf.get("jobs") or {}).items() if ctx in job_names(jid, job)]
        if not owners:
            out.append(f"{ctx}: no workflow job reports this required check")
            continue
        for path, wf in owners:
            on = wf.get("on", wf.get(True))  # YAML 1.1 reads the key `on` as True
            if isinstance(on, str):
                on = {on: None}
            elif isinstance(on, list):
                on = {k: None for k in on}
            on = on or {}
            if "pull_request" not in on and "pull_request_target" not in on:
                out.append(f"{ctx}: {path} does not run on pull requests")
                continue
            trig = on.get("pull_request", on.get("pull_request_target")) or {}
            for key in ("paths", "paths-ignore", "branches-ignore"):
                if key in trig:
                    out.append(f"{ctx}: {path} narrows pull_request with {key}, so some pull requests never start it")
            if "branches" in trig and "main" not in trig["branches"]:
                out.append(f"{ctx}: {path} runs on pull requests only for {trig['branches']}, not main")
    return out


def load():
    ruleset = json.load(open(os.path.join(ROOT, ".github", "rulesets", "main.json")))
    workflows = {os.path.relpath(p, ROOT): yaml.safe_load(open(p))
                 for p in sorted(glob.glob(os.path.join(ROOT, ".github", "workflows", "*.yml")))}
    return ruleset, workflows


def self_test():
    rs = {"rules": [{"type": "required_status_checks",
                     "parameters": {"required_status_checks": [{"context": "analyse (actions)"}, {"context": "privacy"}]}}]}
    good = {"a.yml": {"on": {"pull_request": None}, "jobs": {"analyse": {"strategy": {"matrix": {"language": ["actions"]}}}}},
            "b.yml": {True: {"pull_request": None}, "jobs": {"privacy": {}}}}
    cases = [
        ("passes when every required check runs on every pull request", good, 0),
        ("catches a paths filter (D-REQ-01)",
         dict(good, **{"a.yml": {"on": {"pull_request": {"paths": ["src/**"]}}, "jobs": good["a.yml"]["jobs"]}}), 1),
        ("catches paths-ignore", dict(good, **{"b.yml": {"on": {"pull_request": {"paths-ignore": ["docs/**"]}}, "jobs": {"privacy": {}}}}), 1),
        ("catches a workflow that only runs on push", dict(good, **{"b.yml": {"on": {"push": None}, "jobs": {"privacy": {}}}}), 1),
        ("catches a required check that no job reports", {"a.yml": good["a.yml"]}, 1),
    ]
    failed = 0
    for label, wfs, want in cases:
        got = len(problems(rs, wfs))
        ok = (got == 0) if want == 0 else (got >= want)
        print(("caught " if want else "ok     ") + label if ok else "MISSED " + label)
        failed += not ok
    return failed


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        sys.exit(1 if self_test() else 0)
    found = problems(*load())
    for p in found:
        print("FAIL D-REQ-01 " + p)
    print(f"required checks run on every pull request: {len(found)} problem(s)")
    sys.exit(1 if found else 0)

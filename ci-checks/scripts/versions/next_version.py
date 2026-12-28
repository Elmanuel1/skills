#!/usr/bin/env python3
"""Prints the version for the commit that is checked out, or nothing when it already has one.

Usage: next_version.py   (reads the git repository in the current folder)
Each merge raises the last number: v1.0.1, v1.0.2.
"""
import re
import subprocess

VERSION = re.compile(r"v(\d+)\.(\d+)\.(\d+)")


def versions(*where):
    tags = subprocess.run(["git", "tag", *where], check=True, capture_output=True, text=True).stdout.split()
    return [tuple(map(int, found.groups())) for tag in tags if (found := VERSION.fullmatch(tag))]


def next_version():
    if versions("--points-at", "HEAD"):
        return ""
    major, minor, patch = max(versions("--merged", "HEAD"), default=(1, 0, -1))
    return f"v{major}.{minor}.{patch + 1}"


if __name__ == "__main__":
    print(next_version())

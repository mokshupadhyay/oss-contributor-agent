#!/usr/bin/env python3
"""SessionStart hook: tell the model where this plugin's scripts live.

Prints one line. It writes nothing and reads only the profile name.
"""
import json
import os

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
home = os.environ.get("OSS_AGENT_HOME", os.path.expanduser("~/.oss-agent"))
profile = "not set up (run /oss-contributor:setup)"
try:
    with open(os.path.join(home, "config.json")) as handle:
        profile = "profile " + json.load(handle).get("profile", "drafter")
except (OSError, ValueError):
    pass
print("oss-contributor: scripts at %s/scripts, agent home %s, %s." % (root, home, profile))

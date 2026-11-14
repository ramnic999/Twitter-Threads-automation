"""Checks that the X and Threads keys work, without posting anything.

It asks each platform "who am I?" and prints the account name.
"""

import os
import sys

import requests
from requests_oauthlib import OAuth1Session

ok = True

print("--- X ---")
# Shape check (never prints the keys themselves). Normal lengths for X keys:
EXPECTED = {"X_API_KEY": "25", "X_API_SECRET": "50", "X_ACCESS_TOKEN": "about 50, starts with digits and a dash",
            "X_ACCESS_TOKEN_SECRET": "45"}
for name, normal in EXPECTED.items():
    v = os.getenv(name, "")
    notes = []
    if not v:
        notes.append("EMPTY")
    if v != v.strip():
        notes.append("has spaces/newline at the start or end")
    if " " in v.strip():
        notes.append("has a space inside")
    if name == "X_ACCESS_TOKEN" and v and "-" not in v:
        notes.append("no dash: this doesn't look like an Access Token")
    print(f"{name}: {len(v.strip())} chars (normal: {normal}) {'; '.join(notes)}")

# Test the Consumer Key + Secret on their own (app-only login).
r = requests.post("https://api.x.com/oauth2/token", timeout=30,
                  auth=(os.getenv("X_API_KEY", "").strip(), os.getenv("X_API_SECRET", "").strip()),
                  data={"grant_type": "client_credentials"})
if r.ok:
    print("Consumer Key + Consumer Secret: OK, they match each other.")
else:
    print(f"Consumer Key + Consumer Secret: WRONG ({r.status_code}). One of these two is not right.")
try:
    session = OAuth1Session(
        os.environ["X_API_KEY"].strip(),
        client_secret=os.environ["X_API_SECRET"].strip(),
        resource_owner_key=os.environ["X_ACCESS_TOKEN"].strip(),
        resource_owner_secret=os.environ["X_ACCESS_TOKEN_SECRET"].strip(),
    )
    r = session.get("https://api.x.com/2/users/me", timeout=30)
    if r.ok:
        print(f"OK: keys work for @{r.json()['data']['username']}")
    else:
        ok = False
        print(f"PROBLEM: X said {r.status_code}: {r.text[:300]}")
except KeyError as e:
    ok = False
    print(f"PROBLEM: missing GitHub secret {e}")

print("--- Threads ---")
token = os.getenv("THREADS_ACCESS_TOKEN")
if not token:
    print("Not set up yet (THREADS_ACCESS_TOKEN secret is missing).")
else:
    r = requests.get("https://graph.threads.net/v1.0/me", timeout=30,
                     params={"fields": "username", "access_token": token})
    if r.ok:
        print(f"OK: token works for @{r.json().get('username')}")
    else:
        ok = False
        print(f"PROBLEM: Threads said {r.status_code}: {r.text[:300]}")

sys.exit(0 if ok else 1)

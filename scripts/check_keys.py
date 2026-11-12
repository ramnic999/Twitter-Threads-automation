"""Checks that the X and Threads keys work, without posting anything.

It asks each platform "who am I?" and prints the account name.
"""

import os
import sys

import requests
from requests_oauthlib import OAuth1Session

ok = True

print("--- X ---")
try:
    session = OAuth1Session(
        os.environ["X_API_KEY"],
        client_secret=os.environ["X_API_SECRET"],
        resource_owner_key=os.environ["X_ACCESS_TOKEN"],
        resource_owner_secret=os.environ["X_ACCESS_TOKEN_SECRET"],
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

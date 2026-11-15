"""Clear all arq job keys from Redis without affecting other data."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import redis

from app.config import settings


def main():
    r = redis.from_url(settings.REDIS_URL)
    keys = r.keys("arq:*")
    if keys:
        r.delete(*keys)
        print(f"Deleted {len(keys)} arq keys")
    else:
        print("No arq keys found — queue is clean")


if __name__ == "__main__":
    main()

import os

# Settings refuse to load without a private key; tests use a throwaway one.
os.environ.setdefault("SECRET_KEY", "test-only-key-not-used-anywhere-else-0123456789")

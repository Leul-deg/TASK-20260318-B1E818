import os

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./test_unit.db")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ.setdefault("ENCRYPTION_KEY", "2uGlfRzH5fW6P7W_ZC_hPImz4leYfRj7b2owP8ut5Cc=")
os.environ.setdefault("ACCESS_TOKEN_EXPIRE_MINUTES", "30")

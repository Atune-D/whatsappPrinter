import redis
from app.core.config import settings

# Create Redis client
redis_client = redis.from_url(
    settings.REDIS_URL,
    encoding="utf-8",
    decode_responses=True
)


def get_redis() -> redis.Redis:
    """Get Redis client."""
    return redis_client


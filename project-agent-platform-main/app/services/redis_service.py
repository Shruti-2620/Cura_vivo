import redis
import os
import logging
from dotenv import load_dotenv

load_dotenv()

class RedisClient:
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(RedisClient, cls).__new__(cls)
            cls._instance.logger = logging.getLogger("app.services.redis")
            cls._instance.client = cls._instance._connect()
            cls._instance.async_client = None # Cache for async client
        return cls._instance

    def _connect(self):
        try:
            # Default to local Redis if not specified
            host = os.getenv("REDIS_HOST", "localhost")
            port = int(os.getenv("REDIS_PORT", 6379))
            password = os.getenv("REDIS_PASSWORD", None)
            ssl = os.getenv("REDIS_SSL", "False").lower() == "true"
            
            self.logger.info(f"Connecting to Redis at {host}:{port} (SSL={ssl})...")
            
            r = redis.Redis(
                host=host,
                port=port,
                password=password,
                ssl=ssl,
                decode_responses=True, # Critical: Returns strings instead of bytes
                socket_timeout=10,
                socket_connect_timeout=10
            )
            
            # Ping to verify connection
            if r.ping():
                self.logger.info("✅ Redis: Connected successfully")
                return r
        except Exception as e:
            self.logger.error(f"❌ Redis: Connection failed - {str(e)}")
            return None

    def get_client(self):
        if not self.client:
             self.client = self._connect()
        return self.client

    # --- HELPER OPERATIONS ---
    
    def set_ex(self, key, value, seconds):
        """Set key with expiration"""
        if self.client:
            try:
                return self.client.setex(key, seconds, value)
            except Exception as e:
                self.logger.error(f"Redis SETEX error: {e}")
        return False

    def get(self, key):
        """Get value by key"""
        if self.client:
            try:
                return self.client.get(key)
            except Exception as e:
                self.logger.error(f"Redis GET error: {e}")
        return None

    def delete(self, key):
        """Delete key"""
        if self.client:
            try:
                return self.client.delete(key)
            except Exception as e:
                self.logger.error(f"Redis DELETE error: {e}")
        return False
    
    def incr(self, key):
        """Increment integer value (Atomic)"""
        if self.client:
            try:
                return self.client.incr(key)
            except Exception as e:
                self.logger.error(f"Redis INCR error: {e}")
        return None

    def expires(self, key, seconds):
        """Set expiration on existing key"""
        if self.client:
            try:
                return self.client.expire(key, seconds)
            except Exception as e:
                self.logger.error(f"Redis EXPIRE error: {e}")
        return False

    # --- ASYNC SUPPORT ---
    def get_async_client(self):
        """
        Returns a shared redis.asyncio.Redis client.
        Crucial for high-throughput endpoints to avoid blocking the event loop.
        """
        if self.async_client and not os.getenv("TESTING"):
            return self.async_client

        try:
            import redis.asyncio as redis_async
            host = os.getenv("REDIS_HOST", "localhost")
            port = int(os.getenv("REDIS_PORT", 6379))
            password = os.getenv("REDIS_PASSWORD", None)
            ssl = os.getenv("REDIS_SSL", "False").lower() == "true"
            
            self.async_client = redis_async.Redis(
                host=host,
                port=port,
                password=password,
                ssl=ssl,
                decode_responses=True,
                socket_timeout=10,
                socket_connect_timeout=10
            )
            return self.async_client
        except ImportError:
            self.logger.error("redis.asyncio not available. Install 'redis' package >= 4.2.0")
            return None
        except Exception as e:
            self.logger.error(f"Async Redis Init Error: {e}")
            return None

# Global instance
redis_client = RedisClient()


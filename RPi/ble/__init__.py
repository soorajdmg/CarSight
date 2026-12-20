try:
    from .server import BLEServer
except ImportError:
    class BLEServer:
        """No-op stub used when dbus_next is unavailable (non-Linux)."""
        def __init__(self, **kwargs): pass
        async def start(self): pass
        async def stop(self): pass

__all__ = ['BLEServer']
""" for better linting
dbus generates call_register_application and call_unregister_application
in runtime, so without this, linters will complain.

with this, the manager creation will need to be cast to specifc class:
    adv_mgr = cast(AdvertisingManager, proxy.get_interface(...))
"""

from dbus_next.signature import Variant
from typing import Protocol, Any

class GattManager(Protocol):
    async def call_register_application(
        self,
        application: str,
        options: dict[str, Variant],
    ) -> None:
        ...

    async def call_unregister_application(
        self,
        application: str,
    ) -> None:
        ...


class AdvertisingManager(Protocol):
    async def call_register_advertisement(
        self,
        advertisement: str,
        options: dict[str, Variant],
    ) -> None:
        ...

    async def call_unregister_advertisement(
        self,
        advertisement: str,
    ) -> None:
        ...

class ObjectManager(Protocol):
    async def call_get_managed_objects(self) -> dict[str, dict[str, dict[str, Any]]]: ...

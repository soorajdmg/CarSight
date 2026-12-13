import asyncio
from typing import cast
from defs import UUID, DBUS, BLE

from dbus_next.aio.message_bus import MessageBus
from dbus_next.constants import BusType
from dbus_next.service import ServiceInterface

from data_service import DataService
from .codec import serialize_record 
from .service_if import GattIf, SensorIf, AdvIf, NavIf, AppIf
from .protocols import GattManager, AdvertisingManager
from log import *

ADAPTER = "/org/bluez/hci0"
POLL_INTERVAL = 0.1
SENSOR_CHARACTERISTICS = {
    UUID.FUEL: "fuel",
    UUID.SPEEDOMETER: "speedometer",
    UUID.TURN_INDICATOR: "turn_indicator",
}

class BLEServer:
    advertisement: AdvIf
    gatt_svc: GattIf
    bus: MessageBus
    def __init__(
        self,
        data_service: DataService,
        adapter: str = ADAPTER,
        poll_interval: float = POLL_INTERVAL,
    ):
        self.data_service = data_service
        self.adapter = adapter
        self.poll_interval = poll_interval
        self.characteristics: dict[UUID, SensorIf] = {}
        self.objects: dict[str, ServiceInterface] = {}
        self._running = False
        info("Initialized BLE service", __name__, "BLEServer", "__init__")

    def build_application(self):
        self.gatt_svc = GattIf(BLE.SERVICE_PATH)
        self.objects[BLE.SERVICE_PATH] = self.gatt_svc

        # Sensor characteristics.
        for index, sens_id in enumerate(SENSOR_CHARACTERISTICS):
            path = BLE.SERVICE_PATH + f"/char{index}"
            chara = SensorIf(path, BLE.SERVICE_PATH, sens_id)
            self.characteristics[sens_id] = chara
            self.gatt_svc.characteristics.append(path)
            self.objects[path] = chara
        
        # Navigation characteristic.
        nav_path = BLE.SERVICE_PATH + "/char3"
        navigation = NavIf(nav_path, BLE.SERVICE_PATH, self.data_service)
        self.gatt_svc.characteristics.append(nav_path)
        self.objects[nav_path] = navigation
        
        # Object manager.
        self.application = AppIf(BLE.APP_PATH, self.objects)
        self.bus.export(BLE.APP_PATH, self.application)
        
        # Export all service/characteristic objects.
        for path, interfaces in self.objects.items():
            self.bus.export(path, interfaces)

    async def register_gatt(self):
        introspection = await self.bus.introspect(
            DBUS.BLUEZ_SERVICE,
            self.adapter
        )
        proxy = self.bus.get_proxy_object(
            DBUS.BLUEZ_SERVICE,
            self.adapter,
            introspection
        )
        manager = cast(
            GattManager,
            proxy.get_interface("org.bluez.GattManager1")
        )

        await manager.call_register_application(BLE.APP_PATH, {})
        info("GATT application registered", __name__)

    async def start_advertising(self):
        self.advertisement = AdvIf(BLE.ADV_PATH)
        self.bus.export(BLE.ADV_PATH, self.advertisement)

        introspection = await self.get_introspection()
        proxy = self.bus.get_proxy_object(DBUS.BLUEZ_SERVICE, self.adapter, introspection)
        pif = proxy.get_interface("org.bluez.LEAdvertisingManager1")
        manager = cast(AdvertisingManager, pif)
        await manager.call_register_advertisement(BLE.ADV_PATH,{})
        info("BLE advertising started", __name__)

    async def sensor_loop(self):
        info("Sensor notification loop started", __name__)
        while self._running:
            try:
                snap = self.data_service.get_sensor_snapshot()
                for sens_id, chara in self.characteristics.items():
                    rec = snap.get(sens_id)
                    if rec is None:
                        continue
                    payload = serialize_record(rec)
                    chara.update(payload)
            except Exception:
                exception("Error updating sensor characteristics", __name__)
            await asyncio.sleep(self.poll_interval)

    async def start(self):
        info("BLE server starting...", __name__, "BLEServer", "start")
        self.bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
        self.build_application()
        await self.register_gatt()
        await self.start_advertising()
        self._running = True
        info("BLE server running", __name__, "BLEServer", "start")
        await self.sensor_loop()

    async def get_introspection(self):
        return await self.bus.introspect(DBUS.BLUEZ_SERVICE, self.adapter)

    async def stop(self):
        info("Stopping server", __name__, "BLEServer", "stop")
        if self.bus is None:
            return
        try:
            introspection = await self.get_introspection()
            proxy = self.bus.get_proxy_object(
                DBUS.BLUEZ_SERVICE,
                self.adapter,
                introspection,
            )
            advertising_manager = cast(
                AdvertisingManager,
                proxy.get_interface("org.bluez.LEAdvertisingManager1")
            )
            gatt_manager = cast(
                GattManager,
                proxy.get_interface("org.bluez.GattManager1")
            )

            await advertising_manager.call_unregister_advertisement(BLE.ADV_PATH)
            await gatt_manager.call_unregister_application(BLE.APP_PATH)
        except Exception:
            exception("Error unregistering BLE application", __name__, "BLEServer", "stop")
        self.bus.disconnect()
        self._running = False
        info("BLE server stopped", __name__)

import asyncio
from typing import cast, Optional
from defs import UUID, DBUS, BLE, DEFAULT_ADAPTER, SENSOR_NAME, BLUEZ_RULES

from dbus_next.aio.message_bus import MessageBus
from dbus_next.constants import BusType, MessageType
from dbus_next.message import Message
from dbus_next.service import ServiceInterface

from data_service import DataService
from .codec import serialize_record 
from .service_if import GattIf, SensorIf, AdvIf, NavIf, AppIf
from .protocols import GattManager, AdvertisingManager, ObjectManager
from log import *

POLL_INTERVAL = 0.1

class BLEServer:
    advertisement: AdvIf
    gatt_svc: GattIf
    def __init__(
        self,
        data_service: DataService,
        adapter: str = DEFAULT_ADAPTER,
        poll_interval: float = POLL_INTERVAL,
    ):
        self.data_service = data_service
        self.adapter = adapter
        self.poll_interval = poll_interval
        self.characteristics: dict[UUID, SensorIf] = {}
        self.objects: dict[str, ServiceInterface] = {}
        self._running = False
        self._stop_event = asyncio.Event()
        self._startup_lock = asyncio.Lock()
        self._gatt_registered = False
        self._advertisement_registered = False
        self._connected_devices: set[str] = set()
        self._connected_device_names: dict[str, str] = {}
        self._connection_order: list[str] = []
        self.bus: Optional[MessageBus] = None
        info("Initialized BLE service", __name__, "__init__")

    def build_application(self):
        self.gatt_svc = GattIf(BLE.SERVICE_PATH)
        self.objects[BLE.SERVICE_PATH] = self.gatt_svc
        
        if self.bus is None: raise Exception("no bus")
        
        # Sensor characteristics.
        for index, sens_id in enumerate(SENSOR_NAME):
            path = BLE.SERVICE_PATH + f"/char{index}"
            chara = SensorIf(path, BLE.SERVICE_PATH, sens_id)
            self.characteristics[sens_id] = chara
            self.gatt_svc.characteristics.append(path)
            self.objects[path] = chara
        
        # Navigation characteristic.
        nav_path = BLE.SERVICE_PATH + "/charnav"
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
        proxy = await self.get_proxy_from_path()
        
        manager = cast(
            GattManager,
            proxy.get_interface("org.bluez.GattManager1")
        )

        await manager.call_register_application(BLE.APP_PATH, {})
        self._gatt_registered = True
        info("GATT application registered", __name__)

    async def start_advertising(self):
        if self.bus is None: raise Exception("no bus")

        self.advertisement = AdvIf(BLE.ADV_PATH)
        self.bus.export(BLE.ADV_PATH, self.advertisement)

        proxy = await self.get_proxy_from_path()
        pif = proxy.get_interface("org.bluez.LEAdvertisingManager1")
        manager = cast(AdvertisingManager, pif)
        await manager.call_register_advertisement(BLE.ADV_PATH,{})
        self._advertisement_registered = True
        info("BLE advertising started", __name__)

    async def sensor_loop(self):
        info("Sensor notification loop started", __name__)
        while self._running:
            try:
                snap = self.data_service.get_data_snapshot()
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
        info("BLE server starting", __name__, "start")
        async with self._startup_lock:
            if self._stop_event.is_set():
                return
            self.bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
            self.bus.add_message_handler(self._handle_ble_signal)
            await self._add_signal_matches()
            await self._sync_connected_devices()
            self.build_application()
            await self.register_gatt()
            await self.start_advertising()
            self._running = True

        info("BLE server running", __name__, "start")
        try:
            await self.sensor_loop()
        finally:
            self._running = False

    async def _add_signal_matches(self) -> None:
        """Ask the system bus to deliver the BlueZ signals to track."""
        if self.bus is None:
            return
        for rule in BLUEZ_RULES:
            reply = await self.bus.call(Message(
                destination="org.freedesktop.DBus",
                path="/org/freedesktop/DBus",
                interface="org.freedesktop.DBus",
                member="AddMatch",
                signature="s",
                body=[rule],
            ))
            if reply is None:
                warn(f"No reply obtained for {rule}", __name__)
            elif reply.message_type == MessageType.ERROR:
                warn(f"Could not subscribe to BlueZ signal: {reply.body}", __name__, "_add_signal_matches")

    async def _remove_signal_matches(self) -> None:
        if self.bus is None:
            return
        for rule in BLUEZ_RULES:
            try:
                await self.bus.call(Message(
                    destination="org.freedesktop.DBus",
                    path="/org/freedesktop/DBus",
                    interface="org.freedesktop.DBus",
                    member="RemoveMatch",
                    signature="s",
                    body=[rule],
                ))
            except Exception as exc:
                warn(f"Could not remove D-Bus signal match: {exc}", __name__)

    @staticmethod
    def _variant_value(value):
        """Unwrap dbus-next Variant values while accepting plain values in tests."""
        return getattr(value, "value", value)

    @classmethod
    def _friendly_name(cls, properties: dict) -> str:
        """Prefer BlueZ Alias (user-friendly name), then remote Name."""
        alias = cls._variant_value(properties.get("Alias"))
        name = cls._variant_value(properties.get("Name"))
        return str(alias or name or "").strip()

    def _publish_connected_device(self) -> None:
        """Publish the most recently connected still-connected device to DataService."""
        active_path = next(
            (path for path in reversed(self._connection_order)
             if path in self._connected_devices),
            None,
        )
        if active_path is None:
            self.data_service.set_connected_device(False)
            return

        name = self._connected_device_names.get(active_path, "")
        if not name:
            # A BlueZ object path ends in the device address; do not mistake it
            # for a friendly name. The UI can display a neutral fallback.
            name = "Unknown device"
        self.data_service.set_connected_device(True, name)

    def _set_connected_devices(
        self,
        devices: set[str],
        names: Optional[dict] = None,
        preferred_path: Optional[str] = None,
    ) -> None:
        previous = self._connected_devices
        self._connected_devices = set(devices)

        if names:
            self._connected_device_names.update(
                {path: name for path, name in names.items() if name}
            )

        # Preserve connection recency and append newly connected devices.
        self._connection_order = [
            path for path in self._connection_order if path in self._connected_devices
        ]
        for path in self._connected_devices - previous:
            self._connection_order.append(path)
        if preferred_path and preferred_path in self._connected_devices:
            if preferred_path in self._connection_order:
                self._connection_order.remove(preferred_path)
            self._connection_order.append(preferred_path)

        for path in list(self._connected_device_names):
            if path not in self._connected_devices:
                self._connected_device_names.pop(path, None)

        self._publish_connected_device()
        info(f"BLE connected devices: {len(self._connected_devices)}", __name__)

    async def _sync_connected_devices(self) -> None:
        """Read existing BlueZ devices and names so startup state is accurate."""
        if self.bus is None:
            return
        try:
            proxy = await self.get_proxy_from_path("/")
            object_manager = cast(
                ObjectManager,
                proxy.get_interface(DBUS.OM_IF)
            )
            objects = await object_manager.call_get_managed_objects()

            connected: set[str] = set()
            names: dict[str, str] = {}
            for path, interfaces in objects.items():
                if not path.startswith(self.adapter + "/"):
                    continue

                device = interfaces.get(DBUS.LE_DEV_IF)
                if device is None:
                    continue

                friendly_name = self._friendly_name(device)
                if friendly_name:
                    names[path] = friendly_name

                value = device.get("Connected")
                if value is not None and bool(self._variant_value(value)):
                    connected.add(path)

            # Deterministic startup ordering when more than one device is connected.
            self._connection_order = sorted(connected)
            self._connected_devices = set(connected)
            self._connected_device_names.update(names)
            self._publish_connected_device()

        except Exception as exc:
            warn(f"Could not read initial BLE connection state: {exc}", __name__)
            self.data_service.set_connected_device(False)

    async def _refresh_device_properties(self, path: str) -> None:
        """Fetch Alias/Name after a connection signal if BlueZ did not include them."""
        if self.bus is None or path not in self._connected_devices:
            return
        try:
            reply = await self.bus.call(Message(
                destination=DBUS.BLUEZ_SERVICE,
                path=path,
                interface=DBUS.PROP_IF,
                member="GetAll",
                signature="s",
                body=[DBUS.LE_DEV_IF],
            ))
            if reply is None or reply.message_type == MessageType.ERROR or not reply.body:
                return
            properties = reply.body[0]
            name = self._friendly_name(properties)
            if name and path in self._connected_devices:
                self._connected_device_names[path] = name
                self._publish_connected_device()
        except Exception as exc:
            warn(f"Could not retrieve BLE device name for {path}: {exc}", __name__)

    def _handle_ble_signal(self, message: Message) -> bool:
        if message.message_type != MessageType.SIGNAL:
            return False

        if (
            message.interface == DBUS.PROP_IF
            and message.member == "PropertiesChanged"
            and message.path
            and message.path.startswith(self.adapter + "/")
            and len(message.body) >= 2
            and message.body[0] == DBUS.LE_DEV_IF
        ):
            path = message.path
            changed = message.body[1]
            info(f"Got BlueZ device properties: {changed}", __name__)

            name = self._friendly_name(changed)
            if name:
                self._connected_device_names[path] = name
                if path in self._connected_devices:
                    self._publish_connected_device()

            connected_value = changed.get("Connected")
            if connected_value is not None:
                connected = bool(self._variant_value(connected_value))
                devices = set(self._connected_devices)
                if connected:
                    devices.add(path)
                    self._set_connected_devices(devices, preferred_path=path)
                    # Name is not guaranteed to be part of Connected's changed properties.
                    asyncio.create_task(self._refresh_device_properties(path))
                else:
                    devices.discard(path)
                    self._set_connected_devices(devices)

        elif (
            message.interface == DBUS.OM_IF
            and message.member == "InterfacesRemoved"
            and len(message.body) >= 2
        ):
            object_path, interfaces = message.body[0], message.body[1]
            if DBUS.LE_DEV_IF in interfaces and object_path in self._connected_devices:
                devices = set(self._connected_devices)
                devices.discard(object_path)
                self._set_connected_devices(devices)

        return False

    async def get_proxy_from_path(self, path:str = ""):
        if self.bus is None: raise Exception("no bus")

        p = path if path else self.adapter
        introspection = await self.bus.introspect(DBUS.BLUEZ_SERVICE, p)
        return self.bus.get_proxy_object(DBUS.BLUEZ_SERVICE, p, introspection)

    async def stop(self):
        info("Stopping server", __name__, "stop")
        self._stop_event.set()
        self._running = False

        async with self._startup_lock:
            if self.bus is None:
                self.data_service.set_device_connected(False)
                return

            try:
                proxy = await self.get_proxy_from_path()

                if self._advertisement_registered:
                    try:
                        manager = cast(
                            AdvertisingManager,
                            proxy.get_interface(DBUS.LE_ADV_MANAGER_IF),
                        )
                        await manager.call_unregister_advertisement(BLE.ADV_PATH)
                        self._advertisement_registered = False
                    except Exception as exc:
                        exception(f"Advertisement unregister failed: {exc}", __name__)

                if self._gatt_registered:
                    try:
                        manager = cast(
                            GattManager,
                            proxy.get_interface(DBUS.GATT_MANAGER_IF),
                        )
                        await manager.call_unregister_application(BLE.APP_PATH)
                        self._gatt_registered = False
                    except Exception as exc:
                        exception(f"GATT unregister failed: {exc}", __name__)
            except Exception as exc:
                exception(f"Error unregistering BLE application: {exc}", __name__)
            finally:
                try:
                    await self._remove_signal_matches()
                    self.bus.remove_message_handler(self._handle_ble_signal)
                except Exception as exc:
                    warn(f"Error removing BLE signal handler: {exc}", __name__)
                self.bus.disconnect()
                self.bus = None
                self._set_connected_devices(set())

        info("BLE server stopped", __name__)

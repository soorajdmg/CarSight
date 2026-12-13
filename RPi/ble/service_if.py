import math

from dbus_next.signature import Variant
from dbus_next.constants import PropertyAccess
from dbus_next.service import ServiceInterface, method, dbus_property

from defs import UUID
from log import *
from .codec import decode_json

class GattIf(ServiceInterface):
    def __init__(self, path: str):
        super().__init__("org.bluez.GattService1")
        self.path = path
        self.characteristics: list[str] = []
    
    @dbus_property(access=PropertyAccess.READ)
    def UUID(self) -> "s": # type: ignore
        return UUID.SERVICE
    
    @dbus_property(access=PropertyAccess.READ)
    def Primary(self) -> "b": # type: ignore
        return True
    
    @dbus_property(access=PropertyAccess.READ)
    def Characteristics(self) -> "ao": # type: ignore
        return self.characteristics

class SensorIf(ServiceInterface):
    def __init__(
        self,
        path: str,
        service_path: str,
        sensor_uuid: UUID,
    ):
        super().__init__("org.bluez.GattCharacteristic1")
        self.path = path
        self.service_path = service_path
        self.sensor_uuid = sensor_uuid.value
        self._value = b"{}"
        self.notifying = False
    
    @dbus_property(access=PropertyAccess.READ)
    def UUID(self) -> "s": # type: ignore
        return self.sensor_uuid
    
    @dbus_property(access=PropertyAccess.READ)
    def Service(self) -> "o": # type: ignore
        return self.service_path
    
    @dbus_property(access=PropertyAccess.READ)
    def Flags(self) -> "as":# type: ignore
        return ["read", "notify"]
    
    @dbus_property(access=PropertyAccess.READ)
    def Notifying(self) -> "b": # type: ignore
        return self.notifying
    
    @dbus_property(access=PropertyAccess.READ)
    def Value(self) -> "ay": # type: ignore
        return self._value
    @method()
    def ReadValue(self, options: "a{sv}") -> "ay": # type: ignore
        return self._value
    @method()
    def StartNotify(self):
        if self.notifying:
            return
        self.notifying = True
        self.emit_properties_changed({
            "Notifying": True,
        })
        info(f"Client subscribed: {self.sensor_uuid}", __name__, "SensorIf", "StartNotify")
    @method()
    def StopNotify(self):
        if not self.notifying:
            return
        self.notifying = False
        self.emit_properties_changed({
            "Notifying": False,
        })
        info(f"Client unsubscribed: {self.sensor_uuid}", __name__, "SensorIf", "StopNotify")
    def update(self, payload: bytes):
        if payload == self._value:
            return
        self._value = payload
        if self.notifying:
            self.emit_properties_changed({
                "Value": self._value,
            })

class NavIf(ServiceInterface):
    def __init__(
        self,
        path: str,
        service_path: str,
        data_service,
    ):
        super().__init__("org.bluez.GattCharacteristic1")
        self.path = path
        self.service_path = service_path
        self.data_service = data_service
    
    @dbus_property(access=PropertyAccess.READ)
    def UUID(self) -> "s": # type: ignore
        return UUID.NAV_WRITE.value
    
    @dbus_property(access=PropertyAccess.READ)
    def Service(self) -> "o": # type: ignore
        return self.service_path
    
    @dbus_property(access=PropertyAccess.READ)
    def Flags(self) -> "as": # type: ignore
        return ["write", "write-without-response"]
    
    @dbus_property(access=PropertyAccess.READ)
    def Notifying(self) -> "b": # type: ignore
        return False
    @method()
    def WriteValue(self,value: "ay", options: "a{sv}"): # type: ignore
        try:
            payload = decode_json(bytes(value))
            self.process_navigation(payload)
        except (ValueError, TypeError, KeyError) as exc:
            warn(f"Invalid navigation command: {exc}", __name__, "NavIf", "WriteValue")
            # BlueZ returns a D-Bus method error to the client.
            from dbus_next.errors import DBusError
            raise DBusError(
                "org.bluez.Error.InvalidValueLength",
                str(exc),
            )
    def process_navigation(self, payload: dict):
        maneuver = payload.get("maneuver")
        distance_m = payload.get("distance_m")
        allowed_maneuvers = {
            "clear",
            "straight",
            "left",
            "right",
            "slightLeft",
            "slightRight",
            "uTurn",
            "roundabout",
            "arrive",
        }
        if maneuver not in allowed_maneuvers:
            raise ValueError("Unknown maneuver")
        if (
            isinstance(distance_m, bool)
            or not isinstance(distance_m, (int, float))
            or not math.isfinite(distance_m)
            or distance_m < 0
        ):
            raise ValueError("Invalid distance_m")
        distance_m = float(distance_m)
        if distance_m > 10_000_000:
            raise ValueError("Distance is too large")
        # Update DataService.
        self.data_service.update_navigation(
            maneuver=maneuver,
            distance_m=distance_m,
        )
        info(f"Navigation updated: {maneuver}, {distance_m} m", __name__, "NavIf", "process_navigation")

class AdvIf(ServiceInterface):
    def __init__(self, path: str):
        super().__init__("org.bluez.LEAdvertisement1")
        self.path = path
        self._tx_power = 0  # Valid range: -127 to +20 dBm
    
    @dbus_property(access=PropertyAccess.READ)
    def Type(self) -> "s": # type: ignore
        return "peripheral"
    
    @dbus_property(access=PropertyAccess.READ)
    def ServiceUUIDs(self) -> "as": # type: ignore
        return [UUID.SERVICE]
    
    @dbus_property(access=PropertyAccess.READ)
    def LocalName(self) -> "s": # type: ignore
        return "SensorBoard"
    
    @dbus_property(access=PropertyAccess.READWRITE)
    def TxPower(self) -> 'n':  # type: ignore
        return self._tx_power

    @TxPower.setter
    def TxPower(self, value: 'n'):  # type: ignore
        self._tx_power = value
    
    @method()
    def Release(self):
        info("Advertisement released", __name__, "AdvIF.Release")

class AppIf(ServiceInterface):
    """D-Bus Object Manager"""

    def __init__(self, path: str, objects: dict):
        super().__init__("org.freedesktop.DBus.ObjectManager")
        self.path = path
        self.objects = objects
    
    @method()
    def GetManagedObjects(self) -> "a{oa{sa{sv}}}": # type: ignore
        result = {}
        for path, interfaces in self.objects.items():
            result[path] = {}
            for interface in interfaces:
                name = interface.name
                properties = {}
                for prop in interface.introspect().properties:
                    if prop.access.value not in ("read", "readwrite"):
                        continue
                    value = getattr(interface, prop.name)
                    properties[prop.name] = Variant(prop.type,value)
                result[path][name] = properties
        return result

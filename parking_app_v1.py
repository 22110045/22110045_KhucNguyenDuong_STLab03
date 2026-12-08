from datetime import datetime
import math
import re

PLATE_PATTERN = re.compile(r"^\d{2}[A-Z]-\d{5}$")


def is_valid_plate(plate: str) -> bool:
    if not isinstance(plate, str):
        return False
    return bool(PLATE_PATTERN.match(plate))


def parked_hours(entry_time: datetime, exit_time: datetime) -> int:
    if exit_time < entry_time:
        raise ValueError("INVALID_TIME")
    minutes = (exit_time - entry_time).total_seconds() / 60
    if minutes == 0:
        return 1
    return math.ceil(minutes / 60)


def parking_fee(vehicle_type: str, hours: int) -> int:
    if vehicle_type not in ("MOTORBIKE", "CAR"):
        raise ValueError("INVALID_VEHICLE")
    if hours <= 0:
        raise ValueError("INVALID_HOURS")
    if vehicle_type == "MOTORBIKE":
        if hours <= 4:
            return 5_000
        fee = 5_000 + (hours - 4) * 2_000
        return min(fee, 30_000)
    else:
        if hours <= 2:
            return 20_000
        fee = 20_000 + (hours - 2) * 10_000
        return min(fee, 200_000)


def occupancy_rate(occupied: int, capacity: int) -> float:
    if capacity <= 0 or occupied < 0 or occupied > capacity:
        raise ValueError("INVALID_CAPACITY")
    return round((occupied / capacity) * 100, 4)


class ParkingLot:
    def __init__(self, capacity: int):
        if capacity <= 0:
            raise ValueError("INVALID_CAPACITY")
        self.capacity = capacity
        self.occupied = 0
        self.inside = {}
        self.debts = {}
        self.blacklist = set()
        self.revenue = 0

    def can_enter(self, plate: str) -> bool:
        if not is_valid_plate(plate):
            return False
        if plate in self.blacklist:
            return False
        if self.debts.get(plate, 0) >= 100_000:
            return False
        return True

    def check_in(self, plate: str, vehicle_type: str, entry_time: datetime) -> None:
        if not self.can_enter(plate):
            raise ValueError("NOT_ALLOWED")
        if vehicle_type not in ("MOTORBIKE", "CAR"):
            raise ValueError("INVALID_VEHICLE")
        if self.occupied >= self.capacity:
            raise ValueError("LOT_FULL")
        if plate in self.inside:
            raise ValueError("ALREADY_INSIDE")
        self.inside[plate] = (vehicle_type, entry_time)
        self.occupied += 1

    def check_out(self, plate: str, exit_time: datetime, lost_ticket: bool = False) -> int:
        if plate not in self.inside:
            raise ValueError("NOT_INSIDE")
        vehicle_type, entry_time = self.inside.pop(plate)
        hours = parked_hours(entry_time, exit_time)
        fee = parking_fee(vehicle_type, hours)
        if lost_ticket:
            fee += 50_000
        self.occupied -= 1
        self.revenue += fee
        return fee

import enum
import dataclasses
import collections


class ZoneType(enum.Enum):
    NORMAL = "normal"
    PRIORITY = "priority"
    RESTRICTED = "restricted"
    BLOCKED = "blocked"


@dataclasses.dataclass
class Zone:
    name: str
    x: int
    y: int
    zone_type: ZoneType = ZoneType.NORMAL
    color: str | None = None
    max_drones: int = 1


@dataclasses.dataclass
class Connection:
    first_end: Zone
    second_end: Zone
    max_link_capacity: int = 1

    def return_name(self) -> str:
        return f"{self.first_end.name}-{self.second_end.name}"

    def other_end(self, from_zone: Zone) -> Zone:
        if from_zone is self.first_end:
            return self.second_end
        if from_zone is self.second_end:
            return self.first_end
        raise ValueError(f"{from_zone} Invalid connection request")


class Graph:
    def __init__(self,
                 drone_count: int,
                 zones: dict[str, Zone],
                 connections: list[Connection],
                 start_zone: Zone,
                 end_zone: Zone) -> None:
        self.drone_count = drone_count
        self.zones = zones
        self.connections = connections
        self.start_zone = start_zone
        self.end_zone = end_zone
        self.neighbours: dict[str, list[Connection]] = {}
        for name in zones:
            self.neighbours[name] = []
        for connection in connections:
            self.neighbours[connection.first_end.name].append(connection)
            self.neighbours[connection.second_end.name].append(connection)
        self.usable: dict[str, list[Connection]] = {}
        for name, zone in zones.items():
            self.usable[name] = []
            for connection in self.neighbours[name]:
                target = connection.other_end(zone)
                if target.zone_type is not ZoneType.BLOCKED:
                    self.usable[name].append(connection)

    def usable_connections(self, zone: Zone) -> list[Connection]:
        return self.usable[zone.name]

    def has_path(self) -> bool:
        queue: collections.deque[Zone] = collections.deque([self.start_zone])
        seen: set[str] = {self.start_zone.name}
        while queue:
            current = queue.popleft()
            if current is self.end_zone:
                return True
            for connection in self.usable_connections(current):
                target = connection.other_end(current)
                if target.name not in seen:
                    seen.add(target.name)
                    queue.append(target)
        return False

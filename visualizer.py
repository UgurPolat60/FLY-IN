import models


class Visualizer:
    RESET = "\033[0m"
    COLORS: dict[str, int] = {
        "red": 196,
        "green": 46,
        "blue": 33,
        "yellow": 226,
        "orange": 208,
        "purple": 129,
        "cyan": 51,
        "magenta": 201,
        "gold": 220,
        "brown": 130,
        "darkred": 88,
        "maroon": 52,
        "crimson": 161,
        "lime": 118,
        "violet": 177,
        "black": 240,
        "white": 255,
        "gray": 245,
        "grey": 245,
    }

    def __init__(self, graph: models.Graph,
                 plans: list[list[str]]) -> None:
        self.graph = graph
        self.plans = plans
        self.turn_count = max(len(plan) for plan in plans) - 1
        self.name_width = max(len(name) for name in graph.zones)
        self.fill_width = len(f"{graph.drone_count} delivered")
        for zone in graph.zones.values():
            count = f" {zone.max_drones}/{zone.max_drones}"
            self.fill_width = max(self.fill_width,
                                  zone.max_drones + len(count))

    def paint(self, text: str, color: str | None) -> str:
        if color is None:
            return text
        code = self.COLORS.get(color.lower())
        if code is None:
            return text
        return f"\033[38;5;{code}m{text}{self.RESET}"

    def _state_at(self, turn: int) -> tuple[dict[str, list[int]],
                                            list[tuple[int, str, str]]]:
        zones: dict[str, list[int]] = {}
        for name in self.graph.zones:
            zones[name] = []
        flying: list[tuple[int, str, str]] = []
        for index, plan in enumerate(self.plans):
            position = plan[min(turn, len(plan) - 1)]
            if position in zones:
                zones[position].append(index + 1)
            else:
                flying.append((index + 1, position, plan[turn + 1]))
        return zones, flying

    def _zone_row(self, zone: models.Zone, drones: list[int]) -> str:
        name = self.paint(zone.name.ljust(self.name_width), zone.color)
        names = ""
        if zone is self.graph.start_zone:
            kind = "start"
            fill = f"{len(drones)} waiting"
        elif zone is self.graph.end_zone:
            kind = "end"
            fill = f"{len(drones)} delivered"
        else:
            kind = zone.zone_type.value
            used = "●" * len(drones)
            free = "○" * (zone.max_drones - len(drones))
            fill = f"{used}{free} {len(drones)}/{zone.max_drones}"
            names = " ".join(f"D{number}" for number in drones)
        row = f"  {name}  {kind.ljust(10)}  {fill.ljust(self.fill_width)}"
        return f"{row}  {names}".rstrip()

    def render_turn(self, turn: int, line: str) -> list[str]:
        zones, flying = self._state_at(turn)
        moves: list[str] = []
        for move in line.split():
            drone, _, place = move.partition("-")
            zone = self.graph.zones.get(place)
            color = zone.color if zone is not None else None
            moves.append(f"{drone}-{self.paint(place, color)}")
        header = f"Turn {turn}".ljust(9)
        rows = [f"{header}| {' '.join(moves)}"]
        for name, zone in self.graph.zones.items():
            rows.append(self._zone_row(zone, zones[name]))
        for number, connection, target in flying:
            rows.append(f"  in flight: D{number}  {connection} -> {target}")
        return rows

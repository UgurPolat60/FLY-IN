import models


class ParseError(Exception):
    def __init__(self, cause: str, exception_line: int | None = None) -> None:
        self.cause = cause
        self.exception_line = exception_line
        if self.exception_line is not None:
            message = f"Line {exception_line}: {cause}"
        else:
            message = cause
        super().__init__(message)


class MapParser:
    def __init__(self, path: str) -> None:
        self.path = path
        self.drone_count: int | None = None
        self.zones: dict[str, models.Zone] = {}
        self.connections: list[models.Connection] = []
        self.start_zone: models.Zone | None = None
        self.end_zone: models.Zone | None = None

    def parse(self) -> models.Graph:
        try:
            with open(self.path) as file:
                for line_number, raw in enumerate(file, start=1):
                    line = raw.split("#")[0].strip()
                    if not line:
                        continue
                    label, _, content = line.partition(":")
                    label = label.strip()
                    content = content.strip()
                    if self.drone_count is None and label != "nb_drones":
                        raise ParseError(
                            "first line must be 'nb_drones: <number>'",
                            line_number)
                    if label == "nb_drones":
                        self._parse_drone_count(content, line_number)
                    elif label in ("start_hub", "end_hub", "hub"):
                        self._parse_zone(label, content, line_number)
                    elif label == "connection":
                        self._parse_connection(content, line_number)
                    else:
                        raise ParseError(
                            f"unknown line type '{label}'", line_number)
        except OSError as error:
            raise ParseError(
                f"cannot read file '{self.path}': {error.strerror}")
        if self.drone_count is None:
            raise ParseError("missing nb_drones line")
        if self.start_zone is None:
            raise ParseError("missing start_hub")
        if self.end_zone is None:
            raise ParseError("missing end_hub")
        return models.Graph(self.drone_count, self.zones, self.connections,
                            self.start_zone, self.end_zone)

    def _parse_drone_count(self, content: str, line_number: int) -> None:
        if self.drone_count is not None:
            raise ParseError("nb_drones defined twice", line_number)
        try:
            result = int(content)
        except ValueError:
            raise ParseError(
                f"nb_drones must be an integer, got '{content}'", line_number)
        if result <= 0:
            raise ParseError("nb_drones must be positive", line_number)
        self.drone_count = result

    def _positive_int(self, value: str, key: str, line_number: int) -> int:
        try:
            number = int(value)
        except ValueError:
            raise ParseError(
                f"{key} must be an integer, got '{value}'", line_number)
        if number <= 0:
            raise ParseError(f"{key} must be positive", line_number)
        return number

    def _parse_metadata(self, text: str,
                        line_number: int) -> dict[str, str]:
        metadata: dict[str, str] = {}
        for item in text.split():
            key, equal, value = item.partition("=")
            if not equal or not key or not value:
                raise ParseError(
                    f"invalid metadata '{item}', expected key=value",
                    line_number)
            if key in metadata:
                raise ParseError(
                    f"duplicate metadata key '{key}'", line_number)
            metadata[key] = value
        return metadata

    def _split_metadata(self, content: str,
                        line_number: int) -> tuple[str, dict[str, str]]:
        main, bracket, rest = content.partition("[")
        if not bracket:
            if "]" in content:
                raise ParseError("unexpected ']'", line_number)
            return content, {}
        rest = rest.strip()
        if not rest.endswith("]"):
            raise ParseError("metadata must end with ']'", line_number)
        inside = rest[:-1]
        if "[" in inside or "]" in inside:
            raise ParseError("invalid metadata block", line_number)
        return main, self._parse_metadata(inside, line_number)

    def _parse_zone(self, label: str, content: str,
                    line_number: int) -> None:
        main, metadata = self._split_metadata(content, line_number)
        parts = main.split()
        if len(parts) != 3:
            raise ParseError(
                "zone must be '<name> <x> <y> [metadata]'", line_number)
        name, x_text, y_text = parts
        if "-" in name:
            raise ParseError(
                f"zone name '{name}' must not contain '-'", line_number)
        if name in self.zones:
            raise ParseError(f"zone '{name}' defined twice", line_number)
        try:
            x = int(x_text)
            y = int(y_text)
        except ValueError:
            raise ParseError(
                f"coordinates of '{name}' must be integers", line_number)
        zone = models.Zone(name, x, y)
        for key, value in metadata.items():
            if key == "zone":
                try:
                    zone.zone_type = models.ZoneType(value)
                except ValueError:
                    raise ParseError(
                        f"invalid zone type '{value}'", line_number)
            elif key == "color":
                zone.color = value
            elif key == "max_drones":
                if label == "hub":
                    zone.max_drones = self._positive_int(
                        value, key, line_number)
            else:
                raise ParseError(
                    f"unknown zone metadata '{key}'", line_number)
        if label == "start_hub":
            if self.start_zone is not None:
                raise ParseError("start_hub defined twice", line_number)
            self.start_zone = zone
        elif label == "end_hub":
            if self.end_zone is not None:
                raise ParseError("end_hub defined twice", line_number)
            self.end_zone = zone
        self.zones[name] = zone

    def _parse_connection(self, content: str, line_number: int) -> None:
        main, metadata = self._split_metadata(content, line_number)
        parts = main.split()
        if len(parts) != 1:
            raise ParseError(
                "connection must be '<zone1>-<zone2> [metadata]'",
                line_number)
        link = parts[0]
        names = link.split("-")
        if len(names) != 2 or not names[0] or not names[1]:
            raise ParseError(
                f"invalid connection '{link}', expected zone1-zone2",
                line_number)
        first_name, second_name = names
        for name in names:
            if name not in self.zones:
                raise ParseError(f"unknown zone '{name}'", line_number)
        if first_name == second_name:
            raise ParseError(
                f"zone '{first_name}' cannot connect to itself", line_number)
        for existing in self.connections:
            ends = {existing.first_end.name, existing.second_end.name}
            if ends == {first_name, second_name}:
                raise ParseError(
                    f"duplicate connection '{link}'", line_number)
        connection = models.Connection(
            self.zones[first_name], self.zones[second_name])
        for key, value in metadata.items():
            if key == "max_link_capacity":
                connection.max_link_capacity = self._positive_int(
                    value, key, line_number)
            else:
                raise ParseError(
                    f"unknown connection metadata '{key}'", line_number)
        self.connections.append(connection)

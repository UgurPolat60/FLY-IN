import models
import dataclasses
import heapq
import itertools


class ReservationTable:
    def __init__(self, graph: models.Graph) -> None:
        self.graph = graph
        self.zone_count: dict[tuple[str, int], int] = {}
        self.link_count: dict[tuple[str, int], int] = {}
        self.last_turn = 0

    def zone_free(self, zone: models.Zone, turn: int) -> bool:
        if zone is self.graph.start_zone or zone is self.graph.end_zone:
            return True
        return self.zone_count.get((zone.name, turn), 0) < zone.max_drones

    def link_free(self, connection: models.Connection, turn: int) -> bool:
        return (self.link_count.get((connection.return_name(), turn), 0)
                < connection.max_link_capacity)

    def reserve_zone(self, zone: models.Zone, turn: int) -> None:
        if zone is self.graph.start_zone or zone is self.graph.end_zone:
            return
        key = (zone.name, turn)
        self.zone_count[key] = self.zone_count.get(key, 0) + 1
        self.last_turn = max(self.last_turn, turn)

    def reserve_link(self, connection: models.Connection, turn: int) -> None:
        key = (connection.return_name(), turn)
        self.link_count[key] = self.link_count.get(key, 0) + 1
        self.last_turn = max(self.last_turn, turn)


@dataclasses.dataclass
class SearchState:
    zone: models.Zone
    turn: int
    parent: "SearchState | None" = None
    via: models.Connection | None = None
    priority_count: int = 0


class Planner:
    def __init__(self, graph: models.Graph) -> None:
        self.graph = graph
        self.distance = self._goal_distances()
        self.table = ReservationTable(graph)

    def _goal_distances(self) -> dict[str, int]:
        distances: dict[str, int] = {}
        queue: list[tuple[int, str]] = [(0, self.graph.end_zone.name)]
        while queue:
            distance, name = heapq.heappop(queue)
            if name in distances:
                continue
            distances[name] = distance
            zone = self.graph.zones[name]
            if zone.zone_type is models.ZoneType.RESTRICTED:
                step = 2
            else:
                step = 1
            for connection in self.graph.usable_connections(zone):
                before = connection.other_end(zone)
                if before.name not in distances:
                    heapq.heappush(queue, (distance + step, before.name))
        return distances

    def _next_states(self, state: SearchState) -> list[SearchState]:
        result: list[SearchState] = []
        zone = state.zone
        turn = state.turn
        if self.table.zone_free(zone, turn + 1):
            result.append(SearchState(zone, turn + 1, state, None,
                                      state.priority_count))
        for connection in self.graph.usable_connections(zone):
            target = connection.other_end(zone)
            if not self.table.link_free(connection, turn + 1):
                continue
            if target.zone_type is models.ZoneType.RESTRICTED:
                arrive = turn + 2
            else:
                arrive = turn + 1
            if not self.table.zone_free(target, arrive):
                continue
            bonus = 1 if target.zone_type is models.ZoneType.PRIORITY else 0
            result.append(SearchState(target, arrive, state, connection,
                                      state.priority_count + bonus))
        return result

    def _find_path(self) -> SearchState:
        start = SearchState(self.graph.start_zone, 0)
        limit = self.table.last_turn + 2 * len(self.graph.zones) + 1
        order = itertools.count()
        queue: list[tuple[int, int, int, SearchState]] = [
            (self.distance[start.zone.name], 0, next(order), start)]
        closed: set[tuple[str, int]] = set()
        while queue:
            _, _, _, state = heapq.heappop(queue)
            key = (state.zone.name, state.turn)
            if key in closed:
                continue
            closed.add(key)
            if state.zone is self.graph.end_zone:
                return state
            if state.turn >= limit:
                continue
            for new in self._next_states(state):
                if new.zone.name not in self.distance:
                    continue
                if (new.zone.name, new.turn) not in closed:
                    estimate = new.turn + self.distance[new.zone.name]
                    heapq.heappush(queue, (estimate, -new.priority_count,
                                           next(order), new))
        raise ValueError("no route from start to end")

    def _chain(self, goal: SearchState) -> list[SearchState]:
        chain: list[SearchState] = []
        state: SearchState | None = goal
        while state is not None:
            chain.append(state)
            state = state.parent
        chain.reverse()
        return chain

    def _reserve(self, chain: list[SearchState]) -> None:
        for previous, current in zip(chain, chain[1:]):
            if current.via is not None:
                self.table.reserve_link(current.via, previous.turn + 1)
            self.table.reserve_zone(current.zone, current.turn)

    def _to_plan(self, chain: list[SearchState]) -> list[str]:
        plan: list[str] = [chain[0].zone.name]
        for previous, current in zip(chain, chain[1:]):
            if current.turn - previous.turn == 2 and current.via is not None:
                plan.append(current.via.return_name())
            plan.append(current.zone.name)
        return plan

    def plan_all(self) -> list[list[str]]:
        plans: list[list[str]] = []
        for _ in range(self.graph.drone_count):
            goal = self._find_path()
            chain = self._chain(goal)
            self._reserve(chain)
            plans.append(self._to_plan(chain))
        return plans

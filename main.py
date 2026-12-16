import argparse
import sys

import parser
import planner
import simulation
import visualizer


class FlyIn:
    def __init__(self, argv: list[str]) -> None:
        arguments = argparse.ArgumentParser(
            description="Route drones from start_hub to end_hub.")
        arguments.add_argument("map_file", help="path to the map file")
        arguments.add_argument("--visual", action="store_true",
                               help="show a colored turn-by-turn view")
        options = arguments.parse_args(argv)
        self.map_file: str = options.map_file
        self.visual: bool = options.visual

    def run(self) -> int:
        try:
            graph = parser.MapParser(self.map_file).parse()
            if not graph.has_path():
                raise ValueError("no path from start_hub to end_hub")
            plans = planner.Planner(graph).plan_all()
        except (parser.ParseError, ValueError) as error:
            print(f"Error: {error}", file=sys.stderr)
            return 1
        lines = simulation.Simulation(plans).output_lines()
        if not self.visual:
            for line in lines:
                print(line)
            return 0
        view = visualizer.Visualizer(graph, plans)
        for turn, line in enumerate(lines, start=1):
            for row in view.render_turn(turn, line):
                print(row)
            print()
        print(f"{graph.drone_count} drones delivered in {len(lines)} turns")
        return 0


if __name__ == "__main__":
    sys.exit(FlyIn(sys.argv[1:]).run())

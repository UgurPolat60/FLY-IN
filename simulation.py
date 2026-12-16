class Simulation:
    def __init__(self, plans: list[list[str]]) -> None:
        self.plans = plans
        self.turn_count = max(len(plan) for plan in plans) - 1

    def output_lines(self) -> list[str]:
        lines: list[str] = []
        for turn in range(1, self.turn_count + 1):
            moves: list[str] = []
            for index, plan in enumerate(self.plans):
                if turn >= len(plan):
                    continue
                if plan[turn] == plan[turn - 1]:
                    continue
                moves.append(f"D{index + 1}-{plan[turn]}")
            lines.append(" ".join(moves))
        return lines

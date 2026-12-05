from game import create_default_state


class GameEngine:
    def __init__(self, state=None):
        self.state = state if state is not None else create_default_state()
        self.cycle_count = 0

    def step(self, actions):
        self.state = self.state.apply_cycle(actions)
        self.cycle_count += 1
        return self.state

    def reset(self, state=None):
        self.state = state if state is not None else create_default_state()
        self.cycle_count = 0
        return self.state

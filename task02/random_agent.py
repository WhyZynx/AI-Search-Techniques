import random


class RandomAgent:
    def __init__(self, depth=1):
        self.depth = depth
        self.nodes_expanded = 0

    def choose_action(self, state):
        return random.choice(state.get_legal_actions())

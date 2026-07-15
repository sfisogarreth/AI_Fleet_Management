"""Self-driving car simulation environment for DQN training."""
import numpy as np
import random


class SelfDrivingEnv:
    """Simulated environment for training the self-driving agent."""

    def __init__(self, max_steps=500, track_width=10.0, track_length=100.0):
        self.max_steps = max_steps
        self.track_width = track_width
        self.track_length = track_length
        self.state_size = 10
        self.action_size = 5  # [straight, slight_left, left, slight_right, right]
        self.actions = [
            (0.0, 1.0),    # straight
            (-5.0, 1.0),   # slight left
            (-15.0, 0.8),  # left
            (5.0, 1.0),    # slight right
            (15.0, 0.8)    # right
        ]
        self.reset()

    def reset(self):
        """Reset environment to initial state."""
        self.position = self.track_width / 2  # center of track
        self.speed = 0.0
        self.heading = 0.0
        self.step_count = 0
        self.done = False
        self.obstacles = self._generate_obstacles()
        return self._get_state()

    def _generate_obstacles(self):
        """Generate random obstacles on the track."""
        obstacles = []
        for i in range(5):
            obs_pos = random.uniform(0, self.track_width)
            obs_dist = random.uniform(10, self.track_length)
            obstacles.append({'position': obs_pos, 'distance': obs_dist, 'type': 'wall'})
        return obstacles

    def _get_state(self):
        """Construct state vector from current environment."""
        state = np.zeros(self.state_size)
        state[0] = self.position / self.track_width  # normalized position
        state[1] = self.speed / 10.0  # normalized speed
        state[2] = self.heading / 45.0  # normalized heading
        state[3] = (self.track_width - self.position) / self.track_width  # right margin
        state[4] = self.position / self.track_width  # left margin

        # Nearest obstacles
        for i, obs in enumerate(self.obstacles[:3]):
            idx = 5 + i * 2
            if idx + 1 < self.state_size:
                state[idx] = obs['position'] / self.track_width
                state[idx + 1] = max(0, 1 - obs['distance'] / self.track_length)

        return state

    def step(self, action_idx):
        """Execute one step in the environment."""
        if self.done:
            return self._get_state(), 0, True, {}

        steer, throttle = self.actions[action_idx]
        self.heading += steer
        self.heading = max(-45, min(45, self.heading))
        self.speed = min(10.0, self.speed + throttle * 0.5)
        self.position += np.sin(np.radians(self.heading)) * self.speed * 0.1

        # Track boundaries
        reward = 1.0  # survival reward
        if self.position < 0 or self.position > self.track_width:
            reward = -100.0
            self.done = True

        # Obstacle collision
        for obs in self.obstacles:
            obs['distance'] -= self.speed * 0.1
            if obs['distance'] <= 0 and abs(obs['position'] - self.position) < 1.0:
                reward = -50.0
                self.done = True

        # Center reward
        center_dist = abs(self.position - self.track_width / 2)
        reward += (1.0 - center_dist / (self.track_width / 2)) * 0.5

        self.step_count += 1
        if self.step_count >= self.max_steps:
            self.done = True
            reward += 50.0  # completion bonus

        return self._get_state(), reward, self.done, {}

    def render(self):
        """Simple text-based rendering."""
        bar_width = 40
        pos = int((self.position / self.track_width) * bar_width)
        pos = max(0, min(bar_width - 1, pos))
        track = [' '] * bar_width
        track[pos] = 'C'
        for obs in self.obstacles:
            if obs['distance'] < 5:
                o_pos = int((obs['position'] / self.track_width) * bar_width)
                o_pos = max(0, min(bar_width - 1, o_pos))
                if track[o_pos] == ' ':
                    track[o_pos] = 'X'
        print(f"[{''.join(track)}] Speed: {self.speed:.1f} Heading: {self.heading:.1f}")


if __name__ == '__main__':
    env = SelfDrivingEnv()
    state = env.reset()
    print("Environment initialized. State shape:", state.shape)
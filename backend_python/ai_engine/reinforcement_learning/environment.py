"""Enhanced Digital Twin with realistic physics, sensor noise, and curriculum learning."""
import numpy as np
import random
import math

class DigitalTwinEnv:
    """Physics-based Digital Twin Environment for 70m track simulation."""

    def __init__(self, dt=0.1, wheelbase=0.2, difficulty='medium', seed=None):
        self.dt = dt
        self.wheelbase = wheelbase
        self.track_length = 70.0
        self.max_speed = 3.0  # m/s
        self.max_steering = np.radians(45)
        self.difficulty = difficulty
        
        # Action space: [Steering, Throttle]
        self.action_space_size = 9 
        self.actions = self._generate_discrete_actions()
        self.state_size = 10  # Expanded state space
        
        # Curriculum parameters
        self._curriculum_level = 1.0
        self._track_noise = 0.0
        
        # Physics constants
        self._motor_time_constant = 0.15  # s
        self._speed_target = 0.0          # For motor lag simulation
        self._steering_target = 0.0       # For steering servo lag
        
        # Sensor noise characteristics (std dev)
        self.sensor_noise = {
            'speed': 0.05,
            'heading': np.radians(2),
            'battery': 0.5,
            'temperature': 0.3,
            'obstacle': 2.0  # cm
        }
        
        if seed is not None:
            self.seed(seed)
        self.reset()

    def seed(self, seed):
        random.seed(seed)
        np.random.seed(seed)

    def _generate_discrete_actions(self):
        """Generates a grid of steering and throttle actions."""
        steers = [-self.max_steering, 0.0, self.max_steering]
        throttles = [0.0, 0.5, 1.0]
        return [(s, t) for s in steers for t in throttles]

    def set_curriculum_level(self, level):
        """Adjust difficulty: 0.0 (easy) to 1.0 (hard)."""
        self._curriculum_level = np.clip(level, 0.0, 1.0)
        self._track_noise = 0.05 * self._curriculum_level
        self.sensor_noise['speed'] = 0.02 + 0.08 * self._curriculum_level
        self.sensor_noise['obstacle'] = 1.0 + 5.0 * self._curriculum_level

    def reset(self):
        """Reset the digital twin to the starting line."""
        self.x = 0.0
        self.y = 0.0
        self.heading = 0.0
        self.speed = 0.0
        self._speed_target = 0.0
        self.battery = 100.0
        self.temperature = 25.0
        
        self.traffic_light = 2  # 0: Red, 1: Yellow, 2: Green
        self.traffic_light_timer = random.expovariate(0.005)  # Time until next change
        
        self.obstacles = []  # List of {x, y, width, class}
        self._spawn_obstacles()
        
        self.obstacle_distance = 200.0  # cm (closest forward obstacle)
        
        self.done = False
        self.step_count = 0
        self.episode_reward = 0.0
        self._prev_cte = 0.0
        self._prev_action = (0.0, 0.0)
        
        return self._get_state()

    def _spawn_obstacles(self):
        """Spawn obstacles along the track based on difficulty."""
        n_obstacles = int(3 * self._curriculum_level)
        for _ in range(n_obstacles):
            ox = random.uniform(25.0, 65.0)
            oy = self._get_track_center(ox)[0] + random.uniform(-1.0, 1.0)
            self.obstacles.append({
                'x': ox, 'y': oy,
                'width': random.uniform(0.3, 0.8),
                'class': random.choice(['box', 'robot', 'vehicle'])
            })

    def _get_track_center(self, x):
        """Defines the 70m paper track geometry with optional noise."""
        if x <= 20.0:
            y = 0.0
            dy_dx = 0.0
        else:
            amplitude = 2.0 + 0.5 * self._curriculum_level
            frequency = 2 * np.pi / 20.0
            y = amplitude * np.sin(frequency * (x - 20.0))
            dy_dx = amplitude * frequency * np.cos(frequency * (x - 20.0))
        
        # Add track noise in curved sections
        if self._track_noise > 0 and x > 20.0:
            y += random.gauss(0, self._track_noise)
            
        return y, dy_dx

    def _get_lane_boundaries(self, x):
        """Return left and right lane boundaries at position x."""
        center_y, _ = self._get_track_center(x)
        lane_width = 1.0  # meters total width
        return center_y - lane_width/2, center_y + lane_width/2

    def step(self, action_idx):
        """Update physics using the kinematic bicycle model with actuator lag."""
        if self.done:
            return self._get_state(), 0, True, self._get_telemetry()

        steering, throttle = self.actions[action_idx]
        
        # Actuator lag (1st order lag for realism)
        self._speed_target += (throttle * self.max_speed - self._speed_target) * (self.dt / self._motor_time_constant)
        self.speed = np.clip(self._speed_target + random.gauss(0, self.sensor_noise['speed']), 0, self.max_speed)
        
        # Steering lag
        self._steering_target += (steering - self._steering_target) * 0.3
        actual_steering = self._steering_target + random.gauss(0, self.sensor_noise['heading'])

        # Kinematic Bicycle Model
        beta = math.atan(0.5 * math.tan(actual_steering))  # Slip angle
        self.x += self.speed * math.cos(self.heading + beta) * self.dt
        self.y += self.speed * math.sin(self.heading + beta) * self.dt
        self.heading += (self.speed / self.wheelbase) * math.sin(beta) * self.dt
        
        self.heading = math.atan2(math.sin(self.heading), math.cos(self.heading))

        # Sensor Simulation with noise
        self.battery -= (0.01 + 0.05 * throttle + 0.001 * self.speed) * self.dt
        self.battery = max(0, self.battery)
        
        # Thermal model
        power_dissipation = throttle * 3.0
        cooling = (self.temperature - 25.0) * 0.15
        self.temperature += (power_dissipation - cooling) * self.dt
        
        # Traffic light state machine
        self.traffic_light_timer -= self.dt * 1000  # ms
        if self.traffic_light_timer <= 0:
            self.traffic_light = random.choice([0, 1, 2])
            self.traffic_light_timer = random.expovariate(0.005)
        
        # LIDAR-like obstacle scanning
        self._scan_obstacles()
        
        # Calculate tracking errors
        target_y, dy_dx = self._get_track_center(self.x)
        cross_track_error = self.y - target_y
        target_heading = math.atan(dy_dx)
        heading_error = self.heading - target_heading
        
        # Heading error wrap
        heading_error = math.atan2(math.sin(heading_error), math.cos(heading_error))

        # Reward Shaping
        reward = self._calculate_reward(throttle, cross_track_error, heading_error, action_idx)

        self.step_count += 1
        self.episode_reward += reward
        
        # Termination conditions
        lane_left, lane_right = self._get_lane_boundaries(self.x)
        off_track = self.y < lane_left - 0.3 or self.y > lane_right + 0.3
        
        if self.x >= self.track_length or off_track or self.battery <= 0 or self.temperature > 85:
            self.done = True
            if self.x >= self.track_length:
                reward += 50  # Completion bonus

        return self._get_state(), reward, self.done, self._get_telemetry()

    def _scan_obstacles(self):
        """Simulate forward-facing LIDAR/ultrasonic scan."""
        min_dist = 999.0
        for obs in self.obstacles:
            dx = obs['x'] - self.x
            dy = obs['y'] - self.y
            if dx > 0 and dx < 10.0:  # Forward and within 10m
                dist = math.hypot(dx, dy)
                # Check if roughly in front (within sensor FOV ~30 deg)
                angle_to_obs = math.atan2(dy, dx) - self.heading
                angle_to_obs = math.atan2(math.sin(angle_to_obs), math.cos(angle_to_obs))
                if abs(angle_to_obs) < np.radians(30):
                    min_dist = min(min_dist, dist)
        
        self.obstacle_distance = max(0.0, min_dist * 100 + random.gauss(0, self.sensor_noise['obstacle']))
        
        # Respawn passed obstacles ahead
        self.obstacles = [o for o in self.obstacles if o['x'] > self.x - 5.0]
        if len(self.obstacles) < int(3 * self._curriculum_level):
            self._spawn_obstacles()

    def _calculate_reward(self, throttle, cte, he, action_idx):
        """Advanced reward shaping with progress, comfort, and safety."""
        # Progress reward (velocity along track direction)
        reward = self.speed * math.cos(he) * 0.15
        
        # Lane centering (quadratic penalty for deviation)
        reward -= (cte ** 2) * 3.0
        
        # Heading alignment
        reward -= abs(he) * 1.5
        
        # Comfort: penalize jerk (steering/throttle changes)
        prev_steer, prev_throttle = self._prev_action
        curr_steer, curr_throttle = self.actions[action_idx]
        jerk = abs(curr_throttle - prev_throttle) + abs(curr_steer - prev_steer) * 0.5
        reward -= jerk * 0.5
        
        self._prev_action = self.actions[action_idx]
        
        # Traffic light compliance
        if self.traffic_light == 0 and self.speed > 0.1:
            reward -= 8.0
        elif self.traffic_light == 2 and self.speed < 0.8 and self.x < self.track_length - 10:
            reward -= 1.5
            
        # Obstacle avoidance (graded, not binary)
        if self.obstacle_distance < 30.0:
            reward -= 10.0
        elif self.obstacle_distance < 80.0:
            reward -= (80.0 - self.obstacle_distance) * 0.08
            
        # Battery efficiency bonus
        reward += throttle * 0.1 if self.speed > 0.5 else 0
        
        return reward

    def _get_state(self):
        """Expanded state vector for better policy learning."""
        target_y, dy_dx = self._get_track_center(self.x)
        lane_left, lane_right = self._get_lane_boundaries(self.x)
        
        return np.array([
            self.x / self.track_length,
            self.speed / self.max_speed,
            self.heading / np.pi,
            (self.y - target_y) / 2.0,
            (self.heading - math.atan(dy_dx)) / np.pi,
            self.traffic_light / 2.0,
            min(self.obstacle_distance / 200.0, 1.0),
            self.battery / 100.0,
            self.temperature / 100.0,
            (self.y - lane_left) / 2.0  # Distance to left boundary (normalized)
        ], dtype=np.float32)

    def _get_telemetry(self):
        """Returns JSON-serializable telemetry for the dashboard."""
        target_y, _ = self._get_track_center(self.x)
        lane_left, lane_right = self._get_lane_boundaries(self.x)
        
        return {
            'x': round(self.x, 3),
            'y': round(self.y, 3),
            'speed': round(self.speed, 2),
            'steering': round(math.degrees(self.heading), 2),
            'battery': round(self.battery, 1),
            'temperature': round(self.temperature, 1),
            'obstacle_cm': round(self.obstacle_distance, 1),
            'traffic_light': ['Red', 'Yellow', 'Green'][self.traffic_light],
            'cross_track_error': round(self.y - target_y, 3),
            'lane_left': round(lane_left, 2),
            'lane_right': round(lane_right, 2),
            'episode_reward': round(self.episode_reward, 2),
            'step': self.step_count
        }
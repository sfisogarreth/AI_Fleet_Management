"""Training script for DQN self-driving agent."""
import os
import sys
import json
import time
import numpy as np

# Add parent to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from ai_engine.reinforcement_learning.dqn_agent import DQNAgent
from ai_engine.reinforcement_learning.environment import SelfDrivingEnv


def train_dqn(episodes=500, max_steps=500, save_interval=50,
              model_dir='../../ml_training/models'):
    """Train the DQN agent in the simulated environment."""
    env = SelfDrivingEnv(max_steps=max_steps)
    agent = DQNAgent(
        state_size=env.state_size,
        action_size=env.action_size,
        learning_rate=1e-3,
        gamma=0.99,
        epsilon=1.0,
        epsilon_min=0.01,
        epsilon_decay=0.995,
        memory_size=50000,
        batch_size=64,
        target_update_freq=200
    )

    os.makedirs(model_dir, exist_ok=True)
    scores = []
    epsilons = []

    print(f"Starting training for {episodes} episodes...")
    print("-" * 50)

    for episode in range(1, episodes + 1):
        state = env.reset()
        total_reward = 0
        step = 0

        while step < max_steps:
            action = agent.act(state, training=True)
            next_state, reward, done, _ = env.step(action)
            agent.remember(state, action, reward, next_state, done)
            agent.replay()

            state = next_state
            total_reward += reward
            step += 1

            if done:
                break

        scores.append(total_reward)
        epsilons.append(agent.epsilon)
        avg_score = np.mean(scores[-100:]) if len(scores) >= 100 else np.mean(scores)

        if episode % 10 == 0:
            print(f"Episode {episode:4d} | Score: {total_reward:7.1f} | "
                  f"Avg: {avg_score:7.1f} | Epsilon: {agent.epsilon:.3f} | "
                  f"Steps: {step}")

        if episode % save_interval == 0:
            save_path = os.path.join(model_dir, f'dqn_agent_ep{episode}.pt')
            agent.save(save_path)
            print(f"  -> Model saved to {save_path}")

    # Save final model
    final_path = os.path.join(model_dir, 'dqn_agent.pt')
    agent.save(final_path)
    print(f"\nTraining complete! Final model saved to {final_path}")

    # Save training history
    history = {
        'episodes': list(range(1, episodes + 1)),
        'scores': scores,
        'epsilons': epsilons
    }
    history_path = os.path.join(model_dir, 'training_history.json')
    with open(history_path, 'w') as f:
        json.dump(history, f)
    print(f"Training history saved to {history_path}")

    return agent, scores


def evaluate_agent(model_path, episodes=10):
    """Evaluate a trained agent."""
    env = SelfDrivingEnv()
    agent = DQNAgent(state_size=env.state_size, action_size=env.action_size)
    agent.load(model_path)
    agent.epsilon = 0.0  # No exploration

    scores = []
    for ep in range(episodes):
        state = env.reset()
        total_reward = 0
        done = False
        while not done:
            action = agent.act(state, training=False)
            state, reward, done, _ = env.step(action)
            total_reward += reward
        scores.append(total_reward)
        print(f"Episode {ep+1}: Score = {total_reward:.1f}")

    print(f"\nAverage Score: {np.mean(scores):.1f}")
    return scores


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Train DQN Self-Driving Agent')
    parser.add_argument('--episodes', type=int, default=500)
    parser.add_argument('--max-steps', type=int, default=500)
    parser.add_argument('--evaluate', type=str, default=None,
                        help='Path to model for evaluation')
    args = parser.parse_args()

    if args.evaluate:
        evaluate_agent(args.evaluate)
    else:
        train_dqn(episodes=args.episodes, max_steps=args.max_steps)
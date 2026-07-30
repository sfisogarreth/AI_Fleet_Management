"""Enhanced Training script with curriculum learning, TensorBoard, and evaluation."""
import os
import sys
import json
import time
import numpy as np
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from ai_engine.reinforcement_learning.dqn_agent import DQNAgent
from ai_engine.reinforcement_learning.environment import DigitalTwinEnv

try:
    from torch.utils.tensorboard import SummaryWriter
    TENSORBOARD_AVAILABLE = True
except ImportError:
    TENSORBOARD_AVAILABLE = False
    print("[Warning] TensorBoard not available. Install with: pip install tensorboard")


def train_dqn(episodes=1000, max_steps=1000, save_interval=100,
              model_dir='../../ml_training/models', log_dir='../../ml_training/logs',
              resume_from=None, use_curriculum=True):
    """Train the DQN agent with curriculum learning and logging."""
    
    # Setup directories
    os.makedirs(model_dir, exist_ok=True)
    os.makedirs(log_dir, exist_ok=True)
    
    # TensorBoard writer
    writer = SummaryWriter(log_dir) if TENSORBOARD_AVAILABLE else None
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Environment with curriculum
    env = DigitalTwinEnv(dt=0.1)
    if use_curriculum:
        env.set_curriculum_level(0.2)  # Start easy
        
    agent = DQNAgent(
        state_size=env.state_size,
        action_size=env.action_space_size,
        learning_rate=5e-4,
        gamma=0.99,
        epsilon=1.0,
        epsilon_min=0.05,
        epsilon_decay=0.998,
        memory_size=100000,
        batch_size=128,
        target_update_freq=1000,
        use_double=True,
        use_dueling=True
    )
    
    start_episode = 1
    best_avg_score = -np.inf
    
    if resume_from and os.path.exists(resume_from):
        print(f"[Resume] Loading checkpoint: {resume_from}")
        agent.load(resume_from)
        # Try to infer episode count from filename
        try:
            start_episode = int(resume_from.split('ep')[-1].split('.')[0]) + 1
        except:
            start_episode = 1

    scores = []
    epsilons = []
    losses = []
    
    print(f"{'='*60}")
    print(f"  MAZI VisionPilot DQN Training")
    print(f"  Episodes: {episodes} | Max Steps: {max_steps}")
    print(f"  Curriculum: {'ON' if use_curriculum else 'OFF'}")
    print(f"  TensorBoard: {'ON' if writer else 'OFF'}")
    print(f"{'='*60}\n")

    for episode in range(start_episode, episodes + 1):
        state = env.reset()
        total_reward = 0
        step = 0
        episode_losses = []
        
        # Curriculum: increase difficulty every 200 episodes
        if use_curriculum and episode % 200 == 0:
            new_level = min(1.0, 0.2 + (episode / episodes) * 0.8)
            env.set_curriculum_level(new_level)
            print(f"\n[Curriculum] Difficulty increased to {new_level:.2f}")

        while step < max_steps:
            action = agent.act(state, training=True)
            next_state, reward, done, telemetry = env.step(action)
            agent.remember(state, action, reward, next_state, done)
            
            loss = agent.replay()
            if loss is not None:
                episode_losses.append(loss)

            state = next_state
            total_reward += reward
            step += 1

            if done:
                break

        # Logging
        scores.append(total_reward)
        epsilons.append(agent.epsilon)
        avg_loss = np.mean(episode_losses) if episode_losses else 0
        losses.append(avg_loss)
        
        avg_score = np.mean(scores[-100:]) if len(scores) >= 100 else np.mean(scores)
        
        # TensorBoard logging
        if writer:
            writer.add_scalar('Reward/episode', total_reward, episode)
            writer.add_scalar('Reward/average_100', avg_score, episode)
            writer.add_scalar('Training/epsilon', agent.epsilon, episode)
            writer.add_scalar('Training/loss', avg_loss, episode)
            writer.add_scalar('Training/steps', step, episode)
            writer.add_scalar('Curriculum/level', env._curriculum_level, episode)
            writer.add_scalar('Telemetry/speed', telemetry['speed'], episode)
            writer.add_scalar('Telemetry/battery', telemetry['battery'], episode)

        # Console output
        if episode % 10 == 0:
            print(f"Ep {episode:4d}/{episodes} | "
                  f"Score: {total_reward:7.1f} | Avg: {avg_score:7.1f} | "
                  f"Loss: {avg_loss:.4f} | ε: {agent.epsilon:.3f} | "
                  f"Steps: {step:4d} | Temp: {telemetry['temperature']:.1f}°C")

        # Save best model
        if avg_score > best_avg_score and episode > 50:
            best_avg_score = avg_score
            best_path = os.path.join(model_dir, 'dqn_agent_best.pt')
            agent.save(best_path)
            
        # Periodic checkpoint
        if episode % save_interval == 0:
            save_path = os.path.join(model_dir, f'dqn_agent_ep{episode}.pt')
            agent.save(save_path)
            print(f"  -> Checkpoint saved: {save_path}")

    # Final save
    final_path = os.path.join(model_dir, 'dqn_agent_final.pt')
    agent.save(final_path)
    
    # Training history
    history = {
        'run_id': run_id,
        'episodes': list(range(start_episode, episodes + 1)),
        'scores': scores,
        'epsilons': epsilons,
        'losses': losses,
        'config': {
            'episodes': episodes,
            'max_steps': max_steps,
            'batch_size': agent.batch_size,
            'gamma': agent.gamma,
            'final_epsilon': agent.epsilon
        }
    }
    history_path = os.path.join(model_dir, f'training_history_{run_id}.json')
    with open(history_path, 'w') as f:
        json.dump(history, f, indent=2)
    
    if writer:
        writer.close()
    
    print(f"\n{'='*60}")
    print(f"Training Complete!")
    print(f"Best Avg Score: {best_avg_score:.1f}")
    print(f"Final Model: {final_path}")
    print(f"History: {history_path}")
    print(f"{'='*60}")
    
    return agent, scores


def evaluate_agent(model_path, episodes=20, render=False):
    """Evaluate a trained agent with detailed statistics."""
    env = DigitalTwinEnv(dt=0.1)
    agent = DQNAgent(state_size=env.state_size, action_size=env.action_space_size)
    agent.load(model_path)
    agent.epsilon = 0.0  # Pure exploitation

    scores = []
    completions = 0
    collision_count = 0
    
    print(f"\nEvaluating {episodes} episodes...")
    print("-" * 50)

    for ep in range(1, episodes + 1):
        state = env.reset()
        total_reward = 0
        done = False
        step = 0
        
        while not done and step < 1000:
            action = agent.act(state, training=False)
            state, reward, done, telemetry = env.step(action)
            total_reward += reward
            step += 1
            
        scores.append(total_reward)
        if telemetry['x'] >= env.track_length:
            completions += 1
        if telemetry.get('temperature', 0) > 80 or telemetry.get('battery', 100) <= 0:
            collision_count += 1
            
        print(f"Episode {ep:2d}: Score = {total_reward:7.1f} | "
              f"Dist = {telemetry['x']:.1f}m | Steps = {step}")

    print(f"\n{'='*50}")
    print(f"Evaluation Results:")
    print(f"  Mean Score: {np.mean(scores):.1f}")
    print(f"  Std Dev:    {np.std(scores):.1f}")
    print(f"  Min/Max:    {np.min(scores):.1f} / {np.max(scores):.1f}")
    print(f"  Completion: {completions}/{episodes} ({100*completions/episodes:.0f}%)")
    print(f"{'='*50}")
    return scores


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='MAZI VisionPilot DQN Trainer')
    parser.add_argument('--episodes', type=int, default=1000)
    parser.add_argument('--max-steps', type=int, default=1000)
    parser.add_argument('--save-interval', type=int, default=100)
    parser.add_argument('--evaluate', type=str, default=None, help='Path to model for evaluation')
    parser.add_argument('--resume', type=str, default=None, help='Resume from checkpoint')
    parser.add_argument('--no-curriculum', action='store_true', help='Disable curriculum learning')
    args = parser.parse_args()

    if args.evaluate:
        evaluate_agent(args.evaluate)
    else:
        train_dqn(
            episodes=args.episodes,
            max_steps=args.max_steps,
            save_interval=args.save_interval,
            resume_from=args.resume,
            use_curriculum=not args.no_curriculum
        )
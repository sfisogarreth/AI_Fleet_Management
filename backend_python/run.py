"""Enhanced Entry Point — the smart ignition key with safety checks."""
import os
import sys
import signal
import argparse
from api.app import create_app
from database.connection import check_db_health
from data_pipeline.stream_processor import get_stream_processor

# Ensure project root is importable
PROJECT_ROOT = os.path.abspath(os.path.dirname(__file__))
sys.path.insert(0, PROJECT_ROOT)


def parse_args():
    """Allow changing settings from the command line."""
    parser = argparse.ArgumentParser(description='MAZI VisionPilot Server')
    parser.add_argument('--host', default='0.0.0.0', help='Interface to bind (default: 0.0.0.0)')
    parser.add_argument('--port', type=int, default=5000, help='Port (default: 5000)')
    parser.add_argument('--no-debug', action='store_true', help='Disable debug mode')
    parser.add_argument('--no-twin', action='store_true', help='Skip starting Digital Twin simulation')
    return parser.parse_args()


def shutdown_handler(signum, frame):
    """Clean shutdown when you press CTRL+C."""
    print("\n[Shutdown] Stopping Stream Processor...")
    try:
        sp = get_stream_processor()
        sp.stop()
    except Exception as e:
        print(f"[Shutdown] Stream Processor error: {e}")
    print("[Shutdown] Goodbye!")
    sys.exit(0)


def main():
    args = parse_args()
    
    # Register signal handlers for graceful exit
    signal.signal(signal.SIGINT, shutdown_handler)
    signal.signal(signal.SIGTERM, shutdown_handler)

    # Create the Flask app (init_db runs inside create_app)
    app = create_app()
    
    # Check database health
    with app.app_context():
        if not check_db_health():
            print("[FATAL] Database health check failed. Exiting.")
            sys.exit(1)

    # Start the Digital Twin simulation (unless disabled)
    if not args.no_twin:
        print("[Startup] Starting Digital Twin Stream Processor...")
        sp = get_stream_processor()
        sp.start()
        print("[Startup] Digital Twin is running.")
    else:
        print("[Startup] Digital Twin simulation disabled.")

    # Print startup banner
    host_display = "localhost" if args.host in ('127.0.0.1', '0.0.0.0') else args.host
    print(f"\n{'='*55}")
    print(f"  🚗 MAZI VisionPilot")
    print(f"  Dashboard:    http://{host_display}:{args.port}/")
    print(f"  Login:        http://{host_display}:{args.port}/login")
    print(f"  Health Check: http://{host_display}:{args.port}/health")
    print(f"  Mode:         {'PRODUCTION' if args.no_debug else 'DEBUG'}")
    print(f"{'='*55}\n")

    # Run Flask
    app.run(
        host=args.host,
        port=args.port,
        debug=not args.no_debug,
        use_reloader=False
    )


if __name__ == '__main__':
    main()
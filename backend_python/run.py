"""Entry point to run the Flask backend server."""
from api.app import create_app
from database.connection import init_db
import config

app = create_app()

if __name__ == '__main__':
    with app.app_context():
        init_db()
    app.run(host='0.0.0.0', port=5000, debug=config.DEBUG)
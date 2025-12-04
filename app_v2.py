from flask import Flask
from config import Config
from extensions import socketio
from routes import auction_bp, api_bp
from events import register_socket_events
from services.container import container
from auto_import import reset_and_import_data
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def create_app():
    """Create and configure the Flask application."""
    app = Flask(__name__)
    app.config.from_object(Config)

    # Initialize extensions
    socketio.init_app(app)

    # Register blueprints
    app.register_blueprint(auction_bp)
    app.register_blueprint(api_bp)

    # Register socket events
    register_socket_events(socketio)

    return app

app = create_app()

if __name__ == '__main__':
    print("\nStarting IPL Auction App (Modular Version)...")
    
    # Initialize database and import data
    # Note: We're using the existing auto_import for now to keep it simple
    # Ideally this should also be refactored to use repositories
    try:
        reset_and_import_data()
        logger.info("Data import successful")
    except Exception as e:
        logger.error(f"Error importing data: {e}")

    # Initialize services
    container.initialize()
    
    # Run server
    socketio.run(app, host=Config.HOST, port=Config.PORT, debug=Config.DEBUG, allow_unsafe_werkzeug=True)

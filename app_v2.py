from flask import Flask
from config import Config
from extensions import socketio
from routes import auction_bp, api_bp
from events import register_socket_events
from services.container import container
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
    
    # Initialize services
    container.initialize()
    logger.info("Application initialized successfully")
    
    # Run server
    socketio.run(app, host=Config.HOST, port=Config.PORT, debug=Config.DEBUG, allow_unsafe_werkzeug=True)

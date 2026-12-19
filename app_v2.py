import os
from flask import Flask, send_from_directory, jsonify, request
from config import Config
from extensions import socketio
from routes import api_bp, auth_bp # Removed auction_bp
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
    app = Flask(
        __name__,
        static_folder=os.path.join(Config.FRONTEND_BUILD_DIR, 'static'),
        template_folder=Config.FRONTEND_BUILD_DIR # Serve index.html from build dir
    )
    app.config.from_object(Config)

    # Compress HTML, JS, CSS and JSON responses (the JS bundle shrinks to roughly a third)
    try:
        from flask_compress import Compress
        app.config['COMPRESS_ALGORITHM'] = ['gzip']
        Compress(app)
    except ImportError:
        logger.warning("flask-compress is not installed: responses will not be compressed")

    # Initialize extensions
    socketio.init_app(app, cors_allowed_origins="*") # Allow all origins for SocketIO

    # Register blueprints
    # app.register_blueprint(auction_bp) # Removed auction_bp
    app.register_blueprint(api_bp)
    app.register_blueprint(auth_bp)

    # Register socket events
    register_socket_events(socketio)

    # Serve React App
    @app.route('/', defaults={'path': ''})
    @app.route('/<path:path>')
    def serve(path):
        if path != "" and os.path.exists(os.path.join(app.template_folder, path)):
            return send_from_directory(app.template_folder, path)
        else:
            return send_from_directory(app.template_folder, 'index.html')
            
    @app.after_request
    def cache_headers(resp):
        # Built files under /static have content hashes in their names, so they never change.
        if request.path.startswith('/static/') and resp.status_code == 200:
            resp.headers['Cache-Control'] = 'public, max-age=31536000, immutable'
        elif resp.mimetype == 'text/html':
            resp.headers['Cache-Control'] = 'no-cache'
        return resp

    # API for checking if backend is alive
    @app.route('/api/status')
    def status():
        return jsonify(status="ok", message="Backend is running!")

    return app

app = create_app()

if __name__ == '__main__':
    print("\nStarting IPL Auction App (Modular Version)...")
    
    # Initialize services
    container.initialize()
    logger.info("Application initialized successfully")
    
    # In a production environment, 'debug=Config.DEBUG' should be 'debug=False'.
    # For development, we allow it to be configured.
    socketio.run(app, host=Config.HOST, port=Config.PORT, debug=Config.DEBUG)

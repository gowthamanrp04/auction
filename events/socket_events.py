from flask_socketio import emit
from flask import request
from services.container import container
import logging

logger = logging.getLogger(__name__)

def register_socket_events(socketio):
    """Register WebSocket event handlers."""
    
    @socketio.on('connect')
    def handle_connect():
        """Handle client connection."""
        logger.info(f"Client connected: {request.sid}")
        
        # Ensure services are initialized
        if not container.auction_service:
            container.initialize()
            
        # Send current state to connected client
        current_player = container.auction_service.get_current_player()
        if not current_player:
            # First client to connect starts the auction (previously done by the page route)
            current_player = container.auction_service.select_next_player()
        if current_player:
            emit('player_update', current_player.to_dict())
            
        # Send wallet updates
        wallets = container.team_service.get_all_wallets()
        emit('wallet_update', wallets)

    @socketio.on('disconnect')
    def handle_disconnect():
        """Handle client disconnection."""
        logger.info(f"Client disconnected: {request.sid}")

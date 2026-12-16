from flask_socketio import emit, join_room
from flask import request, session
from extensions import socketio
from services.container import container
import logging

logger = logging.getLogger(__name__)

ADMIN_ROOM = 'admin'


def team_room(team_name: str) -> str:
    return f'team:{team_name}'


def broadcast_wallets():
    """Send wallets privately: the admin gets every wallet, each team only its own."""
    wallets = container.team_service.get_all_wallets()
    socketio.emit('wallet_update', wallets, to=ADMIN_ROOM)
    for name, balance in wallets.items():
        socketio.emit('wallet_update', {name: balance}, to=team_room(name))


def register_socket_events(socketio):
    """Register WebSocket event handlers."""

    @socketio.on('connect')
    def handle_connect():
        """Handle client connection. Only logged-in users may listen."""
        if 'team_name' not in session:
            return False  # reject unauthenticated sockets

        logger.info(f"Client connected: {request.sid} ({session['team_name']})")

        if not container.auction_service:
            container.initialize()

        if session.get('role') == 'admin':
            join_room(ADMIN_ROOM)
        else:
            join_room(team_room(session['team_name']))

        current_player = container.auction_service.get_current_player()
        if not current_player:
            current_player = container.auction_service.select_next_player()
        emit('player_update', current_player.to_dict() if current_player else None)

        wallets = container.team_service.get_all_wallets()
        if session.get('role') == 'admin':
            emit('wallet_update', wallets)
        else:
            name = session['team_name']
            emit('wallet_update', {name: wallets.get(name, 0)})

    @socketio.on('disconnect')
    def handle_disconnect():
        """Handle client disconnection."""
        logger.info(f"Client disconnected: {request.sid}")

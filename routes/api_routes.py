from flask import jsonify, request, redirect, url_for
from . import api_bp
from services.container import container
from extensions import socketio

@api_bp.route('/buy/<user>/<player_name>', methods=['POST'])
def buy_player(user, player_name):
    """API endpoint to buy a player."""
    if not container.auction_service:
        container.initialize()

    try:
        bid_amount = int(request.form['bid_amount'])
    except (KeyError, ValueError):
        return "Invalid bid amount", 400

    current_player = container.auction_service.get_current_player()
    if not current_player or current_player.player_name != player_name:
        return "Player mismatch or no current player", 400

    success, error = container.auction_service.purchase_player(
        player_id=current_player.id,
        team_name=user,
        bid_amount=bid_amount
    )

    if not success:
        return error, 400

    # Broadcast purchase notification
    socketio.emit('purchase_notification', {
        'player_name': current_player.player_name,
        'team': user,
        'amount': bid_amount
    })

    # Broadcast wallet update
    wallets = container.team_service.get_all_wallets()
    socketio.emit('wallet_update', wallets)

    # Broadcast new player (selected by purchase_player logic)
    next_player = container.auction_service.get_current_player()
    if next_player:
        socketio.emit('player_update', next_player.to_dict())
    
    return redirect(url_for('auction.auction', user=user))

@api_bp.route('/not_interested/<user>', methods=['POST'])
def not_interested(user):
    """API endpoint to skip a player."""
    if not container.auction_service:
        container.initialize()

    next_player = container.auction_service.skip_player()
    
    if not next_player:
        return jsonify({"status": "no_players"})
    
    # Broadcast new player
    socketio.emit('player_update', next_player.to_dict())
        
    return jsonify(next_player.to_dict())

@api_bp.route('/purchase_history/<user>')
def purchase_history(user):
    """API endpoint to get purchase history for a user."""
    if not container.team_service:
        container.initialize()
        
    history = container.team_service.get_team_purchases(user)
    return jsonify(history)

@api_bp.route('/requirements/<user>')
def team_requirements(user):
    """API endpoint to get remaining requirements for a user."""
    if not container.auction_service:
        container.initialize()
        
    requirements = container.auction_service.get_remaining_requirements(user)
    return jsonify(requirements)

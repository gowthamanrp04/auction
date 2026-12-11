from flask import jsonify, request, session, Response
from werkzeug.security import generate_password_hash
import csv
from io import StringIO
from . import api_bp
from services.container import container
from extensions import socketio
from utils.auth_decorators import login_required, admin_required

@api_bp.route('/buy/<user>/<player_name>', methods=['POST'])
@login_required
def buy_player(user, player_name):
    """API endpoint to buy a player."""
    if not container.auction_service:
        container.initialize()

    # Ensure the logged-in user is the one making the purchase
    if session.get('team_name') != user:
        return jsonify({'error': 'Unauthorized to purchase for this team'}), 403

    try:
        bid_amount = int(request.form['bid_amount'])
    except (KeyError, ValueError):
        return jsonify({'error': "Invalid bid amount"}), 400

    current_player = container.auction_service.get_current_player()
    if not current_player or current_player.player_name != player_name:
        return jsonify({'error': "Player mismatch or no current player"}), 400

    success, error = container.auction_service.purchase_player(
        player_id=current_player.id,
        team_name=user,
        bid_amount=bid_amount
    )

    if not success:
        return jsonify({'error': error}), 400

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
    
    return jsonify({'message': 'Purchase successful'}), 200

@api_bp.route('/not_interested/<user>', methods=['POST'])
@login_required
def not_interested(user):
    """API endpoint to skip a player."""
    if not container.auction_service:
        container.initialize()

    # Ensure the logged-in user is associated with this action
    if session.get('team_name') != user:
        return jsonify({'error': 'Unauthorized to skip player for this team'}), 403

    next_player = container.auction_service.skip_player()
    
    if not next_player:
        return jsonify({"status": "no_players"})
    
    # Broadcast new player
    socketio.emit('player_update', next_player.to_dict())
        
    return jsonify(next_player.to_dict())

@api_bp.route('/purchase_history/<user>')
@login_required
def purchase_history(user):
    """API endpoint to get purchase history for a user."""
    if not container.team_service:
        container.initialize()
        
    # Ensure the logged-in user is requesting their own history
    if session.get('team_name') != user and session.get('role') != 'admin':
        return jsonify({'error': 'Unauthorized to view this team\'s purchase history'}), 403

    history = container.team_service.get_team_purchases(user)
    return jsonify(history)

@api_bp.route('/requirements/<user>')
@login_required
def team_requirements(user):
    """API endpoint to get remaining requirements for a user."""
    if not container.auction_service:
        container.initialize()
        
    # Ensure the logged-in user is requesting their own requirements
    if session.get('team_name') != user and session.get('role') != 'admin':
        return jsonify({'error': 'Unauthorized to view this team\'s requirements'}), 403

    requirements = container.auction_service.get_remaining_requirements(user)
    return jsonify(requirements)

# Admin-only routes
@api_bp.route('/admin/all_wallets')
@admin_required
def admin_all_wallets():
    if not container.team_service:
        container.initialize()
    wallets = container.team_service.get_all_wallets()
    return jsonify(wallets)

@api_bp.route('/admin/all_purchases')
@admin_required
def admin_all_purchases():
    if not container.purchase_repo:
        container.initialize()
    purchases = container.purchase_repo.get_all()
    return jsonify(purchases)

@api_bp.route('/admin/change_password', methods=['POST'])
@admin_required
def admin_change_password():
    data = request.get_json(silent=True) or {}
    team_name = data.get('team_name')
    new_password = data.get('new_password')

    if not team_name or not new_password:
        return jsonify({'error': 'Team name and new password are required'}), 400

    if not container.team_service:
        container.initialize()

    team = container.team_service.get_team(team_name)
    if not team:
        return jsonify({'error': 'Team not found'}), 404

    hashed_password = generate_password_hash(new_password)
    container.team_service.update_team_password(team_name, hashed_password)
    return jsonify({'message': f'Password for {team_name} updated successfully'}), 200

@api_bp.route('/admin/change_role', methods=['POST'])
@admin_required
def admin_change_role():
    data = request.get_json(silent=True) or {}
    team_name = data.get('team_name')
    new_role = data.get('new_role')

    if not team_name or not new_role:
        return jsonify({'error': 'Team name and new role are required'}), 400

    if new_role not in ['user', 'admin']:
        return jsonify({'error': 'Invalid role. Must be \'user\' or \'admin\''}), 400

    if not container.team_service:
        container.initialize()

    team = container.team_service.get_team(team_name)
    if not team:
        return jsonify({'error': 'Team not found'}), 404

    container.team_service.update_team_role(team_name, new_role)
    return jsonify({'message': f'Role for {team_name} updated to {new_role} successfully'}), 200

@api_bp.route('/admin/download_purchases_csv')
@admin_required
def download_purchases_csv():
    if not container.purchase_repo:
        container.initialize()

    all_purchases = container.purchase_repo.get_all()

    # Create a CSV in memory
    si = StringIO()
    cw = csv.writer(si)

    # Write headers
    if all_purchases:
        headers = ['Team Name', 'Player Name', 'Amount', 'Category', 'Type', 'Purchased At']
        cw.writerow(headers)

        # Write data rows
        for p in all_purchases:
            cw.writerow([
                p['team_name'],
                p['player_name'],
                p['amount'],
                p['category'],
                p['type'],
                p['purchased_at'].isoformat() if p['purchased_at'] else ''
            ])
    else:
        cw.writerow(['No purchase history available.'])

    output = si.getvalue()
    response = Response(output, mimetype='text/csv')
    response.headers["Content-Disposition"] = "attachment; filename=purchase_history.csv"
    return response
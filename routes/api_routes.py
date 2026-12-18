from flask import jsonify, request, session, Response
from werkzeug.security import generate_password_hash
import csv
import logging
from io import StringIO
from . import api_bp
from services.container import container
from extensions import socketio
from events.socket_events import broadcast_wallets
from utils.auth_decorators import login_required, admin_required

@api_bp.route('/current_player')
@login_required
def current_player():
    """The player currently up for auction (visible to every logged-in account)."""
    if not container.auction_service:
        container.initialize()
    player = container.auction_service.get_current_player() or container.auction_service.select_next_player()
    return jsonify(player.to_dict() if player else None)

@api_bp.route('/recent_sales')
@admin_required
def recent_sales():
    """Latest sales, newest first. Admin only: teams never see who bought whom."""
    if not container.purchase_repo:
        container.initialize()
    rows = container.purchase_repo.get_all()[:15]
    return jsonify([
        {'team': r['team_name'], 'player_name': r['player_name'], 'amount': r['amount']} for r in rows
    ])

@api_bp.route('/my_wallet')
@login_required
def my_wallet():
    """The logged-in team's own wallet."""
    if not container.team_service:
        container.initialize()
    name = session.get('team_name')
    return jsonify({'team_name': name, 'wallet': container.team_service.get_wallet_balance(name)})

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

@api_bp.route('/squad_balance/<user>')
@login_required
def squad_balance(user):
    """Count, min and max per role for one team (the team itself or the admin)."""
    if not container.auction_service:
        container.initialize()
    if session.get('team_name') != user and session.get('role') != 'admin':
        return jsonify({'error': 'Unauthorized'}), 403
    return jsonify(container.auction_service.get_squad_balance(user))

@api_bp.route('/suggestion/<user>')
@login_required
def team_suggestion(user):
    """Buy / skip advice for the player on the stage (the team itself or the admin). On for every team."""
    if not container.suggestion_service:
        container.initialize()
    if session.get('team_name') != user and session.get('role') != 'admin':
        return jsonify({'error': 'Unauthorized'}), 403
    team = container.team_service.get_team(user)
    if not team or team.role != 'user':
        return jsonify({'error': 'Team not found'}), 404
    return jsonify(container.suggestion_service.get_suggestion(user))

@api_bp.route('/suggestion/<user>/scenario')
@login_required
def team_scenario(user):
    """'If I win him at this price': private to the asking team (or the admin)."""
    if not container.suggestion_service:
        container.initialize()
    if session.get('team_name') != user and session.get('role') != 'admin':
        return jsonify({'error': 'Unauthorized'}), 403
    team = container.team_service.get_team(user)
    if not team or team.role != 'user':
        return jsonify({'error': 'Team not found'}), 404
    try:
        bid = int(request.args.get('bid', ''))
    except ValueError:
        return jsonify({'error': 'Invalid bid'}), 400
    if bid <= 0:
        return jsonify({'error': 'Invalid bid'}), 400
    result = container.suggestion_service.scenario(user, bid)
    if result is None:
        return jsonify({'error': 'No player currently up for auction'}), 400
    return jsonify(result)

@api_bp.route('/analytics/<user>')
@login_required
def team_analytics(user):
    """Everything the analytics page needs for one team (the team itself or the admin)."""
    if not container.auction_service:
        container.initialize()
    if session.get('team_name') != user and session.get('role') != 'admin':
        return jsonify({'error': 'Unauthorized'}), 403
    team = container.team_service.get_team(user)
    if not team or team.role != 'user':
        return jsonify({'error': 'Team not found'}), 404
    return jsonify(container.auction_service.get_team_analytics(user))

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

@api_bp.route('/admin/teams', methods=['GET'])
@admin_required
def admin_list_teams():
    if not container.team_service:
        container.initialize()
    return jsonify(container.team_service.list_teams())

@api_bp.route('/admin/teams', methods=['POST'])
@admin_required
def admin_create_team():
    data = request.get_json(silent=True) or {}
    name = (data.get('team_name') or '').strip()
    password = data.get('password')
    try:
        wallet = int(data.get('wallet'))
    except (TypeError, ValueError):
        return jsonify({'error': 'Wallet must be a number'}), 400

    if not name or not password:
        return jsonify({'error': 'Team name and password are required'}), 400
    if wallet < 0:
        return jsonify({'error': 'Wallet cannot be negative'}), 400
    if name.lower() == 'admin':
        return jsonify({'error': "'admin' is a reserved name"}), 400

    if not container.team_service:
        container.initialize()
    if container.team_service.get_team(name):
        return jsonify({'error': 'Team name already exists'}), 409

    container.team_service.create_team(name, generate_password_hash(password), 'user', wallet)
    broadcast_wallets()
    return jsonify({'message': f'Team {name} created'}), 201

@api_bp.route('/admin/set_wallet', methods=['POST'])
@admin_required
def admin_set_wallet():
    data = request.get_json(silent=True) or {}
    name = data.get('team_name')
    try:
        wallet = int(data.get('wallet'))
    except (TypeError, ValueError):
        return jsonify({'error': 'Wallet must be a number'}), 400
    if wallet < 0:
        return jsonify({'error': 'Wallet cannot be negative'}), 400

    if not container.team_service:
        container.initialize()
    team = container.team_service.get_team(name) if name else None
    if not team or team.role != 'user':
        return jsonify({'error': 'Team not found'}), 404

    container.team_service.set_wallet(name, wallet)
    broadcast_wallets()
    return jsonify({'message': f'Wallet for {name} updated'}), 200

@api_bp.route('/admin/sell', methods=['POST'])
@admin_required
def admin_sell_player():
    """Sell the current player to a team at the given price."""
    if not container.auction_service:
        container.initialize()
    data = request.get_json(silent=True) or {}
    team_name = data.get('team_name')
    try:
        amount = int(data.get('amount'))
    except (TypeError, ValueError):
        return jsonify({'error': 'Invalid amount'}), 400

    team = container.team_service.get_team(team_name) if team_name else None
    if not team or team.role != 'user':
        return jsonify({'error': 'Team not found'}), 404

    player = container.auction_service.get_current_player()
    if not player:
        return jsonify({'error': 'No player currently up for auction'}), 400

    try:
        container.suggestion_service.record_prediction(player)
    except Exception:
        logging.getLogger(__name__).exception("Could not record the price prediction (sale continues)")

    success, error = container.auction_service.purchase_player(
        player_id=player.id, team_name=team_name, bid_amount=amount
    )
    if not success:
        return jsonify({'error': error}), 400

    socketio.emit('purchase_notification', {
        'player_name': player.player_name, 'team': team_name, 'amount': amount
    })
    broadcast_wallets()
    next_player = container.auction_service.get_current_player()
    socketio.emit('player_update', next_player.to_dict() if next_player else None)
    return jsonify({'message': f'{player.player_name} sold to {team_name}'}), 200

@api_bp.route('/admin/skip', methods=['POST'])
@admin_required
def admin_skip_player():
    """Mark the current player unsold and move to the next one."""
    if not container.auction_service:
        container.initialize()
    next_player = container.auction_service.skip_player()
    socketio.emit('player_update', next_player.to_dict() if next_player else None)
    return jsonify(next_player.to_dict() if next_player else {'status': 'no_players'})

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
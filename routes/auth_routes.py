from flask import request, jsonify, session
from werkzeug.security import generate_password_hash, check_password_hash
from . import auth_bp
from services.container import container
import logging

logger = logging.getLogger(__name__)

@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json(silent=True) or {}
    team_name = data.get('team_name')
    password = data.get('password')

    if not team_name or not password:
        return jsonify({'error': 'Team name and password are required'}), 400

    if not container.team_service:
        container.initialize()

    team = container.team_service.get_team_with_password(team_name)

    if team and check_password_hash(team.password_hash, password):
        session['team_id'] = team.id
        session['team_name'] = team.name
        session['role'] = team.role
        return jsonify({'message': 'Login successful', 'team_name': team.name, 'role': team.role}), 200
    else:
        return jsonify({'error': 'Invalid team name or password'}), 401

@auth_bp.route('/logout')
def logout():
    session.pop('team_id', None)
    session.pop('team_name', None)
    session.pop('role', None)
    return jsonify({'message': 'Logged out successfully'}), 200

@auth_bp.route('/status', methods=['GET'])
def auth_status():
    if 'team_name' in session:
        return jsonify({
            'logged_in': True,
            'team_name': session['team_name'],
            'role': session['role']
        }), 200
    return jsonify({'logged_in': False}), 200

@auth_bp.route('/change_password', methods=['POST'])
def change_password():
    """Let the logged-in user (admin or team) change their own password."""
    if 'team_name' not in session:
        return jsonify({'error': 'Unauthorized: Login required'}), 401

    data = request.get_json(silent=True) or {}
    current_password = data.get('current_password')
    new_password = data.get('new_password')

    if not current_password or not new_password:
        return jsonify({'error': 'Current and new password are required'}), 400
    if len(new_password) < 4:
        return jsonify({'error': 'New password must be at least 4 characters'}), 400

    if not container.team_service:
        container.initialize()

    team = container.team_service.get_team_with_password(session['team_name'])
    if not team or not check_password_hash(team.password_hash, current_password):
        return jsonify({'error': 'Current password is incorrect'}), 403

    container.team_service.update_team_password(team.name, generate_password_hash(new_password))
    return jsonify({'message': 'Password changed successfully'}), 200

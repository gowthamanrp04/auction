from flask import request, jsonify, session
from werkzeug.security import generate_password_hash, check_password_hash
from . import auth_bp
from services.container import container
import logging

logger = logging.getLogger(__name__)

@auth_bp.route('/register', methods=['POST'])
def register():
    data = request.get_json(silent=True) or {}
    team_name = data.get('team_name')
    password = data.get('password')
    role = 'user'  # Self-registration is always a regular user; admins are promoted via /api/admin/change_role

    if not team_name or not password:
        return jsonify({'error': 'Team name and password are required'}), 400

    if not container.team_service:
        container.initialize()

    # Check if team already exists
    if container.team_service.get_team(team_name):
        return jsonify({'error': 'Team name already registered'}), 409

    hashed_password = generate_password_hash(password)
    team_id = container.team_service.create_team(team_name, hashed_password, role)

    session['team_id'] = team_id
    session['team_name'] = team_name
    session['role'] = role

    return jsonify({'message': 'Registration successful', 'team_name': team_name, 'role': role}), 201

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
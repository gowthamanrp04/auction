from auto_import import reset_and_import_data
from flask import Flask, render_template, request, redirect, url_for, jsonify
from flask_socketio import SocketIO, emit
import random
import logging
from db import get_db  

app = Flask(__name__)
app.config['SECRET_KEY'] = 'ipl-auction-secret-2025'
socketio = SocketIO(app, cors_allowed_origins="*")

# Logging
logging.basicConfig(
    filename='auction_system.log',
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

# Global variables
current_player = None
players = []


# --------------------------------------------------------
#   LOAD PLAYERS BY STATUS
# --------------------------------------------------------
def load_players(status="available"):
    global players
    db = get_db()
    cursor = db.cursor(dictionary=True)

    cursor.execute("""
        SELECT 
            id,
            player_name,
            category,
            type,
            base_price AS price,
            status,
            image_url
        FROM players
        WHERE status=%s
    """, (status,))

    rows = cursor.fetchall()
    players = rows

    logging.info(f"Loaded {len(players)} players with status '{status}'")

    cursor.close()
    db.close()


# --------------------------------------------------------
#   LOAD TEAM WALLETS
# --------------------------------------------------------
def load_users():
    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT name, wallet FROM teams")
    rows = cursor.fetchall()
    cursor.close()
    db.close()

    return {row['name']: row['wallet'] for row in rows}


# --------------------------------------------------------
#   UPDATE WALLET AFTER PURCHASE
# --------------------------------------------------------
def update_wallet(user, amount):
    db = get_db()
    cursor = db.cursor()
    cursor.execute("UPDATE teams SET wallet = wallet - %s WHERE name=%s", (amount, user))
    db.commit()
    cursor.close()
    db.close()


# --------------------------------------------------------
#   LOAD PURCHASE COUNTS BY CATEGORY
# --------------------------------------------------------
def load_purchase_count(user):
    db = get_db()
    cursor = db.cursor(dictionary=True)

    cursor.execute("""
        SELECT p.category, COUNT(*) AS count
        FROM purchases pr
        JOIN players p ON pr.player_id = p.id
        WHERE pr.team_name = %s
        GROUP BY p.category
    """, (user,))

    rows = cursor.fetchall()

    cursor.close()
    db.close()

    counts = {
        "overseas": 0,
        "uncapped": 0,
        "wicket_keeper": 0,
        "batsman": 0,
        "bowler": 0,
        "allrounder": 0
    }

    for row in rows:
        counts[row["category"]] = row["count"]

    return counts


# --------------------------------------------------------
#   PURCHASE VALIDATION WITH REAL IPL LOGIC
# --------------------------------------------------------
def is_purchase_valid(user, player):
    counts = load_purchase_count(user)
    total_players = sum(counts.values())
    category = player["category"]

    # -----------------------------------------
    # ALWAYS ENFORCE MAXIMUM LIMITS
    # -----------------------------------------
    if total_players >= 25:
        return False, "You have reached the maximum squad limit of 25 players."

    if category == "overseas" and counts["overseas"] >= 8:
        return False, "You cannot buy more than 8 overseas players."

    # -----------------------------------------
    # EARLY AUCTION (FREE BUY MODE)
    # No minimum roles enforced until 16 players
    # -----------------------------------------
    if total_players < 16:
        return True, None

    # -----------------------------------------
    # MID AUCTION (16 to 19 players)
    # Still free buy, no blocking
    # -----------------------------------------
    if 16 <= total_players < 20:
        return True, None

    # -----------------------------------------
    # FINAL AUCTION (STRICT MODE)
    # When squad size >= 20, apply all category rules
    # -----------------------------------------
    if total_players >= 20:

        if counts["uncapped"] < 2 and category != "uncapped":
            return False, "You must buy at least 2 uncapped players."

        if counts["wicket_keeper"] < 2 and category != "wicket_keeper":
            return False, "You must buy at least 2 wicket keepers."

        if counts["batsman"] < 3 and category != "batsman":
            return False, "You must buy at least 3 batsmen."

        if counts["bowler"] < 3 and category != "bowler":
            return False, "You must buy at least 3 bowlers."

        if counts["allrounder"] < 2 and category != "allrounder":
            return False, "You must buy at least 2 all-rounders."

    return True, None


# --------------------------------------------------------
#   MARK PLAYER SOLD / UNSOLD
# --------------------------------------------------------
def mark_player_sold(player_id, team, amount):
    db = get_db()
    cursor = db.cursor()

    # Verify player exists before updating
    cursor.execute("SELECT id FROM players WHERE id=%s", (player_id,))
    if not cursor.fetchone():
        logging.error(f"Player ID {player_id} not found in database")
        cursor.close()
        db.close()
        raise ValueError(f"Player ID {player_id} does not exist")

    cursor.execute("UPDATE players SET status='sold' WHERE id=%s", (player_id,))
    cursor.execute("""
        INSERT INTO purchases (player_id, team_name, amount)
        VALUES (%s, %s, %s)
    """, (player_id, team, amount))

    db.commit()
    cursor.close()
    db.close()
    logging.info(f"Player {player_id} sold to {team} for {amount}")


def mark_player_unsold(player_id):
    db = get_db()
    cursor = db.cursor()
    cursor.execute("UPDATE players SET status='unsold' WHERE id=%s", (player_id,))
    db.commit()
    cursor.close()
    db.close()


# --------------------------------------------------------
#   ROUTES
# --------------------------------------------------------

@app.route('/')
def index():
    return render_template('index.html', users=load_users().keys())


@app.route('/auction')
def auction():
    global current_player, players

    user = request.args.get('user')
    if not user:
        return redirect(url_for('index'))

    # Load available
    if not players:
        load_players("available")

    # If done → load unsold
    if not players:
        load_players("unsold")

    # Nothing left
    if not players:
        current_player = None
        return render_template("auction.html", player=None, user=user, finished=True)

    # Select current player
    if current_player is None:
        current_player = random.choice(players)
        logging.info(f"Selected player: {current_player['player_name']}")
        # Broadcast new player to all connected clients
        socketio.emit('player_update', current_player)

    return render_template("auction.html", player=current_player, user=user)


@app.route('/current_player')
def get_current_player():
    return jsonify(current_player if current_player else {})


@app.route('/all_wallet_balances')
def all_wallet_balances():
    return jsonify(load_users())


@app.route('/user_wallet')
def user_wallet():
    user = request.args.get('user')
    users = load_users()
    return jsonify({"wallet": users.get(user, 0)})


@app.route('/purchase_history/<user>')
def purchase_history(user):
    db = get_db()
    cursor = db.cursor(dictionary=True)

    cursor.execute("""
        SELECT 
            p.player_name,
            pr.amount AS purchase_amount,
            p.category,
            p.type,
            pr.purchased_at
        FROM purchases pr
        JOIN players p ON p.id = pr.player_id
        WHERE pr.team_name = %s
    """, (user,))

    rows = cursor.fetchall()
    cursor.close()
    db.close()

    return jsonify(rows)


# --------------------------------------------------------
#   NOT INTERESTED
# --------------------------------------------------------
@app.route('/not_interested/<user>', methods=['POST'])
def not_interested(user):
    global current_player, players

    if current_player:
        mark_player_unsold(current_player['id'])

    
    load_players("available")
    if not players:
        load_players("unsold")

    if not players:
        current_player = None
        return jsonify({"status": "no_players"})

    current_player = random.choice(players)
    # Broadcast new player to all connected clients
    socketio.emit('player_update', current_player)
    return jsonify(current_player)


# --------------------------------------------------------
#   BUY PLAYER
# --------------------------------------------------------
@app.route('/buy/<user>/<player_name>', methods=['POST'])
def buy(user, player_name):
    global current_player, players

    if not current_player or current_player['player_name'] != player_name:
        return "No current player", 400

    bid_amount = int(request.form['bid_amount'])
    wallet = load_users().get(user, 0)

    if wallet < bid_amount:
        return "Insufficient funds", 400

    # Validate purchase rules
    is_valid, message = is_purchase_valid(user, current_player)
    if not is_valid:
        return message, 400

    # Log player info for debugging
    logging.info(f"Attempting to purchase player: {current_player['player_name']} (ID: {current_player['id']}, Type: {type(current_player['id'])})")
    
    # Mark sold
    mark_player_sold(current_player['id'], user, bid_amount)

    # Deduct wallet
    update_wallet(user, bid_amount)

    # Broadcast purchase notification
    socketio.emit('purchase_notification', {
        'player_name': current_player['player_name'],
        'team': user,
        'amount': bid_amount
    })

    # Broadcast wallet update
    socketio.emit('wallet_update', load_users())

    # Reset player
    current_player = None

    # Reload player list
    load_players("available")
    if not players:
        load_players("unsold")

    return redirect(url_for('auction', user=user))


# --------------------------------------------------------
#   START APP
# --------------------------------------------------------
# --------------------------------------------------------
#   WEBSOCKET EVENTS
# --------------------------------------------------------
@socketio.on('connect')
def handle_connect():
    logging.info('Client connected')
    emit('player_update', current_player if current_player else {})
    emit('wallet_update', load_users())

@socketio.on('disconnect')
def handle_disconnect():
    logging.info('Client disconnected')


if __name__ == '__main__':
    print("\nStarting IPL Auction App...")
    reset_and_import_data()   
    load_players()            
    socketio.run(app, host='0.0.0.0', port=5000, debug=False, allow_unsafe_werkzeug=True)

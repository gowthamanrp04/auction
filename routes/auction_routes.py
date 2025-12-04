from flask import render_template, request, redirect, url_for, flash
from . import auction_bp
from services.container import container

@auction_bp.route('/')
def index():
    """Home page route."""
    # Ensure services are initialized
    if not container.team_service:
        container.initialize()
        
    teams = container.team_service.get_all_wallets().keys()
    return render_template('index.html', users=teams)

@auction_bp.route('/auction')
def auction():
    """Auction page route."""
    user = request.args.get('user')
    if not user:
        return redirect(url_for('auction.index'))

    # Ensure services are initialized
    if not container.auction_service:
        container.initialize()

    # Get current player or select next
    current_player = container.auction_service.get_current_player()
    
    # If no current player, try to select one
    if not current_player:
        current_player = container.auction_service.select_next_player()

    # If still no player, auction is finished
    if not current_player:
        return render_template("auction.html", player=None, user=user, finished=True)

    return render_template("auction.html", player=current_player.to_dict(), user=user)

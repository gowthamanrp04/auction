from flask import Blueprint

# Create blueprints
auction_bp = Blueprint('auction', __name__)
api_bp = Blueprint('api', __name__)

from . import auction_routes
from . import api_routes

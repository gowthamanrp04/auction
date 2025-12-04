from flask_socketio import SocketIO

# Initialize SocketIO with CORS allowed
socketio = SocketIO(cors_allowed_origins="*")

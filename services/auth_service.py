from typing import Optional, Tuple
from models.team import Team
from repositories.team_repository import TeamRepository
from werkzeug.security import generate_password_hash, check_password_hash
import logging

class AuthService:
    """Service for user authentication and authorization."""

    def __init__(self, team_repository: TeamRepository):
        self.team_repo = team_repository
        self.logger = logging.getLogger(__name__)

    def register_team(self, name: str, wallet: int, password: str, role: str = 'user') -> Tuple[bool, Optional[str]]:
        """Register a new team with a hashed password."""
        if self.team_repo.get_by_name(name):
            return False, "Team name already exists"

        hashed_password = generate_password_hash(password)
        new_team = Team(id=0, name=name, wallet=wallet, password_hash=hashed_password, role=role)
        try:
            self.team_repo.create_team(new_team)
            self.logger.info(f"Team {name} registered with role {role}")
            return True, None
        except Exception as e:
            self.logger.error(f"Error registering team {name}: {e}")
            return False, f"Error registering team: {e}"

    def login_team(self, name: str, password: str) -> Tuple[Optional[Team], Optional[str]]:
        """Authenticate a team and return the team object if successful."""
        team = self.team_repo.get_by_name(name)
        if not team or not team.password_hash or not check_password_hash(team.password_hash, password):
            return None, "Invalid team name or password"

        self.logger.info(f"Team {name} logged in successfully with role {team.role}")
        return team, None

    def change_password(self, team_name: str, new_password: str) -> Tuple[bool, Optional[str]]:
        """Change a team's password."""
        team = self.team_repo.get_by_name(team_name)
        if not team:
            return False, "Team not found"

        hashed_password = generate_password_hash(new_password)
        try:
            self.team_repo.update_password(team_name, hashed_password)
            self.logger.info(f"Password for team {team_name} changed successfully")
            return True, None
        except Exception as e:
            self.logger.error(f"Error changing password for team {team_name}: {e}")
            return False, f"Error changing password: {e}"

    def get_team_role(self, team_name: str) -> Optional[str]:
        """Get the role of a team."""
        team = self.team_repo.get_by_name(team_name)
        return team.role if team else None

    def is_admin(self, team_name: str) -> bool:
        """Check if a team has admin role."""
        return self.get_team_role(team_name) == 'admin'

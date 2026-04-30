import os
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_PATH = os.path.join(BASE_DIR, 'voting_system.db')

VOTING_CONFIG = {
    'election_name': '电子投票选举系统',
    'election_year': datetime.now().year,
    'max_votes_per_voter': 1,
    'voting_open': True,
    'require_voter_verification': True,
    'anonymous_voting': True,
    'anti_cheating': {
        'ip_limit': True,
        'cookie_limit': True,
        'session_limit': True,
        'vote_rate_limit': 3,
        'rate_limit_window': 60
    }
}

ADMIN_CREDENTIALS = {
    'username': 'admin',
    'password': 'admin123'
}

import sqlite3
import hashlib
from datetime import datetime
from config import DATABASE_PATH

class Database:
    def __init__(self):
        self.connection = None
        self.connect()
        self.create_tables()
    
    def connect(self):
        self.connection = sqlite3.connect(DATABASE_PATH)
        self.connection.row_factory = sqlite3.Row
        self.cursor = self.connection.cursor()
    
    def create_tables(self):
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS candidates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                party TEXT,
                description TEXT,
                photo_path TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS voters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                full_name TEXT NOT NULL,
                id_number TEXT UNIQUE,
                email TEXT,
                phone TEXT,
                is_verified BOOLEAN DEFAULT 0,
                verification_code TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_login TIMESTAMP
            )
        ''')
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS votes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                voter_id INTEGER,
                candidate_id INTEGER NOT NULL,
                vote_hash TEXT UNIQUE NOT NULL,
                ip_address TEXT,
                user_agent TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (voter_id) REFERENCES voters (id),
                FOREIGN KEY (candidate_id) REFERENCES candidates (id)
            )
        ''')
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS admin_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                admin_username TEXT NOT NULL,
                action TEXT NOT NULL,
                details TEXT,
                ip_address TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS anti_cheat_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ip_address TEXT,
                voter_id INTEGER,
                action TEXT NOT NULL,
                details TEXT,
                is_blocked BOOLEAN DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (voter_id) REFERENCES voters (id)
            )
        ''')
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS election_settings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                key TEXT UNIQUE NOT NULL,
                value TEXT NOT NULL,
                description TEXT
            )
        ''')
        
        self.connection.commit()
    
    def close(self):
        if self.connection:
            self.connection.close()
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

class Candidate:
    def __init__(self, db):
        self.db = db
    
    def add(self, name, party=None, description=None, photo_path=None):
        self.db.cursor.execute('''
            INSERT INTO candidates (name, party, description, photo_path)
            VALUES (?, ?, ?, ?)
        ''', (name, party, description, photo_path))
        self.db.connection.commit()
        return self.db.cursor.lastrowid
    
    def get_all(self):
        self.db.cursor.execute('SELECT * FROM candidates ORDER BY id')
        return self.db.cursor.fetchall()
    
    def get_by_id(self, candidate_id):
        self.db.cursor.execute('SELECT * FROM candidates WHERE id = ?', (candidate_id,))
        return self.db.cursor.fetchone()
    
    def update(self, candidate_id, name=None, party=None, description=None, photo_path=None):
        update_fields = []
        update_values = []
        
        if name:
            update_fields.append('name = ?')
            update_values.append(name)
        if party:
            update_fields.append('party = ?')
            update_values.append(party)
        if description:
            update_fields.append('description = ?')
            update_values.append(description)
        if photo_path:
            update_fields.append('photo_path = ?')
            update_values.append(photo_path)
        
        update_fields.append('updated_at = CURRENT_TIMESTAMP')
        update_values.append(candidate_id)
        
        query = f'UPDATE candidates SET {", ".join(update_fields)} WHERE id = ?'
        self.db.cursor.execute(query, update_values)
        self.db.connection.commit()
    
    def delete(self, candidate_id):
        self.db.cursor.execute('DELETE FROM candidates WHERE id = ?', (candidate_id,))
        self.db.connection.commit()

class Voter:
    def __init__(self, db):
        self.db = db
    
    def hash_password(self, password):
        return hashlib.sha256(password.encode()).hexdigest()
    
    def register(self, username, password, full_name, id_number=None, email=None, phone=None):
        password_hash = self.hash_password(password)
        
        try:
            self.db.cursor.execute('''
                INSERT INTO voters (username, password_hash, full_name, id_number, email, phone)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (username, password_hash, full_name, id_number, email, phone))
            self.db.connection.commit()
            return self.db.cursor.lastrowid
        except sqlite3.IntegrityError:
            return None
    
    def login(self, username, password):
        password_hash = self.hash_password(password)
        self.db.cursor.execute('''
            SELECT * FROM voters WHERE username = ? AND password_hash = ?
        ''', (username, password_hash))
        voter = self.db.cursor.fetchone()
        
        if voter:
            self.db.cursor.execute('''
                UPDATE voters SET last_login = CURRENT_TIMESTAMP WHERE id = ?
            ''', (voter['id'],))
            self.db.connection.commit()
        
        return voter
    
    def get_by_id(self, voter_id):
        self.db.cursor.execute('SELECT * FROM voters WHERE id = ?', (voter_id,))
        return self.db.cursor.fetchone()
    
    def verify(self, voter_id):
        self.db.cursor.execute('''
            UPDATE voters SET is_verified = 1 WHERE id = ?
        ''', (voter_id,))
        self.db.connection.commit()
    
    def has_voted(self, voter_id):
        self.db.cursor.execute('''
            SELECT COUNT(*) FROM votes WHERE voter_id = ?
        ''', (voter_id,))
        return self.db.cursor.fetchone()[0] > 0

class Vote:
    def __init__(self, db):
        self.db = db
    
    def generate_vote_hash(self, voter_id, candidate_id, timestamp):
        data = f"{voter_id}-{candidate_id}-{timestamp}-{datetime.now().microsecond}"
        return hashlib.sha256(data.encode()).hexdigest()
    
    def cast(self, voter_id, candidate_id, ip_address=None, user_agent=None):
        timestamp = datetime.now().isoformat()
        vote_hash = self.generate_vote_hash(voter_id, candidate_id, timestamp)
        
        try:
            self.db.cursor.execute('''
                INSERT INTO votes (voter_id, candidate_id, vote_hash, ip_address, user_agent)
                VALUES (?, ?, ?, ?, ?)
            ''', (voter_id, candidate_id, vote_hash, ip_address, user_agent))
            self.db.connection.commit()
            return self.db.cursor.lastrowid
        except sqlite3.IntegrityError:
            return None
    
    def get_results(self):
        self.db.cursor.execute('''
            SELECT c.id, c.name, c.party, COUNT(v.id) as vote_count
            FROM candidates c
            LEFT JOIN votes v ON c.id = v.candidate_id
            GROUP BY c.id, c.name, c.party
            ORDER BY vote_count DESC
        ''')
        return self.db.cursor.fetchall()
    
    def get_total_votes(self):
        self.db.cursor.execute('SELECT COUNT(*) FROM votes')
        return self.db.cursor.fetchone()[0]
    
    def get_vote_by_hash(self, vote_hash):
        self.db.cursor.execute('''
            SELECT v.*, c.name as candidate_name
            FROM votes v
            JOIN candidates c ON v.candidate_id = c.id
            WHERE v.vote_hash = ?
        ''', (vote_hash,))
        return self.db.cursor.fetchone()

class AntiCheat:
    def __init__(self, db):
        self.db = db
    
    def record_action(self, ip_address, voter_id, action, details):
        self.db.cursor.execute('''
            INSERT INTO anti_cheat_records (ip_address, voter_id, action, details)
            VALUES (?, ?, ?, ?)
        ''', (ip_address, voter_id, action, details))
        self.db.connection.commit()
    
    def is_ip_blocked(self, ip_address):
        self.db.cursor.execute('''
            SELECT COUNT(*) FROM anti_cheat_records
            WHERE ip_address = ? AND is_blocked = 1
        ''', (ip_address,))
        return self.db.cursor.fetchone()[0] > 0
    
    def check_rate_limit(self, ip_address, window_seconds=60, max_votes=3):
        self.db.cursor.execute('''
            SELECT COUNT(*) FROM votes
            WHERE ip_address = ?
            AND created_at >= datetime('now', '-' || ? || ' seconds')
        ''', (ip_address, window_seconds))
        vote_count = self.db.cursor.fetchone()[0]
        return vote_count >= max_votes
    
    def block_ip(self, ip_address, reason):
        self.db.cursor.execute('''
            INSERT INTO anti_cheat_records (ip_address, action, details, is_blocked)
            VALUES (?, ?, ?, 1)
        ''', (ip_address, 'BLOCK_IP', reason))
        self.db.connection.commit()

class AdminLog:
    def __init__(self, db):
        self.db = db
    
    def log(self, admin_username, action, details=None, ip_address=None):
        self.db.cursor.execute('''
            INSERT INTO admin_logs (admin_username, action, details, ip_address)
            VALUES (?, ?, ?, ?)
        ''', (admin_username, action, details, ip_address))
        self.db.connection.commit()
    
    def get_all(self):
        self.db.cursor.execute('''
            SELECT * FROM admin_logs ORDER BY created_at DESC
        ''')
        return self.db.cursor.fetchall()

import sqlite3
import hashlib
import secrets
import hmac
from datetime import datetime
from config import DATABASE_PATH

PBKDF2_ITERATIONS = 100000
SALT_LENGTH = 32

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
                password_salt TEXT NOT NULL,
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
            CREATE TABLE IF NOT EXISTS voter_vote_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                voter_id INTEGER UNIQUE NOT NULL,
                has_voted BOOLEAN DEFAULT 0,
                vote_token TEXT UNIQUE,
                voted_at TIMESTAMP,
                ip_address TEXT,
                user_agent TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (voter_id) REFERENCES voters (id)
            )
        ''')
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS anonymous_votes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                candidate_id INTEGER NOT NULL,
                vote_hash TEXT UNIQUE NOT NULL,
                anonymous_token TEXT UNIQUE NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (candidate_id) REFERENCES candidates (id)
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
    
    def generate_salt(self):
        return secrets.token_hex(SALT_LENGTH)
    
    def hash_password(self, password, salt=None):
        if salt is None:
            salt = self.generate_salt()
        
        password_hash = hashlib.pbkdf2_hmac(
            'sha256',
            password.encode('utf-8'),
            salt.encode('utf-8'),
            PBKDF2_ITERATIONS
        )
        return password_hash.hex(), salt
    
    def verify_password(self, password, stored_hash, stored_salt):
        computed_hash, _ = self.hash_password(password, stored_salt)
        return hmac.compare_digest(computed_hash, stored_hash)
    
    def register(self, username, password, full_name, id_number=None, email=None, phone=None):
        password_hash, password_salt = self.hash_password(password)
        
        try:
            self.db.cursor.execute('''
                INSERT INTO voters (username, password_hash, password_salt, full_name, id_number, email, phone)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (username, password_hash, password_salt, full_name, id_number, email, phone))
            self.db.connection.commit()
            return self.db.cursor.lastrowid
        except sqlite3.IntegrityError:
            return None
    
    def login(self, username, password):
        self.db.cursor.execute('''
            SELECT * FROM voters WHERE username = ?
        ''', (username,))
        voter = self.db.cursor.fetchone()
        
        if voter and self.verify_password(password, voter['password_hash'], voter['password_salt']):
            self.db.cursor.execute('''
                UPDATE voters SET last_login = CURRENT_TIMESTAMP WHERE id = ?
            ''', (voter['id'],))
            self.db.connection.commit()
            return voter
        
        return None
    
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
            SELECT has_voted FROM voter_vote_records WHERE voter_id = ?
        ''', (voter_id,))
        result = self.db.cursor.fetchone()
        return result is not None and result['has_voted'] == 1
    
    def get_or_create_vote_record(self, voter_id):
        self.db.cursor.execute('''
            SELECT * FROM voter_vote_records WHERE voter_id = ?
        ''', (voter_id,))
        record = self.db.cursor.fetchone()
        
        if record is None:
            vote_token = secrets.token_hex(32)
            self.db.cursor.execute('''
                INSERT INTO voter_vote_records (voter_id, has_voted, vote_token)
                VALUES (?, 0, ?)
            ''', (voter_id, vote_token))
            self.db.connection.commit()
            
            self.db.cursor.execute('''
                SELECT * FROM voter_vote_records WHERE voter_id = ?
            ''', (voter_id,))
            record = self.db.cursor.fetchone()
        
        return record

class Vote:
    def __init__(self, db):
        self.db = db
    
    def generate_anonymous_token(self):
        return secrets.token_hex(32)
    
    def generate_vote_hash(self, anonymous_token, candidate_id, timestamp):
        random_nonce = secrets.token_hex(16)
        data = f"{anonymous_token}-{candidate_id}-{timestamp}-{random_nonce}"
        return hashlib.sha256(data.encode()).hexdigest()
    
    def cast(self, voter_id, candidate_id, ip_address=None, user_agent=None):
        from models import Voter
        voter_manager = Voter(self.db)
        
        vote_record = voter_manager.get_or_create_vote_record(voter_id)
        
        if vote_record['has_voted']:
            return None
        
        timestamp = datetime.now().isoformat()
        anonymous_token = self.generate_anonymous_token()
        vote_hash = self.generate_vote_hash(anonymous_token, candidate_id, timestamp)
        
        try:
            self.db.cursor.execute('''
                INSERT INTO anonymous_votes (candidate_id, vote_hash, anonymous_token)
                VALUES (?, ?, ?)
            ''', (candidate_id, vote_hash, anonymous_token))
            
            self.db.cursor.execute('''
                UPDATE voter_vote_records 
                SET has_voted = 1, voted_at = CURRENT_TIMESTAMP, ip_address = ?, user_agent = ?
                WHERE voter_id = ?
            ''', (ip_address, user_agent, voter_id))
            
            self.db.connection.commit()
            
            return vote_hash
            
        except sqlite3.IntegrityError:
            self.db.connection.rollback()
            return None
    
    def get_results(self):
        self.db.cursor.execute('''
            SELECT c.id, c.name, c.party, COUNT(av.id) as vote_count
            FROM candidates c
            LEFT JOIN anonymous_votes av ON c.id = av.candidate_id
            GROUP BY c.id, c.name, c.party
            ORDER BY vote_count DESC
        ''')
        return self.db.cursor.fetchall()
    
    def get_total_votes(self):
        self.db.cursor.execute('SELECT COUNT(*) FROM anonymous_votes')
        return self.db.cursor.fetchone()[0]
    
    def verify_vote(self, vote_hash):
        self.db.cursor.execute('''
            SELECT av.vote_hash, av.created_at, c.name as candidate_name
            FROM anonymous_votes av
            JOIN candidates c ON av.candidate_id = c.id
            WHERE av.vote_hash = ?
        ''', (vote_hash,))
        result = self.db.cursor.fetchone()
        
        if result:
            return {
                'valid': True,
                'vote_hash': result['vote_hash'],
                'candidate_name': result['candidate_name'],
                'voted_at': result['created_at']
            }
        else:
            return {
                'valid': False,
                'message': '未找到该投票记录，请检查哈希是否正确'
            }
    
    def get_vote_by_hash(self, vote_hash):
        self.db.cursor.execute('''
            SELECT av.*, c.name as candidate_name
            FROM anonymous_votes av
            JOIN candidates c ON av.candidate_id = c.id
            WHERE av.vote_hash = ?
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
            SELECT COUNT(*) FROM voter_vote_records
            WHERE ip_address = ?
            AND has_voted = 1
            AND voted_at >= datetime('now', '-' || ? || ' seconds')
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

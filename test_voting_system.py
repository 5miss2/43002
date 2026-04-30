import os
import tempfile
import pytest
import hashlib
import hmac
from datetime import datetime
from unittest.mock import patch

from models import Database, Candidate, Voter, Vote, AntiCheat, AdminLog
from config import VOTING_CONFIG, ADMIN_CREDENTIALS


class TestDatabase:
    def setup_method(self):
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        self.temp_db_path = self.temp_db.name
        self.temp_db.close()
        
        with patch('models.DATABASE_PATH', self.temp_db_path):
            self.db = Database()
    
    def teardown_method(self):
        self.db.close()
        if os.path.exists(self.temp_db_path):
            os.remove(self.temp_db_path)
    
    def test_create_tables(self):
        self.db.cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [row[0] for row in self.db.cursor.fetchall()]
        
        expected_tables = ['candidates', 'voters', 'voter_vote_records', 'anonymous_votes', 
                           'votes', 'admin_logs', 'anti_cheat_records', 'election_settings']
        for table in expected_tables:
            assert table in tables


class TestCandidate:
    def setup_method(self):
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        self.temp_db_path = self.temp_db.name
        self.temp_db.close()
        
        with patch('models.DATABASE_PATH', self.temp_db_path):
            self.db = Database()
            self.candidate_manager = Candidate(self.db)
    
    def teardown_method(self):
        self.db.close()
        if os.path.exists(self.temp_db_path):
            os.remove(self.temp_db_path)
    
    def test_add_candidate(self):
        candidate_id = self.candidate_manager.add("张三", "民主党", "候选人简介")
        assert candidate_id is not None
        assert candidate_id > 0
    
    def test_get_all_candidates(self):
        self.candidate_manager.add("张三", "民主党")
        self.candidate_manager.add("李四", "共和党")
        
        candidates = self.candidate_manager.get_all()
        assert len(candidates) == 2
        assert candidates[0]['name'] == "张三"
        assert candidates[1]['name'] == "李四"
    
    def test_get_candidate_by_id(self):
        candidate_id = self.candidate_manager.add("张三", "民主党", "测试简介")
        candidate = self.candidate_manager.get_by_id(candidate_id)
        
        assert candidate is not None
        assert candidate['name'] == "张三"
        assert candidate['party'] == "民主党"
        assert candidate['description'] == "测试简介"
    
    def test_update_candidate(self):
        candidate_id = self.candidate_manager.add("张三", "民主党")
        self.candidate_manager.update(candidate_id, name="张三丰", party="更新党")
        
        candidate = self.candidate_manager.get_by_id(candidate_id)
        assert candidate['name'] == "张三丰"
        assert candidate['party'] == "更新党"
    
    def test_delete_candidate(self):
        candidate_id = self.candidate_manager.add("张三", "民主党")
        candidates_before = self.candidate_manager.get_all()
        assert len(candidates_before) == 1
        
        self.candidate_manager.delete(candidate_id)
        candidates_after = self.candidate_manager.get_all()
        assert len(candidates_after) == 0


class TestVoter:
    def setup_method(self):
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        self.temp_db_path = self.temp_db.name
        self.temp_db.close()
        
        with patch('models.DATABASE_PATH', self.temp_db_path):
            self.db = Database()
            self.voter_manager = Voter(self.db)
            self.candidate_manager = Candidate(self.db)
            self.vote_manager = Vote(self.db)
    
    def teardown_method(self):
        self.db.close()
        if os.path.exists(self.temp_db_path):
            os.remove(self.temp_db_path)
    
    def test_generate_salt(self):
        salt1 = self.voter_manager.generate_salt()
        salt2 = self.voter_manager.generate_salt()
        
        assert isinstance(salt1, str)
        assert len(salt1) == 64
        assert salt1 != salt2
    
    def test_hash_password_with_salt(self):
        password = "test123"
        password_hash, salt = self.voter_manager.hash_password(password)
        
        assert isinstance(password_hash, str)
        assert isinstance(salt, str)
        assert len(password_hash) == 64
        assert len(salt) == 64
    
    def test_hash_password_consistency(self):
        password = "test123"
        salt = self.voter_manager.generate_salt()
        
        hash1, _ = self.voter_manager.hash_password(password, salt)
        hash2, _ = self.voter_manager.hash_password(password, salt)
        
        assert hash1 == hash2
    
    def test_verify_password_success(self):
        password = "test123"
        stored_hash, stored_salt = self.voter_manager.hash_password(password)
        
        assert self.voter_manager.verify_password(password, stored_hash, stored_salt) == True
    
    def test_verify_password_failure(self):
        password = "test123"
        wrong_password = "wrongpass"
        stored_hash, stored_salt = self.voter_manager.hash_password(password)
        
        assert self.voter_manager.verify_password(wrong_password, stored_hash, stored_salt) == False
    
    def test_register_voter(self):
        voter_id = self.voter_manager.register(
            username="testuser",
            password="testpass",
            full_name="测试用户",
            id_number="123456789012345678",
            email="test@example.com",
            phone="13800138000"
        )
        assert voter_id is not None
        assert voter_id > 0
        
        voter = self.voter_manager.get_by_id(voter_id)
        assert voter['password_salt'] is not None
        assert len(voter['password_salt']) == 64
    
    def test_register_duplicate_username(self):
        self.voter_manager.register("testuser", "pass1", "用户1")
        result = self.voter_manager.register("testuser", "pass2", "用户2")
        assert result is None
    
    def test_login_success(self):
        self.voter_manager.register("testuser", "testpass", "测试用户")
        voter = self.voter_manager.login("testuser", "testpass")
        assert voter is not None
        assert voter['username'] == "testuser"
    
    def test_login_failure_wrong_password(self):
        self.voter_manager.register("testuser", "correctpass", "测试用户")
        voter = self.voter_manager.login("testuser", "wrongpass")
        assert voter is None
    
    def test_login_failure_nonexistent_user(self):
        voter = self.voter_manager.login("nonexistent", "anypass")
        assert voter is None
    
    def test_verify_voter(self):
        voter_id = self.voter_manager.register("testuser", "testpass", "测试用户")
        voter = self.voter_manager.get_by_id(voter_id)
        assert voter['is_verified'] == 0
        
        self.voter_manager.verify(voter_id)
        voter_verified = self.voter_manager.get_by_id(voter_id)
        assert voter_verified['is_verified'] == 1
    
    def test_has_voted_initial_false(self):
        voter_id = self.voter_manager.register("testuser", "testpass", "测试用户")
        assert self.voter_manager.has_voted(voter_id) == False
    
    def test_get_or_create_vote_record(self):
        voter_id = self.voter_manager.register("testuser", "testpass", "测试用户")
        
        record = self.voter_manager.get_or_create_vote_record(voter_id)
        assert record is not None
        assert record['voter_id'] == voter_id
        assert record['has_voted'] == 0
        assert record['vote_token'] is not None
        
        record2 = self.voter_manager.get_or_create_vote_record(voter_id)
        assert record['id'] == record2['id']
    
    def test_has_voted_after_voting(self):
        voter_id = self.voter_manager.register("testuser", "testpass", "测试用户")
        candidate_id = self.candidate_manager.add("候选人", "党派")
        
        assert self.voter_manager.has_voted(voter_id) == False
        
        self.vote_manager.cast(voter_id, candidate_id, "127.0.0.1", "Test")
        assert self.voter_manager.has_voted(voter_id) == True


class TestVote:
    def setup_method(self):
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        self.temp_db_path = self.temp_db.name
        self.temp_db.close()
        
        with patch('models.DATABASE_PATH', self.temp_db_path):
            self.db = Database()
            self.vote_manager = Vote(self.db)
            self.candidate_manager = Candidate(self.db)
            self.voter_manager = Voter(self.db)
    
    def teardown_method(self):
        self.db.close()
        if os.path.exists(self.temp_db_path):
            os.remove(self.temp_db_path)
    
    def test_generate_anonymous_token(self):
        token1 = self.vote_manager.generate_anonymous_token()
        token2 = self.vote_manager.generate_anonymous_token()
        
        assert isinstance(token1, str)
        assert len(token1) == 64
        assert token1 != token2
    
    def test_generate_vote_hash(self):
        anonymous_token = self.vote_manager.generate_anonymous_token()
        timestamp = datetime.now().isoformat()
        
        hash1 = self.vote_manager.generate_vote_hash(anonymous_token, 1, timestamp)
        hash2 = self.vote_manager.generate_vote_hash(anonymous_token, 1, timestamp)
        
        assert isinstance(hash1, str)
        assert len(hash1) == 64
        assert hash1 != hash2
    
    def test_cast_vote_success(self):
        voter_id = self.voter_manager.register("voter", "pass", "选民")
        candidate_id = self.candidate_manager.add("候选人", "党派")
        
        vote_hash = self.vote_manager.cast(voter_id, candidate_id, "127.0.0.1", "Test")
        assert vote_hash is not None
        assert isinstance(vote_hash, str)
        assert len(vote_hash) == 64
    
    def test_cast_vote_duplicate_prevented(self):
        voter_id = self.voter_manager.register("voter", "pass", "选民")
        candidate_id = self.candidate_manager.add("候选人", "党派")
        
        vote_hash1 = self.vote_manager.cast(voter_id, candidate_id, "127.0.0.1", "Test")
        assert vote_hash1 is not None
        
        vote_hash2 = self.vote_manager.cast(voter_id, candidate_id, "127.0.0.1", "Test")
        assert vote_hash2 is None
    
    def test_get_results(self):
        candidate1_id = self.candidate_manager.add("张三", "民主党")
        candidate2_id = self.candidate_manager.add("李四", "共和党")
        
        voter1_id = self.voter_manager.register("voter1", "pass", "选民1")
        voter2_id = self.voter_manager.register("voter2", "pass", "选民2")
        voter3_id = self.voter_manager.register("voter3", "pass", "选民3")
        
        self.vote_manager.cast(voter1_id, candidate1_id, "127.0.0.1", "Test")
        self.vote_manager.cast(voter2_id, candidate1_id, "127.0.0.2", "Test")
        self.vote_manager.cast(voter3_id, candidate2_id, "127.0.0.3", "Test")
        
        results = self.vote_manager.get_results()
        assert len(results) == 2
        assert results[0]['name'] == "张三"
        assert results[0]['vote_count'] == 2
        assert results[1]['name'] == "李四"
        assert results[1]['vote_count'] == 1
    
    def test_get_total_votes(self):
        assert self.vote_manager.get_total_votes() == 0
        
        candidate_id = self.candidate_manager.add("候选人", "党派")
        voter_id = self.voter_manager.register("voter", "pass", "选民")
        self.vote_manager.cast(voter_id, candidate_id, "127.0.0.1", "Test")
        
        assert self.vote_manager.get_total_votes() == 1
    
    def test_verify_vote_success(self):
        voter_id = self.voter_manager.register("voter", "pass", "选民")
        candidate_id = self.candidate_manager.add("候选人", "党派")
        
        vote_hash = self.vote_manager.cast(voter_id, candidate_id, "127.0.0.1", "Test")
        assert vote_hash is not None
        
        result = self.vote_manager.verify_vote(vote_hash)
        assert result['valid'] == True
        assert result['vote_hash'] == vote_hash
        assert result['candidate_name'] == "候选人"
    
    def test_verify_vote_failure(self):
        invalid_hash = "a" * 64
        result = self.vote_manager.verify_vote(invalid_hash)
        assert result['valid'] == False
        assert '未找到该投票记录' in result['message']
    
    def test_anonymous_voting_separation(self):
        voter_id = self.voter_manager.register("voter", "pass", "选民")
        candidate_id = self.candidate_manager.add("候选人", "党派")
        
        vote_hash = self.vote_manager.cast(voter_id, candidate_id, "127.0.0.1", "Test")
        
        self.db.cursor.execute('SELECT * FROM voter_vote_records WHERE voter_id = ?', (voter_id,))
        vote_record = self.db.cursor.fetchone()
        assert vote_record is not None
        assert vote_record['has_voted'] == 1
        
        self.db.cursor.execute('SELECT * FROM anonymous_votes WHERE vote_hash = ?', (vote_hash,))
        anonymous_vote = self.db.cursor.fetchone()
        assert anonymous_vote is not None
        assert anonymous_vote['candidate_id'] == candidate_id
        
        assert 'voter_id' not in anonymous_vote.keys() or anonymous_vote.get('voter_id') is None


class TestAntiCheat:
    def setup_method(self):
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        self.temp_db_path = self.temp_db.name
        self.temp_db.close()
        
        with patch('models.DATABASE_PATH', self.temp_db_path):
            self.db = Database()
            self.anti_cheat = AntiCheat(self.db)
            self.voter_manager = Voter(self.db)
    
    def teardown_method(self):
        self.db.close()
        if os.path.exists(self.temp_db_path):
            os.remove(self.temp_db_path)
    
    def test_record_action(self):
        voter_id = self.voter_manager.register("testuser", "pass", "用户")
        self.anti_cheat.record_action("192.168.1.1", voter_id, "TEST_ACTION", "测试详情")
        
        self.db.cursor.execute('SELECT * FROM anti_cheat_records')
        records = self.db.cursor.fetchall()
        
        assert len(records) == 1
        assert records[0]['ip_address'] == "192.168.1.1"
        assert records[0]['action'] == "TEST_ACTION"
    
    def test_is_ip_blocked(self):
        assert self.anti_cheat.is_ip_blocked("192.168.1.1") == False
        
        self.anti_cheat.block_ip("192.168.1.1", "测试封禁")
        assert self.anti_cheat.is_ip_blocked("192.168.1.1") == True
    
    def test_check_rate_limit(self):
        from models import Vote, Candidate
        vote_manager = Vote(self.db)
        candidate_manager = Candidate(self.db)
        
        candidate_id = candidate_manager.add("候选人", "党派")
        voter1_id = self.voter_manager.register("voter1", "pass", "选民1")
        voter2_id = self.voter_manager.register("voter2", "pass", "选民2")
        voter3_id = self.voter_manager.register("voter3", "pass", "选民3")
        
        assert self.anti_cheat.check_rate_limit("192.168.1.1", 60, 3) == False
        
        vote_manager.cast(voter1_id, candidate_id, "192.168.1.1", "Test")
        vote_manager.cast(voter2_id, candidate_id, "192.168.1.1", "Test")
        vote_manager.cast(voter3_id, candidate_id, "192.168.1.1", "Test")
        
        assert self.anti_cheat.check_rate_limit("192.168.1.1", 60, 3) == True


class TestAdminLog:
    def setup_method(self):
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        self.temp_db_path = self.temp_db.name
        self.temp_db.close()
        
        with patch('models.DATABASE_PATH', self.temp_db_path):
            self.db = Database()
            self.admin_log = AdminLog(self.db)
    
    def teardown_method(self):
        self.db.close()
        if os.path.exists(self.temp_db_path):
            os.remove(self.temp_db_path)
    
    def test_log_action(self):
        self.admin_log.log("admin", "TEST_ACTION", "测试详情", "127.0.0.1")
        
        logs = self.admin_log.get_all()
        assert len(logs) == 1
        assert logs[0]['admin_username'] == "admin"
        assert logs[0]['action'] == "TEST_ACTION"
    
    def test_get_all_logs(self):
        self.admin_log.log("admin", "ACTION1", "详情1")
        self.admin_log.log("admin", "ACTION2", "详情2")
        
        logs = self.admin_log.get_all()
        assert len(logs) == 2


class TestConfig:
    def test_voting_config(self):
        assert VOTING_CONFIG['election_name'] == '电子投票选举系统'
        assert VOTING_CONFIG['max_votes_per_voter'] == 1
        assert VOTING_CONFIG['voting_open'] == True
        assert VOTING_CONFIG['anonymous_voting'] == True
    
    def test_admin_credentials(self):
        assert ADMIN_CREDENTIALS['username'] == 'admin'
        assert ADMIN_CREDENTIALS['password'] == 'admin123'


if __name__ == '__main__':
    pytest.main([__file__, '-v'])

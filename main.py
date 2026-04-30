import getpass
import sys
from datetime import datetime
from models import Database, Candidate, Voter, Vote, AntiCheat, AdminLog
from config import VOTING_CONFIG, ADMIN_CREDENTIALS

class VotingSystem:
    def __init__(self):
        self.db = Database()
        self.current_voter = None
        self.candidate_manager = Candidate(self.db)
        self.voter_manager = Voter(self.db)
        self.vote_manager = Vote(self.db)
        self.anti_cheat = AntiCheat(self.db)
        self.admin_log = AdminLog(self.db)
    
    def clear_screen(self):
        import os
        os.system('cls' if os.name == 'nt' else 'clear')
    
    def print_header(self, title):
        self.clear_screen()
        print("=" * 60)
        print(f"{title:^60}")
        print("=" * 60)
        print()
    
    def main_menu(self):
        while True:
            self.print_header("电子投票选举系统")
            print("1. 管理员登录")
            print("2. 选民登录")
            print("3. 选民注册")
            print("4. 查看投票结果")
            print("5. 验证我的投票")
            print("6. 退出系统")
            print()
            
            choice = input("请选择操作 (1-6): ")
            
            if choice == '1':
                self.admin_login()
            elif choice == '2':
                self.voter_login()
            elif choice == '3':
                self.voter_registration()
            elif choice == '4':
                self.view_results()
            elif choice == '5':
                self.verify_vote_ui()
            elif choice == '6':
                print("\n感谢使用电子投票选举系统！")
                self.db.close()
                sys.exit(0)
            else:
                print("\n无效选择，请重新输入。")
                input("按回车键继续...")
    
    def verify_vote_ui(self):
        self.print_header("验证投票")
        
        print("请输入您的投票哈希（投票成功后提供的64位字符串）：")
        vote_hash = input("投票哈希: ").strip()
        
        if not vote_hash:
            print("\n请输入有效的投票哈希！")
            input("按回车键继续...")
            return
        
        if len(vote_hash) != 64:
            print("\n投票哈希格式不正确！应为64位十六进制字符串。")
            input("按回车键继续...")
            return
        
        result = self.vote_manager.verify_vote(vote_hash)
        
        print("\n" + "=" * 60)
        if result['valid']:
            print("✅ 投票验证成功！")
            print("=" * 60)
            print(f"\n投票哈希: {result['vote_hash']}")
            print(f"投票对象: {result['candidate_name']}")
            print(f"投票时间: {result['voted_at']}")
            print("\n您的投票已被正确计入统计。")
        else:
            print("❌ 投票验证失败！")
            print("=" * 60)
            print(f"\n错误: {result['message']}")
            print("\n请检查您输入的投票哈希是否正确。")
        
        input("\n按回车键继续...")
    
    def admin_login(self):
        self.print_header("管理员登录")
        
        username = input("用户名: ")
        password = getpass.getpass("密码: ")
        
        if username == ADMIN_CREDENTIALS['username'] and password == ADMIN_CREDENTIALS['password']:
            self.admin_log.log(username, "LOGIN", "管理员成功登录")
            self.admin_menu()
        else:
            self.admin_log.log(username, "LOGIN_FAILED", "管理员登录失败")
            print("\n用户名或密码错误！")
            input("按回车键继续...")
    
    def admin_menu(self):
        while True:
            self.print_header("管理员控制面板")
            print("1. 候选人管理")
            print("2. 选民管理")
            print("3. 查看投票结果")
            print("4. 查看系统日志")
            print("5. 防刷票监控")
            print("6. 生成投票报告")
            print("7. 返回主菜单")
            print()
            
            choice = input("请选择操作 (1-7): ")
            
            if choice == '1':
                self.candidate_management()
            elif choice == '2':
                self.voter_management()
            elif choice == '3':
                self.view_results()
            elif choice == '4':
                self.view_system_logs()
            elif choice == '5':
                self.anti_cheat_monitoring()
            elif choice == '6':
                self.generate_report()
            elif choice == '7':
                break
            else:
                print("\n无效选择，请重新输入。")
                input("按回车键继续...")
    
    def candidate_management(self):
        while True:
            self.print_header("候选人管理")
            
            candidates = self.candidate_manager.get_all()
            if candidates:
                print("现有候选人列表:")
                print("-" * 60)
                for c in candidates:
                    party = f" ({c['party']})" if c['party'] else ""
                    print(f"ID: {c['id']} | 姓名: {c['name']}{party}")
                    if c['description']:
                        print(f"   简介: {c['description']}")
                print("-" * 60)
            else:
                print("暂无候选人。")
            
            print()
            print("1. 添加候选人")
            print("2. 修改候选人")
            print("3. 删除候选人")
            print("4. 返回管理员菜单")
            print()
            
            choice = input("请选择操作 (1-4): ")
            
            if choice == '1':
                self.add_candidate()
            elif choice == '2':
                self.update_candidate()
            elif choice == '3':
                self.delete_candidate()
            elif choice == '4':
                break
            else:
                print("\n无效选择，请重新输入。")
                input("按回车键继续...")
    
    def add_candidate(self):
        self.print_header("添加候选人")
        
        name = input("候选人姓名: ")
        if not name:
            print("姓名不能为空！")
            input("按回车键继续...")
            return
        
        party = input("所属党派(可选): ")
        description = input("候选人简介(可选): ")
        
        candidate_id = self.candidate_manager.add(name, party if party else None, description if description else None)
        
        if candidate_id:
            self.admin_log.log(ADMIN_CREDENTIALS['username'], "ADD_CANDIDATE", f"添加候选人: {name} (ID: {candidate_id})")
            print(f"\n候选人添加成功！ID: {candidate_id}")
        else:
            print("\n添加失败！")
        
        input("按回车键继续...")
    
    def update_candidate(self):
        self.print_header("修改候选人")
        
        candidate_id = input("请输入要修改的候选人ID: ")
        if not candidate_id.isdigit():
            print("无效的ID！")
            input("按回车键继续...")
            return
        
        candidate = self.candidate_manager.get_by_id(int(candidate_id))
        if not candidate:
            print("候选人不存在！")
            input("按回车键继续...")
            return
        
        print(f"\n当前信息:")
        print(f"姓名: {candidate['name']}")
        print(f"党派: {candidate['party'] or '无'}")
        print(f"简介: {candidate['description'] or '无'}")
        
        print("\n(直接按回车键保留原值)")
        name = input("新姓名: ")
        party = input("新党派: ")
        description = input("新简介: ")
        
        self.candidate_manager.update(
            int(candidate_id),
            name if name else None,
            party if party else None,
            description if description else None
        )
        
        self.admin_log.log(ADMIN_CREDENTIALS['username'], "UPDATE_CANDIDATE", f"修改候选人: ID {candidate_id}")
        print("\n候选人信息已更新！")
        input("按回车键继续...")
    
    def delete_candidate(self):
        self.print_header("删除候选人")
        
        candidate_id = input("请输入要删除的候选人ID: ")
        if not candidate_id.isdigit():
            print("无效的ID！")
            input("按回车键继续...")
            return
        
        candidate = self.candidate_manager.get_by_id(int(candidate_id))
        if not candidate:
            print("候选人不存在！")
            input("按回车键继续...")
            return
        
        confirm = input(f"确定要删除候选人 '{candidate['name']}' 吗？(y/n): ")
        if confirm.lower() == 'y':
            self.candidate_manager.delete(int(candidate_id))
            self.admin_log.log(ADMIN_CREDENTIALS['username'], "DELETE_CANDIDATE", f"删除候选人: {candidate['name']} (ID: {candidate_id})")
            print("\n候选人已删除！")
        else:
            print("\n已取消删除。")
        
        input("按回车键继续...")
    
    def voter_management(self):
        while True:
            self.print_header("选民管理")
            print("1. 查看所有选民")
            print("2. 验证选民身份")
            print("3. 查看选民投票状态")
            print("4. 返回管理员菜单")
            print()
            
            choice = input("请选择操作 (1-4): ")
            
            if choice == '1':
                self.view_all_voters()
            elif choice == '2':
                self.verify_voter()
            elif choice == '3':
                self.view_voter_status()
            elif choice == '4':
                break
            else:
                print("\n无效选择，请重新输入。")
                input("按回车键继续...")
    
    def view_all_voters(self):
        self.print_header("选民列表")
        
        self.db.cursor.execute('SELECT * FROM voters ORDER BY id')
        voters = self.db.cursor.fetchall()
        
        if voters:
            print(f"{'ID':<5} {'用户名':<15} {'姓名':<15} {'已验证':<8} {'已投票':<8}")
            print("-" * 60)
            for v in voters:
                has_voted = self.voter_manager.has_voted(v['id'])
                print(f"{v['id']:<5} {v['username']:<15} {v['full_name']:<15} "
                      f"{'是' if v['is_verified'] else '否':<8} {'是' if has_voted else '否':<8}")
        else:
            print("暂无选民。")
        
        input("\n按回车键继续...")
    
    def verify_voter(self):
        self.print_header("验证选民身份")
        
        voter_id = input("请输入选民ID: ")
        if not voter_id.isdigit():
            print("无效的ID！")
            input("按回车键继续...")
            return
        
        voter = self.voter_manager.get_by_id(int(voter_id))
        if not voter:
            print("选民不存在！")
            input("按回车键继续...")
            return
        
        if voter['is_verified']:
            print("该选民已通过验证。")
        else:
            self.voter_manager.verify(int(voter_id))
            self.admin_log.log(ADMIN_CREDENTIALS['username'], "VERIFY_VOTER", f"验证选民: {voter['username']} (ID: {voter_id})")
            print("选民身份已验证！")
        
        input("按回车键继续...")
    
    def view_voter_status(self):
        self.print_header("选民投票状态")
        
        voter_id = input("请输入选民ID: ")
        if not voter_id.isdigit():
            print("无效的ID！")
            input("按回车键继续...")
            return
        
        voter = self.voter_manager.get_by_id(int(voter_id))
        if not voter:
            print("选民不存在！")
            input("按回车键继续...")
            return
        
        has_voted = self.voter_manager.has_voted(voter['id'])
        
        print(f"\n选民信息:")
        print(f"ID: {voter['id']}")
        print(f"用户名: {voter['username']}")
        print(f"姓名: {voter['full_name']}")
        print(f"身份验证: {'已通过' if voter['is_verified'] else '未验证'}")
        print(f"投票状态: {'已投票' if has_voted else '未投票'}")
        
        input("\n按回车键继续...")
    
    def voter_login(self):
        self.print_header("选民登录")
        
        username = input("用户名: ")
        password = getpass.getpass("密码: ")
        
        voter = self.voter_manager.login(username, password)
        
        if voter:
            self.current_voter = voter
            self.admin_log.log(username, "VOTER_LOGIN", "选民成功登录")
            self.voter_menu()
        else:
            self.admin_log.log(username, "VOTER_LOGIN_FAILED", "选民登录失败")
            print("\n用户名或密码错误！")
            input("按回车键继续...")
    
    def voter_registration(self):
        self.print_header("选民注册")
        
        username = input("用户名: ")
        if not username:
            print("用户名不能为空！")
            input("按回车键继续...")
            return
        
        password = getpass.getpass("密码: ")
        if not password:
            print("密码不能为空！")
            input("按回车键继续...")
            return
        
        confirm_password = getpass.getpass("确认密码: ")
        if password != confirm_password:
            print("两次输入的密码不一致！")
            input("按回车键继续...")
            return
        
        full_name = input("真实姓名: ")
        if not full_name:
            print("真实姓名不能为空！")
            input("按回车键继续...")
            return
        
        id_number = input("身份证号(可选): ")
        email = input("电子邮箱(可选): ")
        phone = input("联系电话(可选): ")
        
        voter_id = self.voter_manager.register(
            username, password, full_name,
            id_number if id_number else None,
            email if email else None,
            phone if phone else None
        )
        
        if voter_id:
            self.admin_log.log(username, "VOTER_REGISTER", f"新选民注册: {full_name}")
            print(f"\n注册成功！您的选民ID是: {voter_id}")
            print("请联系管理员验证您的身份后即可投票。")
        else:
            print("\n注册失败！用户名可能已存在。")
        
        input("按回车键继续...")
    
    def voter_menu(self):
        while True:
            self.print_header(f"欢迎, {self.current_voter['full_name']}")
            
            has_voted = self.voter_manager.has_voted(self.current_voter['id'])
            is_verified = self.current_voter['is_verified']
            
            print(f"身份状态: {'已验证' if is_verified else '未验证'}")
            print(f"投票状态: {'已投票' if has_voted else '未投票'}")
            print()
            
            print("1. 进行投票")
            print("2. 查看投票结果")
            print("3. 查看候选人列表")
            print("4. 验证我的投票")
            print("5. 退出登录")
            print()
            
            choice = input("请选择操作 (1-5): ")
            
            if choice == '1':
                if not is_verified:
                    print("\n您的身份尚未验证，请联系管理员进行验证。")
                    input("按回车键继续...")
                elif has_voted:
                    print("\n您已经投过票了，每位选民只能投票一次。")
                    input("按回车键继续...")
                else:
                    self.cast_vote()
            elif choice == '2':
                self.view_results()
            elif choice == '3':
                self.view_candidates()
            elif choice == '4':
                self.verify_vote_ui()
            elif choice == '5':
                self.current_voter = None
                break
            else:
                print("\n无效选择，请重新输入。")
                input("按回车键继续...")
    
    def view_candidates(self):
        self.print_header("候选人列表")
        
        candidates = self.candidate_manager.get_all()
        
        if candidates:
            for c in candidates:
                party = f" ({c['party']})" if c['party'] else ""
                print(f"\n【候选人 {c['id']}】{c['name']}{party}")
                if c['description']:
                    print(f"   简介: {c['description']}")
        else:
            print("暂无候选人。")
        
        input("\n按回车键继续...")
    
    def cast_vote(self):
        self.print_header("进行投票")
        
        if self.anti_cheat.check_rate_limit('127.0.0.1', 
            VOTING_CONFIG['anti_cheating']['rate_limit_window'],
            VOTING_CONFIG['anti_cheating']['vote_rate_limit']):
            print("\n检测到异常投票行为，请稍后再试。")
            self.anti_cheat.record_action('127.0.0.1', self.current_voter['id'], 
                'RATE_LIMIT_VIOLATION', '投票频率超出限制')
            input("按回车键继续...")
            return
        
        candidates = self.candidate_manager.get_all()
        
        if not candidates:
            print("\n暂无候选人，无法投票。")
            input("按回车键继续...")
            return
        
        print("\n候选人列表:")
        print("-" * 60)
        for c in candidates:
            party = f" ({c['party']})" if c['party'] else ""
            print(f"ID: {c['id']} | {c['name']}{party}")
        print("-" * 60)
        
        candidate_id = input("\n请输入您要投票的候选人ID: ")
        
        if not candidate_id.isdigit():
            print("无效的ID！")
            input("按回车键继续...")
            return
        
        candidate = self.candidate_manager.get_by_id(int(candidate_id))
        if not candidate:
            print("候选人不存在！")
            input("按回车键继续...")
            return
        
        confirm = input(f"\n确定要投票给 '{candidate['name']}' 吗？(y/n): ")
        if confirm.lower() != 'y':
            print("\n已取消投票。")
            input("按回车键继续...")
            return
        
        vote_hash = self.vote_manager.cast(
            self.current_voter['id'],
            int(candidate_id),
            '127.0.0.1',
            'Console Application'
        )
        
        if vote_hash:
            self.admin_log.log(self.current_voter['username'], "VOTE_CAST", 
                f"投票给候选人: {candidate['name']} (ID: {candidate_id})")
            print("\n" + "=" * 60)
            print("投票成功！")
            print("=" * 60)
            print(f"\n您的投票凭证 (请妥善保存):")
            print(f"投票哈希: {vote_hash}")
            print("\n* 此哈希可用于验证您的投票是否被计入统计")
            print("* 重要提示：此哈希是您投票的唯一凭证，请妥善保存！")
        else:
            print("\n投票失败！您可能已经投过票了。")
        
        input("按回车键继续...")
    
    def view_results(self):
        self.print_header("投票结果公示")
        
        results = self.vote_manager.get_results()
        total_votes = self.vote_manager.get_total_votes()
        
        if total_votes == 0:
            print("暂无投票数据。")
            input("按回车键继续...")
            return
        
        print(f"\n总投票数: {total_votes}")
        print("\n" + "=" * 60)
        print(f"{'排名':<6} {'候选人':<20} {'党派':<15} {'票数':<10} {'占比':<10}")
        print("=" * 60)
        
        for rank, result in enumerate(results, 1):
            vote_count = result['vote_count']
            percentage = (vote_count / total_votes * 100) if total_votes > 0 else 0
            party = result['party'] or '无'
            print(f"{rank:<6} {result['name']:<20} {party:<15} {vote_count:<10} {percentage:.2f}%")
        
        print("=" * 60)
        
        if results and results[0]['vote_count'] > 0:
            winner = results[0]
            print(f"\n🎉 当前领先: {winner['name']} ({winner['party'] or '无党派'})")
            print(f"   票数: {winner['vote_count']} 票 ({(winner['vote_count']/total_votes*100):.2f}%)")
        
        input("\n按回车键继续...")
    
    def view_system_logs(self):
        self.print_header("系统日志")
        
        logs = self.admin_log.get_all()
        
        if logs:
            print(f"{'时间':<20} {'管理员':<15} {'操作':<20} {'详情'}")
            print("-" * 80)
            for log in logs[:50]:
                details = log['details'] or ''
                print(f"{log['created_at']:<20} {log['admin_username']:<15} {log['action']:<20} {details[:30]}")
        else:
            print("暂无日志记录。")
        
        input("\n按回车键继续...")
    
    def anti_cheat_monitoring(self):
        self.print_header("防刷票监控")
        
        self.db.cursor.execute('''
            SELECT * FROM anti_cheat_records ORDER BY created_at DESC
        ''')
        records = self.db.cursor.fetchall()
        
        if records:
            print(f"{'时间':<20} {'IP地址':<15} {'操作':<20} {'状态'}")
            print("-" * 70)
            for r in records[:50]:
                status = "已封禁" if r['is_blocked'] else "正常"
                print(f"{r['created_at']:<20} {r['ip_address'] or 'N/A':<15} {r['action']:<20} {status}")
        else:
            print("暂无防刷票记录。")
        
        print("\n" + "-" * 70)
        print(f"当前防刷票策略:")
        print(f"  - IP限制: {'启用' if VOTING_CONFIG['anti_cheating']['ip_limit'] else '禁用'}")
        print(f"  - 会话限制: {'启用' if VOTING_CONFIG['anti_cheating']['session_limit'] else '禁用'}")
        print(f"  - 频率限制: {VOTING_CONFIG['anti_cheating']['vote_rate_limit']}次/{VOTING_CONFIG['anti_cheating']['rate_limit_window']}秒")
        
        input("\n按回车键继续...")
    
    def generate_report(self):
        self.print_header("生成投票报告")
        
        results = self.vote_manager.get_results()
        total_votes = self.vote_manager.get_total_votes()
        candidates = self.candidate_manager.get_all()
        
        self.db.cursor.execute('SELECT COUNT(*) FROM voters')
        total_voters = self.db.cursor.fetchone()[0]
        
        self.db.cursor.execute('SELECT COUNT(*) FROM voters WHERE is_verified = 1')
        verified_voters = self.db.cursor.fetchone()[0]
        
        self.db.cursor.execute('SELECT COUNT(*) FROM voters WHERE id IN (SELECT DISTINCT voter_id FROM votes)')
        voted_voters = self.db.cursor.fetchone()[0]
        
        report_content = f"""
============================================================
                    电子投票选举报告
                    {VOTING_CONFIG['election_name']} {VOTING_CONFIG['election_year']}
============================================================

报告生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

一、选举基本信息
------------------------------------------------------------
选举名称: {VOTING_CONFIG['election_name']}
选举年份: {VOTING_CONFIG['election_year']}
候选人总数: {len(candidates)}

二、选民统计
------------------------------------------------------------
注册选民总数: {total_voters}
已验证选民数: {verified_voters}
已投票选民数: {voted_voters}
投票率: {(voted_voters/verified_voters*100) if verified_voters > 0 else 0:.2f}%

三、投票结果
------------------------------------------------------------
总有效票数: {total_votes}

"""
        
        if results:
            report_content += "排名  候选人          党派            票数    占比\n"
            report_content += "-" * 60 + "\n"
            
            for rank, result in enumerate(results, 1):
                vote_count = result['vote_count']
                percentage = (vote_count / total_votes * 100) if total_votes > 0 else 0
                party = result['party'] or '无'
                report_content += f"{rank:<4}  {result['name']:<14}  {party:<14}  {vote_count:<6}  {percentage:.2f}%\n"
            
            winner = results[0]
            report_content += f"""

四、选举结果分析
------------------------------------------------------------
领先候选人: {winner['name']}
所属党派: {winner['party'] or '无党派'}
获得票数: {winner['vote_count']}
得票率: {(winner['vote_count']/total_votes*100):.2f}%

"""
        else:
            report_content += "\n暂无投票数据。\n"
        
        report_content += """
============================================================
                        报告结束
============================================================
"""
        
        report_file = f"voting_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        
        try:
            with open(report_file, 'w', encoding='utf-8') as f:
                f.write(report_content)
            
            self.admin_log.log(ADMIN_CREDENTIALS['username'], "GENERATE_REPORT", f"生成报告: {report_file}")
            print(f"\n报告已生成: {report_file}")
            print("\n报告内容预览:")
            print("=" * 60)
            print(report_content)
        except Exception as e:
            print(f"\n生成报告失败: {e}")
        
        input("按回车键继续...")

def main():
    system = VotingSystem()
    system.main_menu()

if __name__ == "__main__":
    main()

import sqlite3
import os

# 데이터베이스 파일 경로
db_path = "qr_music.db"

# 기존 파일이 있으면 삭제
if os.path.exists(db_path):
    os.remove(db_path)
    print(f"기존 데이터베이스 파일 삭제: {db_path}")

# 새 데이터베이스 생성
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# song_requests 테이블 생성
cursor.execute('''
CREATE TABLE song_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    song_title TEXT NOT NULL,
    artist TEXT,
    requester_name TEXT,
    youtube_url TEXT,
    request_time DATETIME DEFAULT CURRENT_TIMESTAMP,
    status TEXT DEFAULT 'pending',
    play_order INTEGER
)
''')

# admin_settings 테이블 생성
cursor.execute('''
CREATE TABLE admin_settings (
    key TEXT PRIMARY KEY,
    value TEXT,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
)
''')

# 기본 설정 삽입
cursor.execute("INSERT INTO admin_settings (key, value) VALUES ('current_playing_id', '0')")
cursor.execute("INSERT INTO admin_settings (key, value) VALUES ('auto_play_enabled', 'true')")

conn.commit()
conn.close()

print(f"데이터베이스 초기화 완료: {db_path}")
print("테이블 생성: song_requests, admin_settings")

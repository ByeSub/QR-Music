import sqlite3
import os
from datetime import datetime

def create_database(db_path):
    """데이터베이스 및 테이블 생성"""
    # 디렉토리가 없으면 생성
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # 신청곡 테이블
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS song_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            artist TEXT NOT NULL,
            youtube_url TEXT NOT NULL,
            thumbnail_url TEXT,
            requester_name TEXT DEFAULT '익명',
            youtube_video_id TEXT,
            youtube_title TEXT,
            youtube_channel TEXT,
            status TEXT DEFAULT 'pending',  -- pending, playing, completed
            requested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            played_at TIMESTAMP NULL
        )
    ''')
    
    # 기본 재생 목록 테이블
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS default_playlist (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            artist TEXT NOT NULL,
            youtube_video_id TEXT NOT NULL,
            youtube_title TEXT,
            youtube_channel TEXT,
            order_index INTEGER DEFAULT 0,
            is_active BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # 관리자 설정 테이블
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS admin_settings (
            key TEXT PRIMARY KEY,
            value TEXT,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # 시스템 로그 테이블
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS system_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            level TEXT NOT NULL,  -- INFO, WARNING, ERROR
            message TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # 기본 설정 데이터 삽입
    default_settings = [
        ('auto_play_enabled', 'true'),
        ('default_volume', '80'),
        ('subtitle_enabled', 'false'),
        ('autoplay_next', 'false'),
        ('related_videos', 'false')
    ]
    
    cursor.executemany(
        'INSERT OR IGNORE INTO admin_settings (key, value) VALUES (?, ?)', 
        default_settings
    )
    
    # 기본 재생 목록 샘플 데이터 (선택사항)
    sample_playlist = [
        ('Shape of You', 'Ed Sheeran', 'JGwWNGJdvx8', 'Ed Sheeran - Shape of You (Official Video)', 'Ed Sheeran', 1),
        ('Blinding Lights', 'The Weeknd', '4NRXx6U8ABQ', 'The Weeknd - Blinding Lights (Official Video)', 'The Weeknd', 2),
        ('Watermelon Sugar', 'Harry Styles', 'E07s5ZYygMg', 'Harry Styles - Watermelon Sugar (Official Video)', 'Harry Styles', 3)
    ]
    
    cursor.executemany(
        '''INSERT OR IGNORE INTO default_playlist 
           (title, artist, youtube_video_id, youtube_title, youtube_channel, order_index) 
           VALUES (?, ?, ?, ?, ?, ?)''', 
        sample_playlist
    )
    
    conn.commit()
    conn.close()
    
    print(f"데이터베이스가 성공적으로 생성되었습니다: {db_path}")

def get_connection(db_path):
    """데이터베이스 연결 반환"""
    return sqlite3.connect(db_path)

def add_song_request(db_path, title, artist, requester_name=None):
    """신청곡 추가"""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    
    cursor.execute(
        '''INSERT INTO song_requests (title, artist, requester_name) 
           VALUES (?, ?, ?)''',
        (title, artist, requester_name)
    )
    
    request_id = cursor.lastrowid
    conn.commit()
    conn.close()
    
    return request_id

def get_pending_requests(db_path):
    """대기 중인 신청곡 목록 반환"""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    
    cursor.execute(
        '''SELECT id, title, artist, requester_name, youtube_video_id, 
                  youtube_title, created_at 
           FROM song_requests 
           WHERE status = 'pending' 
           ORDER BY created_at ASC'''
    )
    
    results = cursor.fetchall()
    conn.close()
    
    return results

def update_song_status(db_path, song_id, status, youtube_data=None):
    """신청곡 상태 업데이트"""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    
    if youtube_data:
        cursor.execute(
            '''UPDATE song_requests 
               SET status = ?, youtube_video_id = ?, youtube_title = ?, 
                   youtube_channel = ?, played_at = CURRENT_TIMESTAMP
               WHERE id = ?''',
            (status, youtube_data.get('video_id'), youtube_data.get('title'), 
             youtube_data.get('channel'), song_id)
        )
    else:
        cursor.execute(
            'UPDATE song_requests SET status = ? WHERE id = ?',
            (status, song_id)
        )
    
    conn.commit()
    conn.close()

def get_default_playlist(db_path):
    """기본 재생 목록 반환"""
    conn = get_connection(db_path)
    cursor = conn.cursor()
    
    cursor.execute(
        '''SELECT title, artist, youtube_video_id, youtube_title, youtube_channel 
           FROM default_playlist 
           WHERE is_active = 1 
           ORDER BY order_index ASC'''
    )
    
    results = cursor.fetchall()
    conn.close()
    
    return results

if __name__ == "__main__":
    # 테스트용 데이터베이스 생성
    db_path = "database/music_system.db"
    create_database(db_path)

from flask import Flask, render_template, request, jsonify
import os
import sys
import sqlite3
import json
from datetime import datetime

# 상위 디렉토리를 Python 경로에 추가
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.db_manager import create_database

app = Flask(__name__, 
           template_folder='../frontend',
           static_folder='../frontend/static')

# 데이터베이스 초기화
db_path = os.path.join(os.path.dirname(__file__), '..', 'database', 'music_system.db')

@app.route('/')
def index():
    """메인 페이지 - QR 코드 표시"""
    try:
        base_url = request.host_url.rstrip('/')
        qr_url = f"{base_url}/request"
        return render_template('index.html', qr_url=qr_url)
    except Exception as e:
        print(f"메인 페이지 오류: {e}")
        return f"오류가 발생했습니다: {e}", 500

@app.route('/request')
def request_form():
    """곡 신청 폼"""
    try:
        return render_template('request_new.html')
    except Exception as e:
        print(f"신청 폼 오류: {e}")
        return f"오류가 발생했습니다: {e}", 500

@app.route('/api/search-kpop')
def search_kpop_videos():
    """KPOP 뮤직비디오 전용 검색"""
    try:
        query = request.args.get('q', '')
        if not query:
            return jsonify({'error': '검색어를 입력해주세요.'})
        
        # KPOP 대표 아티스트들의 실제 데이터
        sample_kpop_data = [
            # NewJeans
            {
                'video_id': 'Id7gm0jWTrM',
                'title': 'Get Up',
                'artist': 'NewJeans',
                'thumbnail': 'https://img.youtube.com/vi/Id7gm0jWTrM/mqdefault.jpg',
                'youtube_url': 'https://www.youtube.com/watch?v=Id7gm0jWTrM',
                'duration': '3:21'
            },
            {
                'video_id': 'Os_heh8vPfs',
                'title': 'Super Shy',
                'artist': 'NewJeans',
                'thumbnail': 'https://img.youtube.com/vi/Os_heh8vPfs/mqdefault.jpg',
                'youtube_url': 'https://www.youtube.com/watch?v=Os_heh8vPfs',
                'duration': '2:54'
            },
            {
                'video_id': 'Qc1QdLbL0P0',
                'title': 'ETA',
                'artist': 'NewJeans',
                'thumbnail': 'https://img.youtube.com/vi/Qc1QdLbL0P0/mqdefault.jpg',
                'youtube_url': 'https://www.youtube.com/watch?v=Qc1QdLbL0P0',
                'duration': '3:08'
            },
            {
                'video_id': '1kcYdB7v8jY',
                'title': 'Hype Boy',
                'artist': 'NewJeans',
                'thumbnail': 'https://img.youtube.com/vi/1kcYdB7v8jY/mqdefault.jpg',
                'youtube_url': 'https://www.youtube.com/watch?v=1kcYdB7v8jY',
                'duration': '2:59'
            },
            # IVE
            {
                'video_id': 'Y8JFxS1HlDo',
                'title': 'LOVE DIVE',
                'artist': 'IVE',
                'thumbnail': 'https://img.youtube.com/vi/Y8JFxS1HlDo/mqdefault.jpg',
                'youtube_url': 'https://www.youtube.com/watch?v=Y8JFxS1HlDo',
                'duration': '2:58'
            },
            {
                'video_id': 'pyf8cbqyfPs',
                'title': 'I AM',
                'artist': 'IVE',
                'thumbnail': 'https://img.youtube.com/vi/pyf8cbqyfPs/mqdefault.jpg',
                'youtube_url': 'https://www.youtube.com/watch?v=pyf8cbqyfPs',
                'duration': '3:15'
            },
            {
                'video_id': 'je_R3gEtDbw',
                'title': 'After LIKE',
                'artist': 'IVE',
                'thumbnail': 'https://img.youtube.com/vi/je_R3gEtDbw/mqdefault.jpg',
                'youtube_url': 'https://www.youtube.com/watch?v=je_R3gEtDbw',
                'duration': '2:56'
            },
            {
                'video_id': 'WRdcs6Ztk9c',
                'title': 'Kitsch',
                'artist': 'IVE',
                'thumbnail': 'https://img.youtube.com/vi/WRdcs6Ztk9c/mqdefault.jpg',
                'youtube_url': 'https://www.youtube.com/watch?v=WRdcs6Ztk9c',
                'duration': '3:12'
            },
            # (여자)아이들
            {
                'video_id': 'jeGdVOuiVs0',
                'title': 'Queencard',
                'artist': '(G)I-DLE',
                'thumbnail': 'https://img.youtube.com/vi/jeGdVOuiVs0/mqdefault.jpg',
                'youtube_url': 'https://www.youtube.com/watch?v=jeGdVOuiVs0',
                'duration': '2:56'
            },
            {
                'video_id': 'riSakHoLMks',
                'title': 'Tomboy',
                'artist': '(G)I-DLE',
                'thumbnail': 'https://img.youtube.com/vi/riSakHoLMks/mqdefault.jpg',
                'youtube_url': 'https://www.youtube.com/watch?v=riSakHoLMks',
                'duration': '2:54'
            },
            # LE SSERAFIM
            {
                'video_id': 'pyf8cbqyfPs',
                'title': 'UNFORGIVEN',
                'artist': 'LE SSERAFIM',
                'thumbnail': 'https://img.youtube.com/vi/UBURTj20HXI/mqdefault.jpg',
                'youtube_url': 'https://www.youtube.com/watch?v=UBURTj20HXI',
                'duration': '3:05'
            },
            {
                'video_id': 'BbzzzAaFjkA',
                'title': 'ANTIFRAGILE',
                'artist': 'LE SSERAFIM',
                'thumbnail': 'https://img.youtube.com/vi/pyf8cbqyfPs/mqdefault.jpg',
                'youtube_url': 'https://www.youtube.com/watch?v=pyf8cbqyfPs',
                'duration': '3:06'
            },
            # aespa
            {
                'video_id': 'WPdWvnAAurg',
                'title': 'Spicy',
                'artist': 'aespa',
                'thumbnail': 'https://img.youtube.com/vi/WPdWvnAAurg/mqdefault.jpg',
                'youtube_url': 'https://www.youtube.com/watch?v=WPdWvnAAurg',
                'duration': '3:37'
            },
            {
                'video_id': 'ZeerrnuLi5E',
                'title': 'Next Level',
                'artist': 'aespa',
                'thumbnail': 'https://img.youtube.com/vi/4TWR90KJl84/mqdefault.jpg',
                'youtube_url': 'https://www.youtube.com/watch?v=4TWR90KJl84',
                'duration': '3:27'
            },
            # ITZY
            {
                'video_id': 'MIDnN70GES4',
                'title': 'SNEAKERS',
                'artist': 'ITZY',
                'thumbnail': 'https://img.youtube.com/vi/MIDnN70GES4/mqdefault.jpg',
                'youtube_url': 'https://www.youtube.com/watch?v=MIDnN70GES4',
                'duration': '2:58'
            },
            {
                'video_id': 'fE2h3lGlOsk',
                'title': 'WANNABE',
                'artist': 'ITZY',
                'thumbnail': 'https://img.youtube.com/vi/fE2h3lGlOsk/mqdefault.jpg',
                'youtube_url': 'https://www.youtube.com/watch?v=fE2h3lGlOsk',
                'duration': '3:18'
            },
            # BLACKPINK
            {
                'video_id': 'FPsy4RwxtPY',
                'title': 'Shut Down',
                'artist': 'BLACKPINK',
                'thumbnail': 'https://img.youtube.com/vi/POe9SOEKotk/mqdefault.jpg',
                'youtube_url': 'https://www.youtube.com/watch?v=POe9SOEKotk',
                'duration': '2:54'
            },
            {
                'video_id': 'FPsy4RwxtPY',
                'title': 'Pink Venom',
                'artist': 'BLACKPINK',
                'thumbnail': 'https://img.youtube.com/vi/gQlMMD8auMs/mqdefault.jpg',
                'youtube_url': 'https://www.youtube.com/watch?v=gQlMMD8auMs',
                'duration': '3:07'
            },
            # BTS (일부만)
            {
                'video_id': 'WMweEpGlu_U',
                'title': 'Butter',
                'artist': 'BTS',
                'thumbnail': 'https://img.youtube.com/vi/WMweEpGlu_U/mqdefault.jpg',
                'youtube_url': 'https://www.youtube.com/watch?v=WMweEpGlu_U',
                'duration': '2:44'
            },
            {
                'video_id': 'gdZLi9oWNZg',
                'title': 'Dynamite',
                'artist': 'BTS',
                'thumbnail': 'https://img.youtube.com/vi/gdZLi9oWNZg/mqdefault.jpg',
                'youtube_url': 'https://www.youtube.com/watch?v=gdZLi9oWNZg',
                'duration': '3:19'
            }
        ]
        
        # 검색어와 매칭되는 결과 필터링
        query_lower = query.lower()
        filtered_results = []
        
        # 정확한 매칭 우선
        for song in sample_kpop_data:
            if (query_lower in song['title'].lower() or 
                query_lower in song['artist'].lower() or
                any(keyword in query_lower for keyword in [
                    'newjeans', 'new jeans', 'ive', 'aespa', 'itzy', 
                    'blackpink', 'black pink', 'bts', 'lesserafim', 'le sserafim',
                    'gidle', 'g-idle', '아이들', '뉴진스', '아이브', '에스파', 
                    '있지', '블랙핑크', '방탄', '르세라핌'
                ])):
                if song not in filtered_results:  # 중복 제거
                    filtered_results.append(song)
        
        # 부분 매칭도 추가 (더 관대한 검색)
        if len(filtered_results) < 8:
            for song in sample_kpop_data:
                # 각 단어별로 검색
                query_words = query_lower.split()
                for word in query_words:
                    if (len(word) > 1 and 
                        (word in song['title'].lower() or word in song['artist'].lower()) and
                        song not in filtered_results):
                        filtered_results.append(song)
                        break
        
        # 검색 결과가 없으면 인기곡 몇 개 추천
        if not filtered_results:
            # 인기 KPOP 곡들 추천
            filtered_results = sample_kpop_data[:6]  # 상위 6곡 추천
        
        return jsonify({'results': filtered_results[:8]})
        
    except Exception as e:
        print(f"KPOP 검색 오류: {e}")
        return jsonify({'error': f'검색 중 오류가 발생했습니다: {e}'})

@app.route('/api/request-kpop', methods=['POST'])
def submit_kpop_request():
    """KPOP 뮤직비디오 신청 제출"""
    try:
        data = request.get_json()
        
        title = data.get('title', '').strip()
        artist = data.get('artist', '').strip()
        youtube_url = data.get('youtube_url', '').strip()
        thumbnail = data.get('thumbnail', '').strip()
        
        if not all([title, artist, youtube_url]):
            return jsonify({'error': '모든 필수 정보를 입력해주세요.'})
        
        # 데이터베이스에 저장
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO song_requests (
                title, artist, youtube_url, thumbnail_url, 
                requester_name, status, requested_at
            )
            VALUES (?, ?, ?, ?, 'KPOP 신청', 'pending', ?)
        """, (title, artist, youtube_url, thumbnail, datetime.now().isoformat()))
        
        song_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True, 
            'message': f'{title} - {artist} 뮤직비디오가 성공적으로 신청되었습니다!',
            'song_id': song_id
        })
        
    except Exception as e:
        print(f"KPOP 곡 신청 오류: {e}")
        return jsonify({'error': f'곡 신청 중 오류가 발생했습니다: {e}'})

@app.route('/api/songs')
def get_songs():
    """모든 곡 목록 조회"""
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT id, title, artist, youtube_url, requester_name, status, requested_at
            FROM song_requests
            ORDER BY requested_at DESC
        """)
        
        songs = []
        for row in cursor.fetchall():
            songs.append({
                'id': row[0],
                'title': row[1],
                'artist': row[2],
                'youtube_url': row[3],
                'requester_name': row[4],
                'status': row[5],
                'requested_at': row[6]
            })
        
        conn.close()
        return jsonify({'songs': songs})
        
    except Exception as e:
        print(f"곡 목록 조회 오류: {e}")
        return jsonify({'error': f'곡 목록 조회 중 오류가 발생했습니다: {e}'})

@app.route('/api/current-song')
def get_current_song():
    """현재 재생 중인 곡 정보"""
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        cursor.execute("SELECT value FROM admin_settings WHERE key = 'current_playing_id'")
        result = cursor.fetchone()
        
        if result and result[0] and result[0] != 'null':
            cursor.execute("""
                SELECT id, title, artist, youtube_url, requester_name
                FROM song_requests 
                WHERE id = ?
            """, (result[0],))
            
            song_data = cursor.fetchone()
            if song_data:
                current_song = {
                    'id': song_data[0],
                    'title': song_data[1],
                    'artist': song_data[2],
                    'youtube_url': song_data[3],
                    'requester_name': song_data[4]
                }
                conn.close()
                return jsonify({'current_song': current_song})
        
        conn.close()
        return jsonify({'current_song': None})
        
    except Exception as e:
        print(f"현재 곡 조회 오류: {e}")
        return jsonify({'error': f'현재 곡 조회 중 오류가 발생했습니다: {e}'})

@app.route('/success')
def success_page():
    """곡 신청 성공 페이지"""
    try:
        return render_template('success.html')
    except Exception as e:
        print(f"성공 페이지 오류: {e}")
        return f"오류가 발생했습니다: {e}", 500

if __name__ == '__main__':
    # 데이터베이스 초기화
    try:
        create_database(db_path)
        print("데이터베이스 초기화 완료")
    except Exception as e:
        print(f"데이터베이스 초기화 오류: {e}")
    
    print("QR Music System 서버 시작...")
    print("웹 브라우저에서 http://localhost:5555 에 접속하세요")
    
    # 개발 서버 실행
    app.run(
        host='127.0.0.1',
        port=5555,
        debug=False,
        threaded=True
    )

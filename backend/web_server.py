from flask import Flask, render_template, request, jsonify, redirect, url_for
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
        # QR 코드 URL 생성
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

@app.route('/api/search')
def search_music():
    """음악 검색 API"""
    query = request.args.get('q', '')
    if not query:
        return jsonify([])
    
    try:
        # K-POP 데이터베이스에서 검색
        enhanced_query = query.lower()
        results = []
        
        # 간단한 더미 데이터 (실제로는 데이터베이스나 API에서 가져와야 함)
        sample_results = [
            {
                'title': '가시',
                'artist': 'KPOP Artist',
                'url': 'https://www.youtube.com/watch?v=CgCVZdcKcqY',
                'duration': '3:28'
            }
        ]
        
        # 실제 YouTube API 구현 예시 (API 키가 있을 때 사용)
        """
        import requests
        
        YOUTUBE_API_KEY = 'YOUR_API_KEY_HERE'
        
        youtube_params = {
            'part': 'snippet',
            'q': enhanced_query,
            'type': 'video',
            'maxResults': 10,
            'order': 'relevance',
            'videoCategoryId': '10',  # Music category
            'key': YOUTUBE_API_KEY
        }
        
        youtube_response = requests.get(
            'https://www.googleapis.com/youtube/v3/search',
            params=youtube_params
        )
        
        if youtube_response.status_code == 200:
            youtube_data = youtube_response.json()
            
            filtered_results = []
            for item in youtube_data.get('items', []):
                title = item['snippet']['title'].lower()
                channel = item['snippet']['channelTitle'].lower()
                
                # 공식 뮤직비디오 필터링
                is_official = any(keyword.lower() in title for keyword in kpop_keywords)
                is_excluded = any(keyword.lower() in title for keyword in exclude_keywords)
                
                # KPOP 채널 확인
                kpop_channels = [
                    'hybe', 'sm town', 'jyp', 'yg', 'cube', 'fnc', 'rbw',
                    '1theK', 'stone music', 'genie music', 'kakao'
                ]
                is_kpop_channel = any(ch in channel for ch in kpop_channels)
                
                if is_official and not is_excluded and is_kpop_channel:
                    video_data = {
                        'title': item['snippet']['title'],
                        'channelTitle': item['snippet']['channelTitle'],
                        'thumbnail': item['snippet']['thumbnails']['medium']['url'],
                        'url': f"https://www.youtube.com/watch?v={item['id']['videoId']}",
                        'videoId': item['id']['videoId']
                    }
                    filtered_results.append(video_data)
            
            return jsonify({'results': filtered_results[:5]})  # 최대 5개 결과
        """
        
        return jsonify({'results': sample_results})
        
    except Exception as e:
        print(f"KPOP 검색 오류: {e}")
        return jsonify({'error': f'검색 중 오류가 발생했습니다: {e}'})

@app.route('/api/search-kpop')
def search_kpop_music():
    """KPOP 뮤직비디오 전용 검색"""
    try:
        query = request.args.get('q', '')
        if not query:
            return jsonify({'error': '검색어를 입력해주세요.'})
        
        # KPOP 아티스트 및 공식 뮤직비디오 필터링 키워드
        kpop_keywords = [
            'official', 'MV', 'Music Video', 'official music video',
            'official mv', 'official video'
        ]
        
        # KPOP 대표 아티스트들의 샘플 데이터
        sample_kpop_data = [
            {
                'video_id': 'Id7gm0jWTrM',
                'title': 'Get Up',
                'artist': 'NewJeans',
                'thumbnail': 'https://img.youtube.com/vi/Id7gm0jWTrM/mqdefault.jpg',
                'youtube_url': 'https://www.youtube.com/watch?v=Id7gm0jWTrM',
                'duration': '3:21'
            },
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
                'video_id': 'Os_heh8vPfs',
                'title': 'Super Shy',
                'artist': 'NewJeans',
                'thumbnail': 'https://img.youtube.com/vi/Os_heh8vPfs/mqdefault.jpg',
                'youtube_url': 'https://www.youtube.com/watch?v=Os_heh8vPfs',
                'duration': '2:54'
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
            {
                'video_id': 'WRdcs6Ztk9c',
                'title': 'Kitsch',
                'artist': 'IVE',
                'thumbnail': 'https://img.youtube.com/vi/WRdcs6Ztk9c/mqdefault.jpg',
                'youtube_url': 'https://www.youtube.com/watch?v=WRdcs6Ztk9c',
                'duration': '3:12'
            }
        ]
        
        # 검색어와 매칭되는 결과 필터링
        query_lower = query.lower()
        filtered_results = []
        
        for song in sample_kpop_data:
            if (query_lower in song['title'].lower() or 
                query_lower in song['artist'].lower() or
                any(keyword in query_lower for keyword in ['newjeans', 'ive', 'new jeans'])):
                filtered_results.append(song)
        
        # 검색어가 포함된 추가 결과 생성
        if not filtered_results:
            # 검색어를 기반으로 가상의 KPOP 결과 생성
            filtered_results = [
                {
                    'video_id': f'sample_{hash(query) % 1000}',
                    'title': f'{query}',
                    'artist': 'KPOP Artist',
                    'thumbnail': 'https://img.youtube.com/vi/dQw4w9WgXcQ/mqdefault.jpg',
                    'youtube_url': 'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
                    'duration': '3:30'
                }
            ]
        
        return jsonify({'results': filtered_results[:8]})  # 최대 8개 결과
        
    except Exception as e:
        print(f"KPOP 검색 오류: {e}")
        return jsonify({'error': f'검색 중 오류가 발생했습니다: {e}'})

@app.route('/api/request', methods=['POST'])
def submit_request():
    """곡 신청 제출"""
    try:
        data = request.get_json()
        
        title = data.get('title', '').strip()
        artist = data.get('artist', '').strip()
        youtube_url = data.get('youtube_url', '').strip()
        thumbnail = data.get('thumbnail', '').strip()
        
        if not all([title, artist, youtube_url]):
            return jsonify({'error': '모든 필수 정보를 입력해주세요.'})
        
        # YouTube URL 유효성 검사
        if 'youtube.com/watch?v=' not in youtube_url and 'youtu.be/' not in youtube_url:
            return jsonify({'error': '올바른 YouTube URL을 입력해주세요.'})
        
        # 데이터베이스에 저장
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO song_requests (title, artist, youtube_url, thumbnail_url, status, requested_at)
            VALUES (?, ?, ?, ?, 'pending', ?)
        """, (title, artist, youtube_url, thumbnail, datetime.now().isoformat()))
        
        song_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True, 
            'message': '곡이 성공적으로 신청되었습니다!',
            'song_id': song_id
        })
        
    except Exception as e:
        print(f"곡 신청 오류: {e}")
        return jsonify({'error': f'곡 신청 중 오류가 발생했습니다: {e}'})

@app.route('/api/request-kpop', methods=['POST'])
def submit_kpop_request():
    """KPOP 뮤직비디오 신청 제출"""
    try:
        data = request.get_json()
        
        title = data.get('title', '').strip()
        artist = data.get('artist', '').strip()
        youtube_url = data.get('youtube_url', '').strip()
        youtube_video_id = data.get('youtube_video_id', '').strip()
        thumbnail = data.get('thumbnail', '').strip()
        
        if not all([title, artist, youtube_url]):
            return jsonify({'error': '모든 필수 정보를 입력해주세요.'})
        
        # YouTube URL 유효성 검사
        if 'youtube.com/watch?v=' not in youtube_url and 'youtu.be/' not in youtube_url:
            return jsonify({'error': '올바른 YouTube URL을 입력해주세요.'})
        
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
    """모든 곡 목록 조회 (관리자용)"""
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
        
        # 현재 재생 중인 곡 ID 가져오기
        cursor.execute("SELECT value FROM admin_settings WHERE key = 'current_playing_id'")
        result = cursor.fetchone()
        
        if result and result[0] and result[0] != 'null':
            # 곡 정보 가져오기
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

@app.route('/api/set-current-song', methods=['POST'])
def set_current_song():
    """현재 재생곡 설정 (관리자용)"""
    try:
        data = request.get_json()
        song_id = data.get('song_id')
        
        if not song_id:
            return jsonify({'error': '곡 ID가 필요합니다.'})
        
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # 현재 재생곡 설정
        cursor.execute("""
            INSERT OR REPLACE INTO admin_settings (key, value)
            VALUES ('current_playing_id', ?)
        """, (str(song_id),))
        
        # 곡 상태 업데이트
        cursor.execute("""
            UPDATE song_requests 
            SET status = 'playing'
            WHERE id = ?
        """, (song_id,))
        
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': '현재 재생곡이 설정되었습니다.'})
        
    except Exception as e:
        print(f"현재 재생곡 설정 오류: {e}")
        return jsonify({'error': f'현재 재생곡 설정 중 오류가 발생했습니다: {e}'})

@app.route('/success')
def success_page():
    """곡 신청 성공 페이지"""
    try:
        return render_template('success.html')
    except Exception as e:
        print(f"성공 페이지 오류: {e}")
        return f"오류가 발생했습니다: {e}", 500

if __name__ == '__main__':
    import logging
    import sys
    
    # Flask 로깅 설정 - 경고 메시지 숨기기
    logging.getLogger('werkzeug').setLevel(logging.ERROR)
    
    # 데이터베이스 초기화
    try:
        create_database(db_path)
        print("데이터베이스 초기화 완료")
    except Exception as e:
        print(f"데이터베이스 초기화 오류: {e}")
    
    print("━" * 60)
    print("🎵 QR Music System 서버가 시작되었습니다!")
    print(f"📱 웹 인터페이스: http://localhost:5555")
    print(f"🖥️  관리자 제어판: desktop_app/main_control.py 실행")
    print("━" * 60)
    print("서버 종료: Ctrl+C")
    print()
    
    # 개발 서버 실행 (경고 메시지 숨김)
    app.run(
        host='127.0.0.1',  # 로컬호스트만 허용
        port=5555,
        debug=False,  # 디버그 모드 비활성화
        threaded=True,
        use_reloader=False  # 재로더 비활성화로 경고 줄이기
    )

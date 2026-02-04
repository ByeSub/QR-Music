from flask import Flask, request, jsonify, render_template, send_from_directory
from flask_cors import CORS
from flask_socketio import SocketIO, emit
import json
import os
import sys
import time

# 상위 디렉토리를 Python 경로에 추가
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.db_manager import (
    create_database, add_song_request, get_pending_requests,
    update_song_status, get_default_playlist, get_connection
)
from backend.youtube_api import YouTubeAPI

# Flask 앱 및 SocketIO 초기화
app = Flask(__name__, 
            template_folder='../frontend',
            static_folder='../frontend/static')
CORS(app)

# SocketIO 설정
socketio = SocketIO(app, cors_allowed_origins="*")

# 설정 로드
def load_config():
    config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'config', 'config.json')
    with open(config_path, 'r', encoding='utf-8') as f:
        return json.load(f)

config = load_config()

# YouTube API 초기화
youtube_api = YouTubeAPI(config['youtube']['api_key'])

# 데이터베이스 초기화
db_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), config['database']['path'])
create_database(db_path)

# 전역 변수
connected_clients = {}
current_playing_song = None

@app.route('/')
def index():
    """메인 신청 페이지"""
    return render_template('index.html')

@app.route('/admin')
def admin():
    """관리자 페이지"""
    return render_template('admin.html')

@app.route('/api/request_song', methods=['POST'])
def request_song():
    """노래 신청 API"""
    try:
        data = request.json
        
        title = data.get('title', '').strip()
        artist = data.get('artist', '').strip()
        requester_name = data.get('requester_name', '').strip()
        
        if not title or not artist:
            return jsonify({'success': False, 'message': '제목과 가수를 모두 입력해주세요.'}), 400
        
        # 데이터베이스에 신청곡 추가
        song_id = add_song_request(db_path, title, artist, requester_name)
        
        # YouTube에서 비디오 검색
        video_info = youtube_api.find_official_music_video(title, artist)
        
        if not video_info:
            # 공식 뮤직비디오를 찾지 못한 경우 대안 검색
            video_info = youtube_api.get_best_alternative(title, artist)
        
        if video_info:
            # 유튜브 정보로 데이터베이스 업데이트
            youtube_data = {
                'video_id': video_info['video_id'],
                'title': video_info['title'],
                'channel': video_info['channel_title']
            }
            update_song_status(db_path, song_id, 'pending', youtube_data)
        
        # 연결된 데스크톱 클라이언트에 새 신청곡 알림
        socketio.emit('new_song_request', {
            'id': song_id,
            'title': title,
            'artist': artist,
            'requester_name': requester_name,
            'youtube_info': video_info
        })
        
        return jsonify({
            'success': True, 
            'message': '신청이 완료되었습니다!',
            'song_id': song_id
        })
        
    except Exception as e:
        print(f"노래 신청 처리 중 오류: {e}")
        return jsonify({'success': False, 'message': '서버 오류가 발생했습니다.'}), 500

@app.route('/api/queue', methods=['GET'])
def get_queue():
    """현재 대기열 조회"""
    try:
        pending_songs = get_pending_requests(db_path)
        
        queue = []
        for song in pending_songs:
            queue.append({
                'id': song[0],
                'title': song[1],
                'artist': song[2],
                'requester_name': song[3],
                'youtube_video_id': song[4],
                'youtube_title': song[5],
                'created_at': song[6]
            })
        
        return jsonify({'success': True, 'queue': queue})
        
    except Exception as e:
        print(f"대기열 조회 중 오류: {e}")
        return jsonify({'success': False, 'message': '서버 오류가 발생했습니다.'}), 500

@app.route('/api/admin/login', methods=['POST'])
def admin_login():
    """관리자 로그인"""
    try:
        data = request.json
        username = data.get('username')
        password = data.get('password')
        
        if username == config['admin']['username'] and password == config['admin']['password']:
            return jsonify({'success': True, 'message': '로그인 성공'})
        else:
            return jsonify({'success': False, 'message': '잘못된 인증 정보'}), 401
            
    except Exception as e:
        print(f"관리자 로그인 중 오류: {e}")
        return jsonify({'success': False, 'message': '서버 오류가 발생했습니다.'}), 500

@app.route('/api/admin/control', methods=['POST'])
def admin_control():
    """관리자 제어 (텍스트, 이미지, 그리기 등)"""
    try:
        data = request.json
        control_type = data.get('type')  # text, image, drawing, clear
        
        # 연결된 데스크톱 클라이언트에 제어 명령 전송
        socketio.emit('admin_control', data)
        
        return jsonify({'success': True, 'message': '제어 명령이 전송되었습니다.'})
        
    except Exception as e:
        print(f"관리자 제어 중 오류: {e}")
        return jsonify({'success': False, 'message': '서버 오류가 발생했습니다.'}), 500

@app.route('/api/default_playlist', methods=['GET'])
def get_default_playlist_api():
    """기본 재생 목록 조회"""
    try:
        playlist = get_default_playlist(db_path)
        
        playlist_data = []
        for song in playlist:
            playlist_data.append({
                'title': song[0],
                'artist': song[1],
                'youtube_video_id': song[2],
                'youtube_title': song[3],
                'youtube_channel': song[4]
            })
        
        return jsonify({'success': True, 'playlist': playlist_data})
        
    except Exception as e:
        print(f"기본 재생 목록 조회 중 오류: {e}")
        return jsonify({'success': False, 'message': '서버 오류가 발생했습니다.'}), 500

# SocketIO 이벤트 핸들러
@socketio.on('connect')
def handle_connect():
    """클라이언트 연결"""
    print(f'클라이언트 연결: {request.sid}')
    connected_clients[request.sid] = {
        'connected_at': time.time(),
        'user_agent': request.headers.get('User-Agent', '')
    }
    
    # 현재 대기열 정보 전송
    pending_songs = get_pending_requests(db_path)
    emit('queue_update', {'queue': pending_songs})

@socketio.on('disconnect')
def handle_disconnect():
    """클라이언트 연결 해제"""
    print(f'클라이언트 연결 해제: {request.sid}')
    if request.sid in connected_clients:
        del connected_clients[request.sid]

@socketio.on('play_next_song')
def handle_play_next_song(data):
    """다음 곡 재생 요청"""
    global current_playing_song
    
    try:
        # 현재 재생 중인 곡을 완료로 표시
        if current_playing_song:
            update_song_status(db_path, current_playing_song['id'], 'played')
        
        # 다음 곡 가져오기
        pending_songs = get_pending_requests(db_path)
        
        if pending_songs:
            # 첫 번째 대기 곡을 재생으로 설정
            next_song = pending_songs[0]
            update_song_status(db_path, next_song[0], 'playing')
            
            song_data = {
                'id': next_song[0],
                'title': next_song[1],
                'artist': next_song[2],
                'requester_name': next_song[3],
                'youtube_video_id': next_song[4],
                'youtube_title': next_song[5]
            }
            
            current_playing_song = song_data
            
            # 모든 클라이언트에 재생 정보 전송
            socketio.emit('play_song', song_data)
            
        else:
            # 대기 곡이 없으면 기본 재생 목록에서 재생
            playlist = get_default_playlist(db_path)
            if playlist:
                # 랜덤하게 선택하거나 순서대로 재생
                import random
                default_song = random.choice(playlist)
                
                song_data = {
                    'id': 'default',
                    'title': default_song[0],
                    'artist': default_song[1],
                    'youtube_video_id': default_song[2],
                    'youtube_title': default_song[3],
                    'requester_name': 'System'
                }
                
                socketio.emit('play_song', song_data)
        
    except Exception as e:
        print(f"다음 곡 재생 중 오류: {e}")

@socketio.on('song_ended')  
def handle_song_ended(data):
    """곡 재생 완료 알림"""
    try:
        # 자동으로 다음 곡 재생
        handle_play_next_song({})
        
    except Exception as e:
        print(f"곡 종료 처리 중 오류: {e}")

@socketio.on('get_queue_update')
def handle_get_queue_update(data):
    """대기열 업데이트 요청"""
    try:
        pending_songs = get_pending_requests(db_path)
        emit('queue_update', {'queue': pending_songs})
        
    except Exception as e:
        print(f"대기열 업데이트 중 오류: {e}")

if __name__ == '__main__':
    print("QR 기반 유튜브 뮤직비디오 신청 시스템 서버를 시작합니다...")
    print(f"웹 페이지: http://localhost:{config['server']['port']}")
    print(f"관리자 페이지: http://localhost:{config['server']['port']}/admin")
    
    socketio.run(
        app,
        host=config['server']['host'], 
        port=config['server']['port'], 
        debug=config['server']['debug']
    )

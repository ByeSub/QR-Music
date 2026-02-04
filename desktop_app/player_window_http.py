import sys
import os
import sqlite3
import json
import threading
import http.server
import socketserver
from urllib.parse import quote, unquote
from PyQt6.QtWidgets import QMainWindow, QWidget, QVBoxLayout, QApplication
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWebEngineCore import QWebEngineSettings
from PyQt6.QtCore import QThread, pyqtSignal, QTimer, pyqtSlot, Qt, QUrl
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QFont, QPaintEvent

class VideoFileHandler(http.server.SimpleHTTPRequestHandler):
    """비디오 파일을 서비스하는 HTTP 핸들러"""
    
    def __init__(self, *args, downloads_path=None, **kwargs):
        self.downloads_path = downloads_path or r"D:\From\downloads"
        super().__init__(*args, **kwargs)
    
    def do_GET(self):
        """GET 요청 처리"""
        path = unquote(self.path)
        
        if path.startswith('/video/'):
            # 비디오 파일 요청
            filename = path[7:]  # /video/ 제거
            file_path = os.path.join(self.downloads_path, filename)
            
            if os.path.exists(file_path):
                self.send_response(200)
                self.send_header('Content-Type', 'video/mp4')
                self.send_header('Accept-Ranges', 'bytes')
                self.end_headers()
                
                with open(file_path, 'rb') as f:
                    self.wfile.write(f.read())
            else:
                self.send_error(404, f"File not found: {filename}")
        else:
            # 기본 처리
            super().do_GET()

class VideoServer(QThread):
    """비디오 파일을 서비스하는 로컬 HTTP 서버"""
    
    def __init__(self, port=8765):
        super().__init__()
        self.port = port
        self.server = None
        self.downloads_path = r"D:\From\downloads"
        
    def run(self):
        """서버 실행"""
        try:
            def handler(*args, **kwargs):
                return VideoFileHandler(*args, downloads_path=self.downloads_path, **kwargs)
            
            with socketserver.TCPServer(("", self.port), handler) as httpd:
                self.server = httpd
                print(f"비디오 서버 시작: http://localhost:{self.port}")
                httpd.serve_forever()
        except Exception as e:
            print(f"비디오 서버 오류: {e}")
    
    def stop_server(self):
        """서버 중지"""
        if self.server:
            self.server.shutdown()
            self.server = None

class TextOverlayWidget(QWidget):
    """비디오 위에 텍스트를 표시하는 오버레이 위젯"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setStyleSheet("background: transparent;")
        
        self.text_content = ""
        self.text_font = QFont("Arial", 24, QFont.Weight.Bold)
        self.text_color = QColor("#FFFFFF")
        self.text_bg_color = QColor("#000000B4")
        self.text_x_offset = 50
        self.text_y_offset = 90
        
    def update_text(self, text):
        """표시할 텍스트 업데이트"""
        self.text_content = text
        self.update()
    
    def paintEvent(self, event: QPaintEvent):
        """텍스트를 화면에 그리기"""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        if not self.text_content:
            return
            
        painter.setFont(self.text_font)
        metrics = painter.fontMetrics()
        text_width = metrics.horizontalAdvance(self.text_content)
        text_height = metrics.height()
        
        widget_width = self.width()
        widget_height = self.height()
        
        x = int((widget_width * self.text_x_offset / 100) - (text_width / 2))
        y = int(widget_height * self.text_y_offset / 100)
        
        x = max(10, min(x, widget_width - text_width - 10))
        y = max(text_height, min(y, widget_height - 10))
        
        padding = 8
        bg_rect = metrics.boundingRect(self.text_content)
        bg_rect.adjust(-padding, -padding, padding, padding)
        bg_rect.moveTo(x - padding, y - text_height - padding)
        
        painter.fillRect(bg_rect, QBrush(self.text_bg_color))
        painter.setPen(QPen(self.text_color, 1))
        painter.drawText(x, y, self.text_content)

class DatabaseMonitor(QThread):
    """데이터베이스 변경사항을 모니터링하는 스레드"""
    
    current_song_changed = pyqtSignal(dict)
    no_songs_available = pyqtSignal()
    
    def __init__(self):
        super().__init__()
        self.running = True
        self.last_song_id = None
        
    def run(self):
        """데이터베이스를 주기적으로 확인"""
        while self.running:
            try:
                db_path = os.path.join(os.path.dirname(__file__), '..', 'database', 'music_system.db')
                if os.path.exists(db_path):
                    conn = sqlite3.connect(db_path)
                    cursor = conn.cursor()
                    
                    cursor.execute("SELECT value FROM admin_settings WHERE key = 'current_playing_id'")
                    result = cursor.fetchone()
                    
                    if result and result[0] != str(self.last_song_id):
                        self.last_song_id = result[0]
                        
                        if result[0] and result[0] != 'null' and result[0] != '':
                            cursor.execute("""
                                SELECT title, artist, youtube_url 
                                FROM song_requests 
                                WHERE id = ?
                            """, (result[0],))
                            song_data = cursor.fetchone()
                            
                            if song_data:
                                song_info = {
                                    'id': result[0],
                                    'title': song_data[0],
                                    'artist': song_data[1],
                                    'youtube_url': song_data[2]
                                }
                                self.current_song_changed.emit(song_info)
                        else:
                            self.no_songs_available.emit()
                    
                    conn.close()
                    
            except Exception as e:
                print(f"데이터베이스 모니터링 오류: {e}")
                
            self.msleep(1000)
    
    def stop(self):
        self.running = False

class MusicPlayerWindow(QMainWindow):
    """음악 비디오 재생 전용 창"""
    
    def __init__(self):
        super().__init__()
        self.current_song = None
        self.latest_music_list = []
        self.current_latest_index = 0
        self.is_playing_latest_music = False
        
        # 로컬 비디오 서버 시작
        self.video_server = VideoServer(8765)
        self.video_server.start()
        
        self.load_latest_music_list()
        self.setup_ui()
        self.setup_database_monitor()
        
    def setup_ui(self):
        """UI 초기화"""
        self.setWindowTitle("QR Music Player - 출력창")
        self.setGeometry(100, 100, 1280, 720)
        
        # 중앙 위젯
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # 웹 엔진 뷰
        self.web_view = QWebEngineView()
        
        # WebEngine 설정 - 로컬 콘텐츠 접근 허용
        settings = self.web_view.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.AllowRunningInsecureContent, True)
        
        layout.addWidget(self.web_view)
        
        # 초기 페이지 로드
        initial_html = """
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body { 
                    margin: 0; 
                    padding: 0; 
                    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                    display: flex;
                    justify-content: center;
                    align-items: center;
                    height: 100vh;
                    font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                    color: white;
                    text-align: center;
                }
                .waiting-message {
                    font-size: 2em;
                    text-shadow: 2px 2px 4px rgba(0,0,0,0.5);
                }
                .logo {
                    font-size: 4em;
                    margin-bottom: 20px;
                    text-shadow: 3px 3px 6px rgba(0,0,0,0.7);
                }
                .sub-message {
                    font-size: 1.2em;
                    margin-top: 15px;
                    opacity: 0.8;
                }
            </style>
        </head>
        <body>
            <div>
                <div class="logo">🎵</div>
                <div class="waiting-message">음악 요청을 기다리는 중...</div>
                <div class="sub-message">곧 최신 인기 뮤직비디오가 재생됩니다</div>
            </div>
        </body>
        </html>
        """
        self.web_view.setHtml(initial_html)
        
        # 텍스트 오버레이
        self.text_overlay = TextOverlayWidget(self)
        self.text_overlay.hide()
        
        # 스타일 시트 적용
        self.setStyleSheet("QMainWindow { background-color: #000000; }")
        
        # 자동 재생 타이머 설정
        self.auto_play_timer = QTimer()
        self.auto_play_timer.timeout.connect(self.start_latest_music_playback)
        self.auto_play_timer.setSingleShot(True)
        self.auto_play_timer.start(5000)  # 5초 후 시작
        
    def load_latest_music_list(self):
        """최신음악 목록을 로드"""
        try:
            config_path = os.path.join(os.path.dirname(__file__), '..', 'config', 'latest_music.json')
            if os.path.exists(config_path):
                with open(config_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.latest_music_list = data.get('latest_music', [])
                    # 로컬에 저장된 음악만 필터링
                    self.latest_music_list = [
                        music for music in self.latest_music_list 
                        if music.get('status') == '로컬 저장됨' and 
                           music.get('local_path') and 
                           os.path.exists(music.get('local_path'))
                    ]
                    print(f"최신음악 목록 로드: {len(self.latest_music_list)}개")
        except Exception as e:
            print(f"최신음악 목록 로드 오류: {e}")
            self.latest_music_list = []
    
    def setup_database_monitor(self):
        """데이터베이스 모니터링 설정"""
        self.db_monitor = DatabaseMonitor()
        self.db_monitor.current_song_changed.connect(self.on_song_changed)
        self.db_monitor.no_songs_available.connect(self.on_no_songs_available)
        self.db_monitor.start()
    
    @pyqtSlot()
    def on_no_songs_available(self):
        """신청된 곡이 없을 때"""
        self.current_song = None
        if not self.is_playing_latest_music:
            self.start_latest_music_playback()
    
    @pyqtSlot(dict)
    def on_song_changed(self, song_info):
        """신청곡 재생"""
        self.current_song = song_info
        self.is_playing_latest_music = False
        
        self.load_youtube_video(song_info['youtube_url'])
        
        # 오버레이 텍스트 업데이트
        overlay_text = f"🎤 신청곡: {song_info['title']} - {song_info['artist']}"
        self.text_overlay.update_text(overlay_text)
        self.text_overlay.show()
    
    def start_latest_music_playback(self):
        """최신음악 자동 재생 시작"""
        if not self.current_song and self.latest_music_list:
            print("신청된 음악이 없어서 최신음악 재생을 시작합니다.")
            self.is_playing_latest_music = True
            self.play_next_latest_music()
    
    def play_next_latest_music(self):
        """다음 최신음악 재생"""
        if self.current_song or not self.latest_music_list:
            return
            
        if self.current_latest_index >= len(self.latest_music_list):
            self.current_latest_index = 0
        
        music = self.latest_music_list[self.current_latest_index]
        local_path = music.get('local_path')
        
        if local_path and os.path.exists(local_path):
            print(f"최신음악 재생: {music['title']} - {music['artist']}")
            self.load_local_video(local_path)
            
            # 텍스트 오버레이 업데이트
            overlay_text = f"🎵 최신 인기곡: {music['title']} - {music['artist']}"
            self.text_overlay.update_text(overlay_text)
            self.text_overlay.show()
            
            self.current_latest_index += 1
            
            # 다음 곡 재생 타이머
            duration = music.get('duration', 180) * 1000
            QTimer.singleShot(duration, self.play_next_latest_music)
        else:
            self.current_latest_index += 1
            QTimer.singleShot(1000, self.play_next_latest_music)
    
    def load_local_video(self, video_path):
        """로컬 비디오 파일 재생"""
        try:
            print(f"로컬 비디오 재생 시도: {video_path}")
            
            if not os.path.exists(video_path):
                print(f"파일이 존재하지 않습니다: {video_path}")
                return
            
            # 파일명만 추출
            filename = os.path.basename(video_path)
            
            # 로컬 서버 URL 생성
            server_url = f"http://localhost:8765/video/{quote(filename)}"
            
            print(f"서버 URL: {server_url}")
            
            html_content = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="UTF-8">
                <style>
                    body {{ 
                        margin: 0; 
                        padding: 0; 
                        background: black; 
                        display: flex;
                        justify-content: center;
                        align-items: center;
                        height: 100vh;
                        overflow: hidden;
                    }}
                    video {{ 
                        width: 100vw;
                        height: 100vh;
                        object-fit: contain;
                    }}
                </style>
            </head>
            <body>
                <video controls autoplay muted loop>
                    <source src="{server_url}" type="video/mp4">
                    <p style="color: white;">비디오를 재생할 수 없습니다: {filename}</p>
                </video>
                <script>
                    const video = document.querySelector('video');
                    video.volume = 1.0;  // 볼륨 설정
                    video.play().catch(e => {{
                        console.log('재생 실패:', e);
                        video.muted = false;
                        video.play();
                    }});
                </script>
            </body>
            </html>
            """
            
            self.web_view.setHtml(html_content)
            print(f"비디오 로드 완료: {filename}")
            
        except Exception as e:
            print(f"로컬 비디오 로드 오류: {e}")
    
    def load_youtube_video(self, youtube_url):
        """YouTube 비디오 로드"""
        try:
            video_id = self.extract_video_id(youtube_url)
                
            if video_id:
                print(f"YouTube 비디오 재생: {video_id}")
                html_content = f"""
                <!DOCTYPE html>
                <html>
                <head>
                    <style>
                        body {{ margin: 0; padding: 0; background: black; overflow: hidden; }}
                        #player {{ width: 100vw; height: 100vh; }}
                    </style>
                </head>
                <body>
                    <div id="player"></div>
                    <script>
                        var tag = document.createElement('script');
                        tag.src = "https://www.youtube.com/iframe_api";
                        var firstScriptTag = document.getElementsByTagName('script')[0];
                        firstScriptTag.parentNode.insertBefore(tag, firstScriptTag);
                        
                        var player;
                        function onYouTubeIframeAPIReady() {{
                            player = new YT.Player('player', {{
                                height: '100%',
                                width: '100%',
                                videoId: '{video_id}',
                                playerVars: {{
                                    'autoplay': 1,
                                    'controls': 1,
                                    'rel': 0,
                                    'showinfo': 0,
                                    'modestbranding': 1
                                }},
                                events: {{
                                    'onReady': onPlayerReady
                                }}
                            }});
                        }}
                        
                        function onPlayerReady(event) {{
                            event.target.playVideo();
                        }}
                    </script>
                </body>
                </html>
                """
                self.web_view.setHtml(html_content)
                
        except Exception as e:
            print(f"YouTube 비디오 로드 오류: {e}")
    
    def extract_video_id(self, youtube_url):
        """YouTube URL에서 비디오 ID 추출"""
        if 'youtube.com/watch?v=' in youtube_url:
            return youtube_url.split('watch?v=')[1].split('&')[0]
        elif 'youtu.be/' in youtube_url:
            return youtube_url.split('youtu.be/')[1].split('?')[0]
        return None
    
    def resizeEvent(self, event):
        """창 크기 변경 시 오버레이 크기도 조정"""
        if hasattr(self, 'text_overlay'):
            self.text_overlay.resize(event.size())
        super().resizeEvent(event)
    
    def closeEvent(self, event):
        """창 닫기 이벤트"""
        if hasattr(self, 'video_server'):
            self.video_server.stop_server()
        if hasattr(self, 'db_monitor'):
            self.db_monitor.stop()
            self.db_monitor.wait()
        event.accept()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    player = MusicPlayerWindow()
    player.show()
    
    try:
        sys.exit(app.exec())
    except SystemExit:
        pass

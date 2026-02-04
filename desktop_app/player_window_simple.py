import sys
import os
import sqlite3
import json
from urllib.parse import quote
from PyQt6.QtWidgets import QMainWindow, QWidget, QVBoxLayout, QApplication
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWebEngineCore import QWebEngineSettings
from PyQt6.QtCore import QThread, pyqtSignal, QTimer, pyqtSlot, Qt, QUrl
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QFont, QPaintEvent

try:
    from .video_manager import VideoManager
except ImportError:
    VideoManager = None

class TextOverlayWidget(QWidget):
    """비디오 위에 텍스트를 표시하는 오버레이 위젯"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setStyleSheet("background: transparent;")
        
        self.text_content = ""
        self.text_font = QFont("Arial", 24, QFont.Weight.Bold)
        self.text_color = QColor("#FFFFFF")
        self.text_bg_color = QColor("#000000B4")  # 70% 투명도
        self.text_x_offset = 50  # X 위치 (퍼센트)
        self.text_y_offset = 90  # Y 위치 (퍼센트)
        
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
            
        # 폰트 설정
        painter.setFont(self.text_font)
        metrics = painter.fontMetrics()
        text_width = metrics.horizontalAdvance(self.text_content)
        text_height = metrics.height()
        
        # 위치 계산 (퍼센트 기반)
        widget_width = self.width()
        widget_height = self.height()
        
        x = int((widget_width * self.text_x_offset / 100) - (text_width / 2))
        y = int(widget_height * self.text_y_offset / 100)
        
        # 경계 체크
        x = max(10, min(x, widget_width - text_width - 10))
        y = max(text_height, min(y, widget_height - 10))
        
        # 배경 그리기
        padding = 8
        bg_rect = metrics.boundingRect(self.text_content)
        bg_rect.adjust(-padding, -padding, padding, padding)
        bg_rect.moveTo(x - padding, y - text_height - padding)
        
        painter.fillRect(bg_rect, QBrush(self.text_bg_color))
        
        # 텍스트 그리기
        painter.setPen(QPen(self.text_color, 1))
        painter.drawText(x, y, self.text_content)

class DatabaseMonitor(QThread):
    """데이터베이스 변경사항을 모니터링하는 스레드"""
    
    current_song_changed = pyqtSignal(dict)
    no_songs_available = pyqtSignal()  # 신청된 곡이 없을 때 신호
    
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
                    
                    # 현재 재생 중인 곡 확인
                    cursor.execute("SELECT value FROM admin_settings WHERE key = 'current_playing_id'")
                    result = cursor.fetchone()
                    
                    if result and result[0] != str(self.last_song_id):
                        self.last_song_id = result[0]
                        
                        # 곡 정보 가져오기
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
                            # 신청된 곡이 없을 때
                            self.no_songs_available.emit()
                    
                    conn.close()
                    
            except Exception as e:
                print(f"데이터베이스 모니터링 오류: {e}")
                
            self.msleep(1000)  # 1초마다 확인
    
    def stop(self):
        """스레드 종료"""
        self.running = False

class MusicPlayerWindow(QMainWindow):
    """음악 비디오 재생 전용 창"""
    
    def __init__(self):
        super().__init__()
        self.current_song = None
        self.video_manager = VideoManager() if VideoManager else None
        self.local_video_mode = False
        self.latest_music_list = []  # 최신음악 목록
        self.current_latest_index = 0  # 현재 재생 중인 최신음악 인덱스
        self.is_playing_latest_music = False  # 최신음악 재생 중인지 여부
        self.load_latest_music_list()  # 최신음악 목록 로드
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
        
        # 웹 엔진 뷰 (YouTube 재생)
        self.web_view = QWebEngineView()
        
        # 로컬 파일 접근을 위한 WebEngine 설정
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
        self.setStyleSheet("""
            QMainWindow {
                background-color: #000000;
            }
        """)
        
        # 신청된 음악이 없으면 최신음악 자동 재생 타이머 설정
        self.auto_play_timer = QTimer()
        self.auto_play_timer.timeout.connect(self.start_latest_music_playback)
        self.auto_play_timer.setSingleShot(True)
        self.auto_play_timer.start(5000)  # 5초 후 최신음악 재생 시작
        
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
    
    def start_latest_music_playback(self):
        """최신음악 재생 시작"""
        if not self.current_song and self.latest_music_list:
            print("신청된 음악이 없어서 최신음악 재생을 시작합니다.")
            self.is_playing_latest_music = True
            self.play_next_latest_music()
    
    def play_next_latest_music(self):
        """다음 최신음악 재생"""
        if not self.latest_music_list or self.current_song:  # 신청 음악이 있으면 중단
            return
            
        if self.current_latest_index >= len(self.latest_music_list):
            self.current_latest_index = 0  # 처음부터 다시 재생
        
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
            
            # 영상 길이에 따라 다음 곡 재생 타이머 설정
            duration = music.get('duration', 180) * 1000  # 초를 밀리초로 변환
            QTimer.singleShot(duration, self.play_next_latest_music)
        else:
            # 파일이 없으면 다음 곡으로
            self.current_latest_index += 1
            QTimer.singleShot(1000, self.play_next_latest_music)
    
    def setup_database_monitor(self):
        """데이터베이스 모니터링 설정"""
        self.db_monitor = DatabaseMonitor()
        self.db_monitor.current_song_changed.connect(self.on_song_changed)
        self.db_monitor.no_songs_available.connect(self.on_no_songs_available)  # 신호 연결
        self.db_monitor.start()
    
    @pyqtSlot()
    def on_no_songs_available(self):
        """신청된 곡이 없을 때 최신음악 재생 시작"""
        self.current_song = None
        if not self.is_playing_latest_music:
            print("신청된 음악이 없어서 최신음악 재생으로 전환합니다.")
            self.start_latest_music_playback()
    
    @pyqtSlot(dict)
    def on_song_changed(self, song_info):
        """현재 재생 곡 변경 시 처리"""
        self.current_song = song_info
        self.is_playing_latest_music = False  # 최신음악 재생 중단
        
        if self.video_manager:
            local_path = self.video_manager.get_video_path(song_info['youtube_url'])
            if local_path and os.path.exists(local_path):
                print(f"로컬 비디오 재생: {song_info['title']} - {song_info['artist']}")
                self.load_local_video(local_path)
            else:
                print(f"YouTube 비디오 재생: {song_info['title']} - {song_info['artist']}")
                self.load_youtube_video(song_info['youtube_url'])
        else:
            print(f"YouTube 비디오 재생: {song_info['title']} - {song_info['artist']}")
            self.load_youtube_video(song_info['youtube_url'])
        
        # 오버레이 텍스트 업데이트
        overlay_text = f"🎤 신청곡: {song_info['title']} - {song_info['artist']}"
        self.text_overlay.update_text(overlay_text)
        self.text_overlay.show()
    
    def load_local_video(self, video_path):
        """로컬 비디오 파일 재생"""
        try:
            print(f"로컬 비디오 재생 시도: {video_path}")
            
            if not os.path.exists(video_path):
                print(f"파일이 존재하지 않습니다: {video_path}")
                return
            
            # 절대 경로로 변환
            video_path = os.path.abspath(video_path)
            
            # 간단한 HTML5 비디오 플레이어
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
                    }}
                    video {{ 
                        width: 100%;
                        height: 100%;
                        object-fit: contain;
                    }}
                </style>
            </head>
            <body>
                <video controls autoplay muted loop preload="auto">
                    <source src="file:///{video_path.replace('\\', '/')}" type="video/mp4">
                    <p style="color: white; text-align: center;">
                        비디오를 재생할 수 없습니다.<br>
                        파일: {os.path.basename(video_path)}
                    </p>
                </video>
                <script>
                    const video = document.querySelector('video');
                    video.volume = 0.5;
                    video.play().catch(e => {{
                        console.log('Autoplay failed:', e);
                        // 음소거 상태로 재시도
                        video.muted = true;
                        video.play().catch(err => console.log('Muted play failed:', err));
                    }});
                </script>
            </body>
            </html>
            """
            
            self.web_view.setHtml(html_content)
            print(f"비디오 HTML 로드 완료: {os.path.basename(video_path)}")
            
        except Exception as e:
            print(f"로컬 비디오 로드 오류: {e}")
    
    def load_youtube_video(self, youtube_url):
        """YouTube 비디오 로드"""
        try:
            self.local_video_mode = False
            video_id = self.extract_video_id(youtube_url)
                
            if video_id:
                print(f"YouTube 비디오 재생 시도: {video_id}")
                html_content = f"""
                <!DOCTYPE html>
                <html>
                <head>
                    <meta charset="UTF-8">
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
                                    'modestbranding': 1,
                                    'iv_load_policy': 3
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

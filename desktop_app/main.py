import sys
import os
import json
import asyncio
from typing import Optional, Dict, Any
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QLineEdit, QTextEdit, QColorDialog, QFileDialog,
    QSlider, QComboBox, QGroupBox, QGridLayout, QSplitter, QFrame,
    QMessageBox, QStatusBar, QTabWidget, QSpinBox
)
from PyQt6.QtCore import (
    Qt, QTimer, QThread, pyqtSignal, QRect, QPoint, QSize,
    QUrl, pyqtSlot
)
from PyQt6.QtGui import (
    QPainter, QPen, QColor, QPixmap, QFont, QBrush, 
    QFontDatabase, QPaintEvent, QMouseEvent, QWheelEvent
)
from PyQt6.QtWebEngineWidgets import QWebEngineView
import socketio
import threading

# 상위 디렉토리를 Python 경로에 추가
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class OverlayWidget(QWidget):
    """화면 위에 그릴 수 있는 오버레이 위젯"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        
        # 그리기 관련 변수
        self.drawing = False
        self.brush_size = 3
        self.brush_color = QColor(255, 0, 0)
        self.last_point = QPoint()
        self.image = QPixmap()
        
        # 텍스트 관련 변수
        self.text_content = ""
        self.text_font = QFont("Arial", 24)
        self.text_color = QColor(255, 255, 255)
        self.text_bg_color = QColor(0, 0, 0, 128)
        self.text_position = "center"
        
        # 이미지 관련 변수
        self.overlay_image = None
        self.image_size = 50
        self.image_position = "center"
        
        # 그리기 모드
        self.drawing_enabled = False
        
    def setup_drawing_canvas(self, size: QSize):
        """그리기 캔버스 설정"""
        self.image = QPixmap(size)
        self.image.fill(Qt.GlobalColor.transparent)
        
    def set_text_overlay(self, text: str, font_size: int = 24, 
                        text_color: str = "#ffffff", bg_color: str = "#000000", 
                        position: str = "center"):
        """텍스트 오버레이 설정"""
        self.text_content = text
        self.text_font = QFont("Arial", font_size, QFont.Weight.Bold)
        self.text_color = QColor(text_color)
        self.text_bg_color = QColor(bg_color)
        self.text_bg_color.setAlpha(180)  # 반투명
        self.text_position = position
        self.update()
        
    def set_image_overlay(self, pixmap: QPixmap, size: int = 50, position: str = "center"):
        """이미지 오버레이 설정"""
        self.overlay_image = pixmap
        self.image_size = size
        self.image_position = position
        self.update()
        
    def clear_text_overlay(self):
        """텍스트 오버레이 제거"""
        self.text_content = ""
        self.update()
        
    def clear_image_overlay(self):
        """이미지 오버레이 제거"""
        self.overlay_image = None
        self.update()
        
    def set_drawing_mode(self, enabled: bool, pen_color: str = "#ff0000", pen_width: int = 3):
        """그리기 모드 설정"""
        self.drawing_enabled = enabled
        self.brush_color = QColor(pen_color)
        self.brush_size = pen_width
        
        if enabled:
            self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        else:
            self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            
    def clear_drawing(self):
        """그리기 내용 지우기"""
        if not self.image.isNull():
            self.image.fill(Qt.GlobalColor.transparent)
            self.update()
            
    def clear_all_overlays(self):
        """모든 오버레이 제거"""
        self.clear_text_overlay()
        self.clear_image_overlay()
        self.clear_drawing()
        
    def paintEvent(self, event: QPaintEvent):
        """페인트 이벤트 처리"""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # 그리기 내용 렌더링
        if not self.image.isNull():
            painter.drawPixmap(self.rect(), self.image, self.image.rect())
            
        # 텍스트 오버레이 렌더링
        if self.text_content:
            self._draw_text_overlay(painter)
            
        # 이미지 오버레이 렌더링
        if self.overlay_image:
            self._draw_image_overlay(painter)
            
    def _draw_text_overlay(self, painter: QPainter):
        """텍스트 오버레이 그리기"""
        painter.setFont(self.text_font)
        
        # 텍스트 크기 계산
        font_metrics = painter.fontMetrics()
        text_rect = font_metrics.boundingRect(self.text_content)
        
        # 위치 계산
        widget_rect = self.rect()
        padding = 20
        
        if self.text_position == "center":
            x = (widget_rect.width() - text_rect.width()) // 2
            y = (widget_rect.height() - text_rect.height()) // 2
        elif self.text_position == "top":
            x = (widget_rect.width() - text_rect.width()) // 2
            y = padding
        elif self.text_position == "bottom":
            x = (widget_rect.width() - text_rect.width()) // 2
            y = widget_rect.height() - text_rect.height() - padding
        elif self.text_position == "left":
            x = padding
            y = (widget_rect.height() - text_rect.height()) // 2
        elif self.text_position == "right":
            x = widget_rect.width() - text_rect.width() - padding
            y = (widget_rect.height() - text_rect.height()) // 2
        else:
            x = y = padding
            
        # 배경 그리기
        bg_rect = QRect(x - padding//2, y - padding//2, 
                       text_rect.width() + padding, text_rect.height() + padding)
        painter.fillRect(bg_rect, QBrush(self.text_bg_color))
        
        # 텍스트 그리기
        painter.setPen(self.text_color)
        painter.drawText(x, y + font_metrics.ascent(), self.text_content)
        
    def _draw_image_overlay(self, painter: QPainter):
        """이미지 오버레이 그리기"""
        if not self.overlay_image:
            return
            
        # 크기 계산
        widget_rect = self.rect()
        scale_factor = self.image_size / 100.0
        
        scaled_width = int(self.overlay_image.width() * scale_factor)
        scaled_height = int(self.overlay_image.height() * scale_factor)
        
        # 최대 크기 제한
        max_size = min(widget_rect.width(), widget_rect.height()) // 2
        if scaled_width > max_size or scaled_height > max_size:
            ratio = max_size / max(scaled_width, scaled_height)
            scaled_width = int(scaled_width * ratio)
            scaled_height = int(scaled_height * ratio)
            
        # 위치 계산
        padding = 20
        
        if self.image_position == "center":
            x = (widget_rect.width() - scaled_width) // 2
            y = (widget_rect.height() - scaled_height) // 2
        elif self.image_position == "top-left":
            x = y = padding
        elif self.image_position == "top-right":
            x = widget_rect.width() - scaled_width - padding
            y = padding
        elif self.image_position == "bottom-left":
            x = padding
            y = widget_rect.height() - scaled_height - padding
        elif self.image_position == "bottom-right":
            x = widget_rect.width() - scaled_width - padding
            y = widget_rect.height() - scaled_height - padding
        else:
            x = y = padding
            
        # 이미지 그리기
        target_rect = QRect(x, y, scaled_width, scaled_height)
        painter.drawPixmap(target_rect, self.overlay_image)
        
    def mousePressEvent(self, event: QMouseEvent):
        """마우스 클릭 이벤트"""
        if event.button() == Qt.MouseButton.LeftButton and self.drawing_enabled:
            self.drawing = True
            self.last_point = event.position().toPoint()
            
    def mouseMoveEvent(self, event: QMouseEvent):
        """마우스 이동 이벤트"""
        if event.buttons() == Qt.MouseButton.LeftButton and self.drawing and self.drawing_enabled:
            painter = QPainter(self.image)
            painter.setPen(QPen(self.brush_color, self.brush_size, 
                              Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, 
                              Qt.PenJoinStyle.RoundJoin))
            
            current_point = event.position().toPoint()
            painter.drawLine(self.last_point, current_point)
            self.last_point = current_point
            
            self.update()
            
    def mouseReleaseEvent(self, event: QMouseEvent):
        """마우스 릴리즈 이벤트"""
        if event.button() == Qt.MouseButton.LeftButton:
            self.drawing = False

class YouTubePlayerWidget(QWidget):
    """유튜브 플레이어 위젯"""
    
    songEnded = pyqtSignal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setup_ui()
        self.current_video_id = None
        
    def setup_ui(self):
        """UI 설정"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # 웹 엔진 뷰
        self.web_view = QWebEngineView()
        self.web_view.setMinimumSize(800, 600)
        layout.addWidget(self.web_view)
        
        # 기본 HTML 로드
        self.load_default_page()
        
        # 오버레이 위젯
        self.overlay = OverlayWidget(self)
        self.overlay.setGeometry(self.rect())
        
    def resizeEvent(self, event):
        """크기 변경 이벤트"""
        super().resizeEvent(event)
        if hasattr(self, 'overlay'):
            self.overlay.setGeometry(self.rect())
            self.overlay.setup_drawing_canvas(self.size())
            
    def load_default_page(self):
        """기본 페이지 로드"""
        html_content = """
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {
                    margin: 0;
                    padding: 0;
                    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                    font-family: 'Arial', sans-serif;
                    color: white;
                    display: flex;
                    justify-content: center;
                    align-items: center;
                    height: 100vh;
                    text-align: center;
                }
                .container {
                    padding: 50px;
                }
                .logo {
                    font-size: 4rem;
                    margin-bottom: 30px;
                }
                .title {
                    font-size: 2.5rem;
                    margin-bottom: 20px;
                    font-weight: bold;
                }
                .subtitle {
                    font-size: 1.5rem;
                    opacity: 0.8;
                }
                .pulse {
                    animation: pulse 2s infinite;
                }
                @keyframes pulse {
                    0% { transform: scale(1); }
                    50% { transform: scale(1.05); }
                    100% { transform: scale(1); }
                }
            </style>
        </head>
        <body>
            <div class="container">
                <div class="logo pulse">🎵</div>
                <div class="title">QR Music System</div>
                <div class="subtitle">노래 신청을 기다리고 있습니다...</div>
            </div>
        </body>
        </html>
        """
        self.web_view.setHtml(html_content)
        
    def play_video(self, video_id: str, title: str = "", auto_play: bool = True):
        """유튜브 비디오 재생"""
        if not video_id:
            return
            
        self.current_video_id = video_id
        
        # 유튜브 IFrame Player HTML 생성
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{
                    margin: 0;
                    padding: 0;
                    background: black;
                    overflow: hidden;
                }}
                #player {{
                    width: 100vw;
                    height: 100vh;
                }}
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
                            'autoplay': {1 if auto_play else 0},
                            'controls': 0,
                            'disablekb': 1,
                            'fs': 0,
                            'iv_load_policy': 3,
                            'modestbranding': 1,
                            'rel': 0,
                            'showinfo': 0,
                            'cc_load_policy': 0,
                            'playsinline': 1
                        }},
                        events: {{
                            'onReady': onPlayerReady,
                            'onStateChange': onPlayerStateChange
                        }}
                    }});
                }}
                
                function onPlayerReady(event) {{
                    if ({1 if auto_play else 0}) {{
                        event.target.playVideo();
                    }}
                }}
                
                function onPlayerStateChange(event) {{
                    if (event.data == YT.PlayerState.ENDED) {{
                        // 곡이 끝났음을 알림 (PyQt6에서 감지 필요)
                        document.title = 'VIDEO_ENDED';
                    }}
                }}
                
                // 외부에서 호출할 수 있는 함수들
                function pauseVideo() {{
                    if (player && player.pauseVideo) {{
                        player.pauseVideo();
                    }}
                }}
                
                function playVideo() {{
                    if (player && player.playVideo) {{
                        player.playVideo();
                    }}
                }}
                
                function stopVideo() {{
                    if (player && player.stopVideo) {{
                        player.stopVideo();
                    }}
                }}
            </script>
        </body>
        </html>
        """
        
        self.web_view.setHtml(html_content)
        
        # 제목이 변경되면 곡이 끝났다고 판단
        self.web_view.titleChanged.connect(self.check_video_ended)
        
    def check_video_ended(self, title: str):
        """비디오 종료 확인"""
        if title == "VIDEO_ENDED":
            self.songEnded.emit()
            
    def pause_video(self):
        """비디오 일시정지"""
        self.web_view.page().runJavaScript("pauseVideo();")
        
    def resume_video(self):
        """비디오 재생"""
        self.web_view.page().runJavaScript("playVideo();")
        
    def stop_video(self):
        """비디오 정지"""
        self.web_view.page().runJavaScript("stopVideo();")

class SocketIOThread(QThread):
    """SocketIO 클라이언트 스레드"""
    
    # 시그널 정의
    songReceived = pyqtSignal(dict)
    queueUpdated = pyqtSignal(list)
    adminControlReceived = pyqtSignal(dict)
    
    def __init__(self, server_url: str):
        super().__init__()
        self.server_url = server_url
        self.sio = socketio.Client()
        self.setup_events()
        
    def setup_events(self):
        """SocketIO 이벤트 설정"""
        @self.sio.event
        def connect():
            print("PyQt6 클라이언트: 서버에 연결됨")
            
        @self.sio.event
        def disconnect():
            print("PyQt6 클라이언트: 서버에서 연결 해제됨")
            
        @self.sio.on('play_song')
        def on_play_song(data):
            self.songReceived.emit(data)
            
        @self.sio.on('queue_update')
        def on_queue_update(data):
            self.queueUpdated.emit(data.get('queue', []))
            
        @self.sio.on('admin_control')
        def on_admin_control(data):
            self.adminControlReceived.emit(data)
            
    def run(self):
        """스레드 실행"""
        try:
            self.sio.connect(self.server_url)
            self.sio.wait()
        except Exception as e:
            print(f"SocketIO 연결 오류: {e}")
            
    def emit_signal(self, event: str, data: Dict[str, Any] = None):
        """서버로 시그널 전송"""
        try:
            if self.sio.connected:
                self.sio.emit(event, data or {})
        except Exception as e:
            print(f"시그널 전송 오류: {e}")
            
    def disconnect_client(self):
        """클라이언트 연결 해제"""
        if self.sio.connected:
            self.sio.disconnect()

class MusicSystemMainWindow(QMainWindow):
    """메인 윈도우"""
    
    def __init__(self):
        super().__init__()
        self.load_config()
        self.setup_ui()
        self.setup_socket_connection()
        self.setup_timers()
        
    def load_config(self):
        """설정 파일 로드"""
        config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'config', 'config.json')
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                self.config = json.load(f)
        except Exception as e:
            print(f"설정 파일 로드 오류: {e}")
            # 기본 설정
            self.config = {
                "websocket": {"url": "http://localhost:5000"},
                "server": {"port": 5000}
            }
            
    def setup_ui(self):
        """UI 설정"""
        self.setWindowTitle("QR Music System - Player")
        self.setMinimumSize(1024, 768)
        
        # 중앙 위젯
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # 메인 레이아웃
        main_layout = QHBoxLayout(central_widget)
        
        # 플레이어 위젯 (메인 화면)
        self.player_widget = YouTubePlayerWidget()
        self.player_widget.songEnded.connect(self.on_song_ended)
        
        main_layout.addWidget(self.player_widget, 3)
        
        # 상태바
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("시스템 시작 중...")
        
    def setup_socket_connection(self):
        """SocketIO 연결 설정"""
        server_url = self.config['websocket']['url']
        self.socket_thread = SocketIOThread(server_url)
        
        # 시그널 연결
        self.socket_thread.songReceived.connect(self.play_song)
        self.socket_thread.queueUpdated.connect(self.update_queue_display)
        self.socket_thread.adminControlReceived.connect(self.handle_admin_control)
        
        # 스레드 시작
        self.socket_thread.start()
        
    def setup_timers(self):
        """타이머 설정"""
        # 대기열 확인 타이머
        self.queue_timer = QTimer()
        self.queue_timer.timeout.connect(self.request_queue_update)
        self.queue_timer.start(10000)  # 10초마다
        
        # 상태 업데이트 타이머
        self.status_timer = QTimer()
        self.status_timer.timeout.connect(self.update_status)
        self.status_timer.start(5000)  # 5초마다
        
    @pyqtSlot(dict)
    def play_song(self, song_data: Dict[str, Any]):
        """노래 재생"""
        try:
            video_id = song_data.get('youtube_video_id')
            title = song_data.get('title', '')
            artist = song_data.get('artist', '')
            requester = song_data.get('requester_name', '')
            
            if video_id:
                self.player_widget.play_video(video_id, f"{title} - {artist}")
                
                status_msg = f"재생 중: {title} - {artist}"
                if requester and requester != 'System':
                    status_msg += f" (신청: {requester})"
                    
                self.status_bar.showMessage(status_msg)
                
                print(f"재생 시작: {title} - {artist} (ID: {video_id})")
                
        except Exception as e:
            print(f"노래 재생 오류: {e}")
            self.status_bar.showMessage("재생 오류 발생")
            
    @pyqtSlot(list)
    def update_queue_display(self, queue: list):
        """대기열 디스플레이 업데이트"""
        if queue:
            next_song = queue[0]
            next_info = f"다음: {next_song.get('title', '')} - {next_song.get('artist', '')}"
            print(f"대기열 업데이트: {len(queue)}곡 대기 중, {next_info}")
        else:
            print("대기열이 비어있습니다.")
            
    @pyqtSlot(dict)
    def handle_admin_control(self, control_data: Dict[str, Any]):
        """관리자 제어 명령 처리"""
        try:
            control_type = control_data.get('type')
            action = control_data.get('action')
            
            overlay = self.player_widget.overlay
            
            if control_type == 'text':
                if action == 'show':
                    overlay.set_text_overlay(
                        text=control_data.get('content', ''),
                        font_size=int(control_data.get('fontSize', 24)),
                        text_color=control_data.get('textColor', '#ffffff'),
                        bg_color=control_data.get('backgroundColor', '#000000'),
                        position=control_data.get('position', 'center')
                    )
                elif action == 'hide':
                    overlay.clear_text_overlay()
                    
            elif control_type == 'image':
                if action == 'show':
                    image_data = control_data.get('imageData', '')
                    if image_data:
                        # Base64 이미지 데이터를 QPixmap으로 변환
                        import base64
                        from PyQt6.QtCore import QByteArray
                        
                        # data:image/...;base64, 부분 제거
                        if 'base64,' in image_data:
                            image_data = image_data.split('base64,')[1]
                            
                        image_bytes = base64.b64decode(image_data)
                        byte_array = QByteArray(image_bytes)
                        
                        pixmap = QPixmap()
                        pixmap.loadFromData(byte_array)
                        
                        if not pixmap.isNull():
                            overlay.set_image_overlay(
                                pixmap=pixmap,
                                size=int(control_data.get('size', 50)),
                                position=control_data.get('position', 'center')
                            )
                elif action == 'hide':
                    overlay.clear_image_overlay()
                    
            elif control_type == 'drawing':
                if action == 'enable':
                    overlay.set_drawing_mode(
                        enabled=True,
                        pen_color=control_data.get('penColor', '#ff0000'),
                        pen_width=int(control_data.get('penWidth', 3))
                    )
                elif action == 'disable':
                    overlay.set_drawing_mode(enabled=False)
                elif action == 'clear':
                    overlay.clear_drawing()
                    
            elif control_type == 'system':
                if action == 'clear_all':
                    overlay.clear_all_overlays()
                    overlay.set_drawing_mode(enabled=False)
                    
            print(f"관리자 제어 처리: {control_type} - {action}")
            
        except Exception as e:
            print(f"관리자 제어 처리 오류: {e}")
            
    def on_song_ended(self):
        """곡 종료 처리"""
        print("곡 재생 완료")
        self.status_bar.showMessage("곡 재생 완료 - 다음 곡 요청 중...")
        
        # 서버에 다음 곡 요청
        if hasattr(self, 'socket_thread'):
            self.socket_thread.emit_signal('song_ended')
            
    def request_queue_update(self):
        """대기열 업데이트 요청"""
        if hasattr(self, 'socket_thread'):
            self.socket_thread.emit_signal('get_queue_update')
            
    def update_status(self):
        """상태 업데이트"""
        if hasattr(self, 'socket_thread') and self.socket_thread.sio.connected:
            pass  # 연결 상태 표시 등
        else:
            self.status_bar.showMessage("서버 연결 끊김 - 재연결 시도 중...")
            
    def closeEvent(self, event):
        """프로그램 종료 시 처리"""
        if hasattr(self, 'socket_thread'):
            self.socket_thread.disconnect_client()
            self.socket_thread.quit()
            self.socket_thread.wait()
            
        event.accept()

def main():
    """메인 함수"""
    app = QApplication(sys.argv)
    
    # 애플리케이션 정보 설정
    app.setApplicationName("QR Music System")
    app.setApplicationVersion("1.0")
    app.setOrganizationName("QR Music System")
    
    # 메인 윈도우 생성 및 표시
    window = MusicSystemMainWindow()
    window.show()
    
    # 전체화면 모드로 시작할지 물어보기
    reply = QMessageBox.question(window, '디스플레이 모드', 
                                '전체화면 모드로 시작하시겠습니까?\n'
                                '(F11 키로 전체화면을 토글할 수 있습니다)',
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
    
    if reply == QMessageBox.StandardButton.Yes:
        window.showFullScreen()
    
    print("QR Music System Player가 시작되었습니다.")
    print("웹 서버가 실행 중인지 확인하세요.")
    
    sys.exit(app.exec())

if __name__ == '__main__':
    main()

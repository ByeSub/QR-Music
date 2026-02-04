import sys
import os
import sqlite3
import json
import threading
import http.server
import socketserver
import cv2
import numpy as np
from urllib.parse import quote, unquote
from PyQt5.QtWidgets import QMainWindow, QWidget, QVBoxLayout, QApplication, QLabel
from PyQt5.QtCore import QThread, pyqtSignal, QTimer, pyqtSlot, Qt, QUrl
from PyQt5.QtGui import QPainter, QPen, QBrush, QColor, QFont, QPaintEvent, QPixmap, QImage

class VideoFileHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        self.downloads_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "downloads")
        super().__init__(*args, **kwargs)
    
    def do_GET(self):
        if self.path.startswith('/video/'):
            filename = unquote(self.path[7:])  # Remove '/video/' prefix
            file_path = os.path.join(self.downloads_dir, filename)
            
            if os.path.exists(file_path):
                self.send_response(200)
                self.send_header('Content-Type', 'video/mp4')
                self.send_header('Content-Length', str(os.path.getsize(file_path)))
                self.send_header('Accept-Ranges', 'bytes')
                self.end_headers()
                
                with open(file_path, 'rb') as f:
                    self.wfile.write(f.read())
                return
        
        self.send_response(404)
        self.end_headers()

class VideoServer(QThread):
    def __init__(self):
        super().__init__()
        self.server = None
        self.port = 8765

    def run(self):
        try:
            with socketserver.TCPServer(("", self.port), VideoFileHandler) as httpd:
                self.server = httpd
                print(f"비디오 서버 시작: http://localhost:{self.port}")
                httpd.serve_forever()
        except Exception as e:
            print(f"서버 시작 오류: {e}")

    def stop(self):
        if self.server:
            self.server.shutdown()

class VideoPlayer(QThread):
    frameReady = pyqtSignal(np.ndarray)
    
    def __init__(self, video_path):
        super().__init__()
        self.video_path = video_path
        self.cap = None
        self.playing = False
        self.paused = False
        
    def run(self):
        try:
            self.cap = cv2.VideoCapture(self.video_path)
            if not self.cap.isOpened():
                print(f"비디오 파일을 열 수 없습니다: {self.video_path}")
                return
                
            fps = self.cap.get(cv2.CAP_PROP_FPS)
            if fps <= 0:
                fps = 30
                
            frame_delay = int(1000 / fps)  # ms
            
            self.playing = True
            print(f"비디오 재생 시작: {os.path.basename(self.video_path)}")
            
            while self.playing:
                if not self.paused:
                    ret, frame = self.cap.read()
                    if not ret:
                        # 루프 재생
                        self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        continue
                        
                    self.frameReady.emit(frame)
                
                self.msleep(frame_delay)
                
        except Exception as e:
            print(f"비디오 재생 오류: {e}")
        finally:
            if self.cap:
                self.cap.release()
    
    def stop(self):
        self.playing = False
        if self.cap:
            self.cap.release()
            
    def pause(self):
        self.paused = not self.paused

class DatabaseMonitor(QThread):
    music_changed = pyqtSignal(str)
    
    def __init__(self, db_path):
        super().__init__()
        self.db_path = db_path
        self.running = True
        self.last_count = 0
        self.current_music = None
        
    def run(self):
        while self.running:
            try:
                with sqlite3.connect(self.db_path) as conn:
                    cursor = conn.cursor()
                    cursor.execute("SELECT COUNT(*) FROM song_requests")
                    current_count = cursor.fetchone()[0]
                    
                    if current_count != self.last_count:
                        self.last_count = current_count
                        if current_count == 0 and not self.current_music:
                            # 신청곡이 없으면 자동 재생
                            self.load_latest_music()
                            
            except Exception as e:
                print(f"DB 모니터링 오류: {e}")
                
            self.msleep(2000)  # 2초마다 체크
    
    def load_latest_music(self):
        try:
            config_path = os.path.join(os.path.dirname(__file__), "..", "config", "latest_music.json")
            with open(config_path, 'r', encoding='utf-8') as f:
                music_list = json.load(f)
                
            if music_list:
                # 첫 번째 음악 선택
                music = music_list[0]
                downloads_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "downloads")
                
                for file in os.listdir(downloads_dir):
                    if music['title'].replace(' ', '_') in file and file.endswith('.mp4'):
                        video_path = os.path.join(downloads_dir, file)
                        if os.path.exists(video_path):
                            print(f"신청된 음악이 없어서 최신음악 재생을 시작합니다.")
                            print(f"최신음악 재생: {music['title']}")
                            self.current_music = music['title']
                            self.music_changed.emit(video_path)
                            return
                            
        except Exception as e:
            print(f"최신 음악 로드 오류: {e}")
    
    def stop(self):
        self.running = False

class PlayerWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("QR Music Player - 출력창")
        self.setGeometry(100, 100, 1200, 800)
        self.setStyleSheet("background-color: #2d2d30; color: white;")
        
        # 중앙 위젯
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        layout = QVBoxLayout(central_widget)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # 비디오 표시 라벨
        self.video_label = QLabel()
        self.video_label.setStyleSheet("background-color: black;")
        self.video_label.setAlignment(Qt.AlignCenter)
        self.video_label.setText("🎵 비디오를 준비 중입니다...")
        layout.addWidget(self.video_label)
        
        # 컴포넌트 초기화
        self.video_server = VideoServer()
        self.video_server.start()
        
        self.video_player = None
        self.db_monitor = DatabaseMonitor("qr_music.db")
        self.db_monitor.music_changed.connect(self.load_local_video)
        self.db_monitor.start()
        
        # 초기 음악 로드
        QTimer.singleShot(1000, self.db_monitor.load_latest_music)
        
    def load_local_video(self, video_path):
        """로컬 비디오 파일 재생"""
        try:
            print(f"로컬 비디오 재생 시도: {video_path}")
            
            if not os.path.exists(video_path):
                print(f"파일이 존재하지 않습니다: {video_path}")
                return
            
            # 기존 플레이어 종료
            if self.video_player:
                self.video_player.stop()
                self.video_player.wait()
            
            # 새 플레이어 시작
            self.video_player = VideoPlayer(video_path)
            self.video_player.frameReady.connect(self.display_frame)
            self.video_player.start()
            
            filename = os.path.basename(video_path)
            print(f"비디오 로드 완료: {filename}")
            
        except Exception as e:
            print(f"비디오 재생 오류: {e}")
    
    def display_frame(self, frame):
        """OpenCV 프레임을 QLabel에 표시"""
        try:
            # BGR to RGB
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb_frame.shape
            bytes_per_line = ch * w
            
            # QImage 생성
            qt_image = QImage(rgb_frame.data, w, h, bytes_per_line, QImage.Format_RGB888)
            
            # QLabel 크기에 맞게 스케일링
            label_size = self.video_label.size()
            scaled_image = qt_image.scaled(label_size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            
            # QPixmap으로 변환하여 표시
            self.video_label.setPixmap(QPixmap.fromImage(scaled_image))
            
        except Exception as e:
            print(f"프레임 표시 오류: {e}")
    
    def load_youtube_video(self, youtube_url):
        """YouTube 비디오 로드"""
        try:
            # YouTube URL을 iframe으로 표시
            video_id = self.extract_video_id(youtube_url)
            if video_id:
                self.video_label.setText(f"🎵 YouTube 재생: {video_id}")
                print(f"YouTube 비디오 재생: {video_id}")
        except Exception as e:
            print(f"YouTube 비디오 로드 오류: {e}")
    
    def extract_video_id(self, url):
        """YouTube URL에서 비디오 ID 추출"""
        import re
        patterns = [
            r'(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/embed/)([^&\n?#]+)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)
        return None
    
    def closeEvent(self, event):
        """창 종료 시 정리"""
        if self.video_player:
            self.video_player.stop()
            self.video_player.wait()
        
        if self.db_monitor:
            self.db_monitor.stop()
            self.db_monitor.wait()
        
        if self.video_server:
            self.video_server.stop()
            self.video_server.wait()
        
        event.accept()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = PlayerWindow()
    window.show()
    sys.exit(app.exec_())

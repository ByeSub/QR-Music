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

try:
    from PyQt5.QtMultimedia import QMediaPlayer, QMediaContent, QAudioOutput
    MULTIMEDIA_AVAILABLE = True
except ImportError:
    MULTIMEDIA_AVAILABLE = False
    print("PyQt5 멀티미디어 모듈을 사용할 수 없습니다. 비디오만 재생됩니다.")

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

class AudioPlayer(QThread):
    def __init__(self, video_path):
        super().__init__()
        self.video_path = video_path
        self.playing = False
        self.audio_process = None
        
    def run(self):
        try:
            import subprocess
            import sys
            import os
            
            print(f"오디오 재생 시작: {os.path.basename(self.video_path)}")
            
            # 간단한 pygame 기반 오디오 재생
            script = f'''
import os
import sys
import tempfile
import time

try:
    # 필요한 라이브러리 import
    from moviepy.editor import VideoFileClip
    import pygame
    
    print("오디오 추출 시작...")
    
    # 비디오에서 오디오 추출
    video = VideoFileClip(r"{self.video_path}")
    
    if video.audio is not None:
        # 임시 오디오 파일 생성
        temp_audio = tempfile.mktemp(suffix='.wav')
        
        # 오디오 저장
        video.audio.write_audiofile(temp_audio, verbose=False, logger=None)
        
        # pygame 초기화
        pygame.mixer.init()
        
        print("오디오 재생 시작...")
        
        # 무한 루프로 재생
        while True:
            try:
                pygame.mixer.music.load(temp_audio)
                pygame.mixer.music.play()
                
                # 재생이 끝날 때까지 대기
                while pygame.mixer.music.get_busy():
                    time.sleep(0.1)
                
                print("오디오 루프 재생")
                    
            except KeyboardInterrupt:
                break
            except Exception as e:
                print(f"재생 중 오류: {{e}}")
                time.sleep(1)
        
        # 정리
        pygame.mixer.quit()
        if os.path.exists(temp_audio):
            os.unlink(temp_audio)
        video.close()
        
    else:
        print("이 비디오에는 오디오가 없습니다.")
        # 오디오가 없어도 비디오 길이만큼 대기
        duration = video.duration if hasattr(video, 'duration') else 180
        while True:
            time.sleep(duration)
            print("오디오 없음 - 루프 대기")
    
except Exception as e:
    print(f"오디오 재생 오류: {{e}}")
    import traceback
    traceback.print_exc()
'''
            
            # 서브프로세스로 실행
            try:
                self.audio_process = subprocess.Popen(
                    [sys.executable, '-c', script],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
                )
                
                self.playing = True
                print("오디오 프로세스 시작됨")
                
                # 프로세스 모니터링
                while self.playing and self.audio_process.poll() is None:
                    self.msleep(1000)
                
                # 종료 시 프로세스 정리
                if self.audio_process and self.audio_process.poll() is None:
                    self.audio_process.terminate()
                    
            except Exception as e:
                print(f"오디오 프로세스 시작 오류: {e}")
                
        except Exception as e:
            print(f"오디오 재생 오류: {e}")
    
    def stop(self):
        self.playing = False
        if self.audio_process:
            try:
                self.audio_process.terminate()
                self.audio_process.wait(timeout=3)
            except:
                try:
                    self.audio_process.kill()
                except:
                    pass
            finally:
                self.audio_process = None

class VideoPlayer(QThread):
    frameReady = pyqtSignal(np.ndarray)
    
    def __init__(self, video_path):
        super().__init__()
        self.video_path = video_path
        self.cap = None
        self.playing = False
        self.paused = False
        self.audio_player = None
        
    def run(self):
        try:
            self.cap = cv2.VideoCapture(self.video_path)
            if not self.cap.isOpened():
                print(f"비디오 파일을 열 수 없습니다: {self.video_path}")
                return
            
            # 비디오 품질 설정
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
            self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc('H','2','6','4'))
                
            fps = self.cap.get(cv2.CAP_PROP_FPS)
            if fps <= 0:
                fps = 30
                
            frame_delay = int(1000 / fps)  # ms
            
            # 오디오 플레이어 시작
            self.audio_player = AudioPlayer(self.video_path)
            self.audio_player.start()
            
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
            if self.audio_player:
                self.audio_player.stop()
    
    def stop(self):
        self.playing = False
        if self.audio_player:
            self.audio_player.stop()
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
                data = json.load(f)
                
            # JSON 구조에서 latest_music 배열 추출
            music_list = data.get('latest_music', [])
            print(f"최신음악 목록 로드: {len(music_list)}개")
                
            if music_list:
                # 첫 번째 음악 선택
                music = music_list[0]
                downloads_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "downloads")
                
                # downloads 디렉토리의 파일 목록 확인
                if not os.path.exists(downloads_dir):
                    print(f"다운로드 디렉토리가 없습니다: {downloads_dir}")
                    return
                    
                files = os.listdir(downloads_dir)
                print(f"다운로드 디렉토리 파일 개수: {len(files)}")
                
                # 제목과 매칭되는 파일 찾기
                for file in files:
                    if file.endswith('.mp4'):
                        # 파일명에 아티스트나 제목이 포함되는지 확인
                        if (music['artist'].replace(' ', '') in file.replace(' ', '') or 
                            any(word in file for word in music['title'].split() if len(word) > 2)):
                            
                            video_path = os.path.join(downloads_dir, file)
                            print(f"신청된 음악이 없어서 최신음악 재생을 시작합니다.")
                            print(f"최신음악 재생: {music['title']}")
                            self.current_music = music['title']
                            self.music_changed.emit(video_path)
                            return
                            
                # 매칭되는 파일이 없으면 첫 번째 mp4 파일 사용
                for file in files:
                    if file.endswith('.mp4'):
                        video_path = os.path.join(downloads_dir, file)
                        print(f"첫 번째 mp4 파일로 재생: {file}")
                        self.current_music = file
                        self.music_changed.emit(video_path)
                        return
                        
                print("재생할 mp4 파일을 찾을 수 없습니다.")
                            
        except Exception as e:
            print(f"최신 음악 로드 오류: {e}")
            import traceback
            traceback.print_exc()
    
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
        
        # 데이터베이스 경로 설정
        db_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "qr_music.db")
        self.db_monitor = DatabaseMonitor(db_path)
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
        """OpenCV 프레임을 QLabel에 고화질로 표시"""
        try:
            # BGR to RGB
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb_frame.shape
            bytes_per_line = ch * w
            
            # QImage 생성 (고화질 설정)
            qt_image = QImage(rgb_frame.data, w, h, bytes_per_line, QImage.Format_RGB888)
            
            # QLabel 크기에 맞게 고화질 스케일링
            label_size = self.video_label.size()
            scaled_image = qt_image.scaled(
                label_size, 
                Qt.KeepAspectRatio, 
                Qt.SmoothTransformation  # 고화질 변환
            )
            
            # QPixmap으로 변환하여 표시
            pixmap = QPixmap.fromImage(scaled_image)
            self.video_label.setPixmap(pixmap)
            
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

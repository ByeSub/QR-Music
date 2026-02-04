import sys
import os
import sqlite3
import json
import subprocess
import time
from PyQt6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QApplication, 
                            QLabel, QPushButton, QHBoxLayout)
from PyQt6.QtCore import QThread, pyqtSignal, QTimer, pyqtSlot, Qt
from PyQt6.QtGui import QFont, QPixmap, QPalette

class VideoPlayer(QThread):
    """외부 비디오 플레이어를 사용한 재생"""
    
    video_finished = pyqtSignal()
    
    def __init__(self):
        super().__init__()
        self.video_path = None
        self.player_process = None
        self.should_stop = False
    
    def play_video(self, video_path):
        """비디오 재생"""
        self.video_path = video_path
        self.should_stop = False
        if not self.isRunning():
            self.start()
    
    def stop_video(self):
        """비디오 재생 중지"""
        self.should_stop = True
        if self.player_process:
            try:
                self.player_process.terminate()
                self.player_process.wait(timeout=5)
            except:
                try:
                    self.player_process.kill()
                except:
                    pass
            self.player_process = None
    
    def run(self):
        """비디오 재생 실행"""
        if not self.video_path or not os.path.exists(self.video_path):
            return
            
        try:
            # VLC가 설치되어 있으면 VLC 사용
            vlc_paths = [
                r"C:\Program Files\VideoLAN\VLC\vlc.exe",
                r"C:\Program Files (x86)\VideoLAN\VLC\vlc.exe"
            ]
            
            vlc_path = None
            for path in vlc_paths:
                if os.path.exists(path):
                    vlc_path = path
                    break
            
            if vlc_path:
                # VLC로 재생 (전체화면, 루프)
                cmd = [
                    vlc_path,
                    self.video_path,
                    "--intf", "dummy",  # GUI 없음
                    "--fullscreen",     # 전체화면
                    "--loop",           # 루프
                    "--no-video-title-show"  # 제목 표시 안함
                ]
                print(f"VLC로 재생: {self.video_path}")
            else:
                # Windows Media Player로 재생
                cmd = ["wmplayer.exe", "/fullscreen", self.video_path]
                print(f"Windows Media Player로 재생: {self.video_path}")
            
            self.player_process = subprocess.Popen(cmd)
            
            # 프로세스가 종료될 때까지 대기
            while self.player_process and not self.should_stop:
                if self.player_process.poll() is not None:
                    break
                self.msleep(1000)
            
            if not self.should_stop:
                self.video_finished.emit()
                
        except Exception as e:
            print(f"비디오 재생 오류: {e}")
            # 기본 시스템 플레이어로 재생
            try:
                os.startfile(self.video_path)
                print(f"기본 플레이어로 재생: {self.video_path}")
            except Exception as e2:
                print(f"기본 플레이어 재생 실패: {e2}")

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
        
        self.video_player = VideoPlayer()
        self.video_player.video_finished.connect(self.on_video_finished)
        
        self.load_latest_music_list()
        self.setup_ui()
        self.setup_database_monitor()
        
    def setup_ui(self):
        """UI 초기화"""
        self.setWindowTitle("QR Music Player - 출력창")
        self.setGeometry(100, 100, 1280, 720)
        self.setStyleSheet("background-color: black;")
        
        # 중앙 위젯
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)
        layout.setContentsMargins(50, 50, 50, 50)
        
        # 현재 재생 정보 표시
        self.info_label = QLabel("🎵 음악 요청을 기다리는 중...")
        self.info_label.setStyleSheet("""
            QLabel {
                color: white;
                font-size: 32px;
                font-weight: bold;
                text-align: center;
                padding: 20px;
                border: 2px solid #444;
                border-radius: 10px;
                background: rgba(255, 255, 255, 0.1);
            }
        """)
        self.info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.info_label)
        
        # 상태 표시
        self.status_label = QLabel("곧 최신 인기 뮤직비디오가 재생됩니다")
        self.status_label.setStyleSheet("""
            QLabel {
                color: #ccc;
                font-size: 18px;
                text-align: center;
                padding: 10px;
            }
        """)
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.status_label)
        
        # 재생 제어 버튼들
        button_layout = QHBoxLayout()
        
        self.play_button = QPushButton("▶ 재생")
        self.stop_button = QPushButton("⏹ 정지")
        
        for btn in [self.play_button, self.stop_button]:
            btn.setStyleSheet("""
                QPushButton {
                    background: #333;
                    color: white;
                    border: 1px solid #555;
                    border-radius: 5px;
                    padding: 10px 20px;
                    font-size: 16px;
                }
                QPushButton:hover {
                    background: #555;
                }
                QPushButton:pressed {
                    background: #222;
                }
            """)
        
        self.play_button.clicked.connect(self.manual_play)
        self.stop_button.clicked.connect(self.manual_stop)
        
        button_layout.addWidget(self.play_button)
        button_layout.addWidget(self.stop_button)
        layout.addLayout(button_layout)
        
        # 자동 재생 타이머 설정
        self.auto_play_timer = QTimer()
        self.auto_play_timer.timeout.connect(self.start_latest_music_playback)
        self.auto_play_timer.setSingleShot(True)
        self.auto_play_timer.start(3000)  # 3초 후 시작
        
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
        self.video_player.stop_video()
        
        self.info_label.setText(f"🎤 신청곡: {song_info['title']}")
        self.status_label.setText(f"아티스트: {song_info['artist']}")
        
        print(f"신청곡 재생: {song_info['title']} - {song_info['artist']}")
        # YouTube는 기본 브라우저로 열기
        self.open_youtube(song_info['youtube_url'])
    
    def start_latest_music_playback(self):
        """최신음악 자동 재생 시작"""
        if not self.current_song and self.latest_music_list:
            print("최신음악 자동 재생 시작")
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
            self.info_label.setText(f"🎵 최신 인기곡: {music['title']}")
            self.status_label.setText(f"아티스트: {music['artist']}")
            
            print(f"최신음악 재생: {music['title']} - {music['artist']}")
            self.video_player.play_video(local_path)
            
            self.current_latest_index += 1
            
    @pyqtSlot()
    def on_video_finished(self):
        """비디오 재생 완료 시"""
        if self.is_playing_latest_music and not self.current_song:
            # 다음 곡으로
            QTimer.singleShot(2000, self.play_next_latest_music)
    
    def manual_play(self):
        """수동 재생"""
        if self.latest_music_list:
            music = self.latest_music_list[0]  # 첫 번째 곡 재생
            local_path = music.get('local_path')
            if local_path and os.path.exists(local_path):
                self.video_player.play_video(local_path)
                self.info_label.setText(f"🎵 재생 중: {music['title']}")
    
    def manual_stop(self):
        """수동 정지"""
        self.video_player.stop_video()
        self.info_label.setText("⏹ 재생 중지됨")
    
    def open_youtube(self, youtube_url):
        """YouTube를 기본 브라우저로 열기"""
        try:
            os.startfile(youtube_url)
        except:
            pass
    
    def closeEvent(self, event):
        """창 닫기"""
        self.video_player.stop_video()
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

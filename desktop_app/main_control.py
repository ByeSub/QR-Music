import sys
import os
import json
import sqlite3
import subprocess
import threading
from typing import Optional, Dict, Any
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QLineEdit, QColorDialog, QSlider, QComboBox, 
    QGroupBox, QGridLayout, QListWidget, QListWidgetItem, QMessageBox,
    QSpinBox, QCheckBox, QTextEdit, QTabWidget, QFrame, QSplitter,
    QStatusBar, QProgressBar, QTextBrowser, QScrollArea, QMenuBar,
    QMenu, QFileDialog, QInputDialog, QTableWidget, QTableWidgetItem,
    QHeaderView, QProgressDialog
)
from PyQt5.QtCore import (
    Qt, QTimer, QThread, pyqtSignal, pyqtSlot, QProcess
)
from PyQt5.QtGui import (
    QColor, QFont, QPalette, QPixmap, QIcon, QTextCursor
)

# 상위 디렉토리를 Python 경로에 추가
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 비디오 다운로더 import
try:
    from utils.video_downloader import VideoManager
    from utils.loading_dialog import LoadingDialog, StartupLoader, ShutdownLoader
except ImportError:
    VideoManager = None
    LoadingDialog = None
    StartupLoader = None
    ShutdownLoader = None
    print("Warning: Some utilities not available")

class ServerManager(QThread):
    """웹서버 관리 스레드"""
    
    server_started = pyqtSignal(str)  # 서버 시작됨 (URL)
    server_stopped = pyqtSignal()     # 서버 중지됨
    server_error = pyqtSignal(str)    # 서버 오류
    log_message = pyqtSignal(str)     # 로그 메시지
    
    def __init__(self):
        super().__init__()
        self.server_process = None
        self.is_running = False
        self.server_port = 5555
        
    def start_server(self, port=5555):
        """웹서버 시작"""
        self.server_port = port
        try:
            if self.server_process and self.server_process.poll() is None:
                self.log_message.emit("서버가 이미 실행 중입니다.")
                return
            
            # Python 스크립트 경로
            script_path = os.path.join(os.path.dirname(__file__), '..', 'backend', 'web_server.py')
            script_path = os.path.abspath(script_path)
            
            # 서버 프로세스 시작
            self.server_process = subprocess.Popen(
                [sys.executable, script_path],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                cwd=os.path.dirname(os.path.dirname(script_path))
            )
            
            self.is_running = True
            self.log_message.emit(f"웹서버 시작 중... (포트: {port})")
            
            # 서버 출력 모니터링
            threading.Thread(target=self._monitor_server_output, daemon=True).start()
            
            # 서버 시작 완료 시그널
            self.server_started.emit(f"http://localhost:{port}")
            
        except Exception as e:
            self.server_error.emit(f"서버 시작 실패: {e}")
            self.is_running = False
    
    def stop_server(self):
        """웹서버 중지"""
        try:
            if self.server_process and self.server_process.poll() is None:
                self.server_process.terminate()
                self.server_process.wait(timeout=5)
                self.log_message.emit("웹서버가 중지되었습니다.")
            
            self.is_running = False
            self.server_stopped.emit()
            
        except Exception as e:
            self.server_error.emit(f"서버 중지 실패: {e}")
    
    def _monitor_server_output(self):
        """서버 출력 모니터링"""
        if not self.server_process:
            return
            
        try:
            for line in iter(self.server_process.stdout.readline, ''):
                if line:
                    self.log_message.emit(line.strip())
                if self.server_process.poll() is not None:
                    break
        except Exception as e:
            self.log_message.emit(f"서버 출력 모니터링 오류: {e}")

class DatabaseMonitor(QThread):
    """데이터베이스 변경사항을 모니터링하는 스레드"""
    
    songs_updated = pyqtSignal(list)
    current_song_changed = pyqtSignal(dict)
    
    def __init__(self):
        super().__init__()
        self.running = True
        self.last_song_count = 0
        self.last_song_id = None
        self.db_path = os.path.join(os.path.dirname(__file__), '..', 'database', 'music_system.db')
        
    def run(self):
        """데이터베이스를 주기적으로 확인"""
        while self.running:
            try:
                if os.path.exists(self.db_path):
                    conn = sqlite3.connect(self.db_path)
                    cursor = conn.cursor()
                    
                    # 곡 목록 변경 확인
                    cursor.execute("SELECT COUNT(*) FROM song_requests")
                    song_count = cursor.fetchone()[0]
                    
                    if song_count != self.last_song_count:
                        self.last_song_count = song_count
                        self.load_songs()
                    
                    # 현재 재생곡 변경 확인
                    cursor.execute("SELECT value FROM admin_settings WHERE key = 'current_playing_id'")
                    result = cursor.fetchone()
                    
                    if result and result[0] != str(self.last_song_id):
                        self.last_song_id = result[0]
                        
                        if result[0] and result[0] != 'null':
                            cursor.execute("""
                                SELECT id, title, artist, youtube_url, requester_name
                                FROM song_requests 
                                WHERE id = ?
                            """, (result[0],))
                            song_data = cursor.fetchone()
                            
                            if song_data:
                                song_info = {
                                    'id': song_data[0],
                                    'title': song_data[1],
                                    'artist': song_data[2],
                                    'youtube_url': song_data[3],
                                    'requester_name': song_data[4]
                                }
                                self.current_song_changed.emit(song_info)
                    
                    conn.close()
                    
            except Exception as e:
                print(f"데이터베이스 모니터링 오류: {e}")
                
            self.msleep(2000)  # 2초마다 확인
    
    def load_songs(self):
        """모든 곡 목록 로드"""
        try:
            conn = sqlite3.connect(self.db_path)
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
            self.songs_updated.emit(songs)
            
        except Exception as e:
            print(f"곡 목록 로드 실패: {e}")
    
    def stop(self):
        """스레드 종료"""
        self.running = False

class OverlaySettingsWidget(QWidget):
    """텍스트 오버레이 설정 위젯"""
    
    def __init__(self):
        super().__init__()
        self.setup_ui()
        self.load_settings()
        
    def setup_ui(self):
        """UI 설정"""
        layout = QVBoxLayout(self)
        
        # 텍스트 오버레이 설정 그룹
        text_group = QGroupBox("텍스트 오버레이 설정")
        text_layout = QGridLayout(text_group)
        
        # 위치 X (%)
        text_layout.addWidget(QLabel("위치 X:"), 0, 0)
        self.x_slider = QSlider(Qt.Orientation.Horizontal)
        self.x_slider.setRange(0, 100)
        self.x_slider.setValue(50)
        text_layout.addWidget(self.x_slider, 0, 1)
        self.x_label = QLabel("50%")
        text_layout.addWidget(self.x_label, 0, 2)
        
        # 위치 Y (%)
        text_layout.addWidget(QLabel("위치 Y:"), 1, 0)
        self.y_slider = QSlider(Qt.Orientation.Horizontal)
        self.y_slider.setRange(0, 100)
        self.y_slider.setValue(90)
        text_layout.addWidget(self.y_slider, 1, 1)
        self.y_label = QLabel("90%")
        text_layout.addWidget(self.y_label, 1, 2)
        
        # 글자 크기
        text_layout.addWidget(QLabel("글자 크기:"), 2, 0)
        self.font_size_spin = QSpinBox()
        self.font_size_spin.setRange(12, 72)
        self.font_size_spin.setValue(32)
        self.font_size_spin.setSuffix("px")
        text_layout.addWidget(self.font_size_spin, 2, 1, 1, 2)
        
        # 글자 색상
        text_layout.addWidget(QLabel("글자 색상:"), 3, 0)
        self.text_color_btn = QPushButton()
        self.text_color_btn.setFixedSize(50, 30)
        self.text_color_btn.setStyleSheet("background-color: #FFFFFF; border: 1px solid black;")
        self.text_color_btn.clicked.connect(self.choose_text_color)
        text_layout.addWidget(self.text_color_btn, 3, 1)
        self.text_color = QColor("#FFFFFF")
        
        # 배경 색상
        text_layout.addWidget(QLabel("배경 색상:"), 4, 0)
        self.bg_color_btn = QPushButton()
        self.bg_color_btn.setFixedSize(50, 30)
        self.bg_color_btn.setStyleSheet("background-color: #000000B4; border: 1px solid black;")
        self.bg_color_btn.clicked.connect(self.choose_bg_color)
        text_layout.addWidget(self.bg_color_btn, 4, 1)
        self.bg_color = QColor("#000000B4")
        
        # 투명도
        text_layout.addWidget(QLabel("배경 투명도:"), 5, 0)
        self.opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self.opacity_slider.setRange(0, 255)
        self.opacity_slider.setValue(180)
        text_layout.addWidget(self.opacity_slider, 5, 1)
        self.opacity_label = QLabel("70%")
        text_layout.addWidget(self.opacity_label, 5, 2)
        
        layout.addWidget(text_group)
        
        # 버튼
        button_layout = QHBoxLayout()
        
        self.apply_btn = QPushButton("설정 적용")
        self.apply_btn.clicked.connect(self.apply_settings)
        self.apply_btn.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border: none;
                padding: 8px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
        """)
        button_layout.addWidget(self.apply_btn)
        
        layout.addLayout(button_layout)
        
        # 시그널 연결
        self.x_slider.valueChanged.connect(lambda v: self.x_label.setText(f"{v}%"))
        self.y_slider.valueChanged.connect(lambda v: self.y_label.setText(f"{v}%"))
        self.opacity_slider.valueChanged.connect(lambda v: self.opacity_label.setText(f"{int(v/255*100)}%"))
        
    def choose_text_color(self):
        """텍스트 색상 선택"""
        color = QColorDialog.getColor(self.text_color, self)
        if color.isValid():
            self.text_color = color
            self.text_color_btn.setStyleSheet(f"background-color: {color.name()}; border: 1px solid black;")
    
    def choose_bg_color(self):
        """배경 색상 선택"""
        color = QColorDialog.getColor(self.bg_color, self)
        if color.isValid():
            self.bg_color = color
            self.bg_color_btn.setStyleSheet(f"background-color: {color.name()}; border: 1px solid black;")
    
    def load_settings(self):
        """설정 파일에서 로드"""
        try:
            config_path = os.path.join(os.path.dirname(__file__), '..', 'config', 'settings.json')
            if os.path.exists(config_path):
                with open(config_path, 'r', encoding='utf-8') as f:
                    settings = json.load(f)
                    overlay = settings.get('overlay', {})
                    
                    self.x_slider.setValue(overlay.get('x_position', 50))
                    self.y_slider.setValue(overlay.get('y_position', 90))
                    self.font_size_spin.setValue(overlay.get('font_size', 32))
                    
                    text_color = overlay.get('text_color', '#FFFFFF')
                    self.text_color = QColor(text_color)
                    self.text_color_btn.setStyleSheet(f"background-color: {text_color}; border: 1px solid black;")
                    
                    bg_color = overlay.get('background_color', '#000000B4')
                    self.bg_color = QColor(bg_color)
                    self.bg_color_btn.setStyleSheet(f"background-color: {self.bg_color.name()}; border: 1px solid black;")
                    self.opacity_slider.setValue(self.bg_color.alpha())
                    
        except Exception as e:
            print(f"설정 로드 실패: {e}")
    
    def apply_settings(self):
        """설정 적용"""
        try:
            bg_color = QColor(self.bg_color)
            bg_color.setAlpha(self.opacity_slider.value())
            
            settings = {
                'overlay': {
                    'x_position': self.x_slider.value(),
                    'y_position': self.y_slider.value(),
                    'font_size': self.font_size_spin.value(),
                    'text_color': self.text_color.name(),
                    'background_color': bg_color.name(QColor.NameFormat.HexArgb)
                }
            }
            
            config_path = os.path.join(os.path.dirname(__file__), '..', 'config', 'settings.json')
            os.makedirs(os.path.dirname(config_path), exist_ok=True)
            
            with open(config_path, 'w', encoding='utf-8') as f:
                json.dump(settings, f, ensure_ascii=False, indent=2)
                
            QMessageBox.information(self, "설정 적용", "오버레이 설정이 적용되었습니다.")
            
        except Exception as e:
            QMessageBox.critical(self, "설정 오류", f"설정 적용 실패: {e}")

class SongListWidget(QWidget):
    """곡 목록 관리 위젯"""
    
    def __init__(self):
        super().__init__()
        self.songs = []
        self.setup_ui()
        
    def setup_ui(self):
        """UI 설정 - 다크 테마"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        
        # 상단 정보
        info_layout = QHBoxLayout()
        self.song_count_label = QLabel("총 곡 수: 0")
        self.song_count_label.setStyleSheet("color: #ffffff; font-weight: bold;")
        self.current_song_label = QLabel("현재 재생: 없음")
        self.current_song_label.setStyleSheet("color: #ffffff; font-weight: bold;")
        info_layout.addWidget(self.song_count_label)
        info_layout.addStretch()
        info_layout.addWidget(self.current_song_label)
        layout.addLayout(info_layout)
        
        # 곡 목록
        self.song_list = QListWidget()
        self.song_list.setStyleSheet("""
            QListWidget {
                border: 1px solid #3e3e42;
                background-color: #1e1e1e;
                color: #cccccc;
                border-radius: 4px;
                padding: 5px;
            }
            QListWidget::item {
                padding: 8px;
                border-bottom: 1px solid #3e3e42;
            }
            QListWidget::item:selected {
                background-color: #383838;
                color: #ffffff;
            }
            QListWidget::item:hover {
                background-color: #2d2d30;
            }
        """)
        self.song_list.itemDoubleClicked.connect(self.on_song_double_clicked)
        layout.addWidget(self.song_list)
        
        # 하단 컨트롤
        control_layout = QHBoxLayout()
        
        self.play_btn = QPushButton("재생")
        self.play_btn.clicked.connect(self.play_selected_song)
        self.play_btn.setStyleSheet("""
            QPushButton {
                background-color: #0e639c;
                color: #ffffff;
                border: 1px solid #1177bb;
                padding: 8px 16px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #1177bb;
            }
            QPushButton:pressed {
                background-color: #094771;
            }
        """)
        control_layout.addWidget(self.play_btn)
        
        self.delete_btn = QPushButton("삭제")
        self.delete_btn.clicked.connect(self.delete_selected_song)
        self.delete_btn.setStyleSheet("""
            QPushButton {
                background-color: #e74856;
                color: #ffffff;
                border: 1px solid #ff5566;
                padding: 8px 16px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #ff5566;
            }
            QPushButton:pressed {
                background-color: #cc3344;
            }
        """)
        control_layout.addWidget(self.delete_btn)
        
        self.clear_all_btn = QPushButton("전체 삭제")
        self.clear_all_btn.clicked.connect(self.clear_all_songs)
        self.clear_all_btn.setStyleSheet("""
            QPushButton {
                background-color: #e74856;
                color: #ffffff;
                border: 1px solid #ff5566;
                padding: 8px 16px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #ff5566;
            }
            QPushButton:pressed {
                background-color: #cc3344;
            }
        """)
        control_layout.addWidget(self.clear_all_btn)
        
        layout.addLayout(control_layout)
    
    def update_songs(self, songs):
        """곡 목록 업데이트"""
        self.songs = songs
        self.song_list.clear()
        
        for song in songs:
            item_text = f"[{song['status'].upper()}] {song['title']} - {song['artist']} (신청자: {song['requester_name']})"
            item = QListWidgetItem(item_text)
            item.setData(Qt.ItemDataRole.UserRole, song['id'])
            
            # 상태별 다크 테마 색상
            if song['status'] == 'playing':
                item.setBackground(QColor("#0e639c"))  # 파란색
                item.setForeground(QColor("#ffffff"))  # 흰색 텍스트
            elif song['status'] == 'pending':
                item.setBackground(QColor("#2d2d30"))  # 어두운 회색
                item.setForeground(QColor("#cccccc"))  # 연한 회색 텍스트
            elif song['status'] == 'completed':
                item.setBackground(QColor("#555555"))  # 중간 회색
                item.setForeground(QColor("#999999"))  # 회색 텍스트
                
            self.song_list.addItem(item)
        
        self.song_count_label.setText(f"총 곡 수: {len(songs)}")
    
    def update_current_song(self, song_info):
        """현재 재생곡 업데이트"""
        self.current_song_label.setText(f"현재 재생: {song_info['title']} - {song_info['artist']}")
    
    def on_song_double_clicked(self, item):
        """곡 더블클릭시 재생"""
        self.play_selected_song()
    
    def play_selected_song(self):
        """선택된 곡 재생"""
        current_item = self.song_list.currentItem()
        if current_item:
            song_id = current_item.data(Qt.ItemDataRole.UserRole)
            self.set_current_playing(song_id)
    
    def delete_selected_song(self):
        """선택된 곡 삭제"""
        current_item = self.song_list.currentItem()
        if current_item:
            song_id = current_item.data(Qt.ItemDataRole.UserRole)
            
            reply = QMessageBox.question(self, "곡 삭제", 
                                       "선택된 곡을 삭제하시겠습니까?",
                                       QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            
            if reply == QMessageBox.StandardButton.Yes:
                self.delete_song(song_id)
    
    def clear_all_songs(self):
        """모든 곡 삭제"""
        reply = QMessageBox.question(self, "전체 삭제", 
                                   "모든 곡을 삭제하시겠습니까?",
                                   QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        
        if reply == QMessageBox.StandardButton.Yes:
            for song in self.songs:
                self.delete_song(song['id'])
    
    def set_current_playing(self, song_id):
        """현재 재생곡 설정"""
        try:
            db_path = os.path.join(os.path.dirname(__file__), '..', 'database', 'music_system.db')
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            cursor.execute("""
                INSERT OR REPLACE INTO admin_settings (key, value) 
                VALUES ('current_playing_id', ?)
            """, (str(song_id),))
            
            cursor.execute("""
                UPDATE song_requests 
                SET status = 'playing' 
                WHERE id = ?
            """, (song_id,))
            
            conn.commit()
            conn.close()
            
        except Exception as e:
            QMessageBox.critical(self, "오류", f"곡 재생 설정 실패: {e}")
    
    def delete_song(self, song_id):
        """곡 삭제"""
        try:
            db_path = os.path.join(os.path.dirname(__file__), '..', 'database', 'music_system.db')
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            cursor.execute("DELETE FROM song_requests WHERE id = ?", (song_id,))
            
            conn.commit()
            conn.close()
            
        except Exception as e:
            QMessageBox.critical(self, "오류", f"곡 삭제 실패: {e}")

class MainControlWindow(QMainWindow):
    """메인 통합 관리창"""
    
    def __init__(self):
        super().__init__()
        
        # 로딩창 표시
        if LoadingDialog and StartupLoader:
            self.show_startup_loading()
        else:
            self.initialize_app()
    
    def show_startup_loading(self):
        """시작 로딩창 표시"""
        self.loading_dialog = LoadingDialog(None, "QR Music System 시작", "시스템을 초기화하는 중입니다...")
        self.loading_dialog.show()
        
        # 로딩 스레드 시작
        self.startup_loader = StartupLoader()
        self.startup_loader.progress_update.connect(self.loading_dialog.update_message)
        self.startup_loader.finished.connect(self.on_startup_finished)
        self.startup_loader.start()
    
    def on_startup_finished(self):
        """시작 로딩 완료"""
        self.loading_dialog.close()
        self.initialize_app()
        self.show()
    
    def initialize_app(self):
        """앱 초기화"""
    def initialize_app(self):
        """앱 초기화"""
        self.player_process = None
        self.latest_music_list = []  # 최신음악 목록
        self.auto_play_timer = QTimer()  # 자동재생 타이머
        self.auto_play_timer.timeout.connect(self.check_and_play_latest)
        self.current_auto_playing = False  # 자동재생 중인지 확인
        
        # 메인 윈도우 스타일 설정 (다크 테마)
        self.setStyleSheet("""
            QMainWindow {
                background-color: #1e1e1e;
                color: #cccccc;
            }
            QWidget {
                background-color: #1e1e1e;
                color: #cccccc;
            }
            QLabel {
                color: #cccccc;
            }
            QMenuBar {
                background-color: #2d2d30;
                color: #cccccc;
                border-bottom: 1px solid #3e3e42;
            }
            QMenuBar::item {
                background-color: transparent;
                padding: 4px 8px;
                color: #cccccc;
            }
            QMenuBar::item:selected {
                background-color: #383838;
                color: #ffffff;
            }
            QMenu {
                background-color: #2d2d30;
                color: #cccccc;
                border: 1px solid #3e3e42;
            }
            QMenu::item:selected {
                background-color: #383838;
                color: #ffffff;
            }
            QInputDialog {
                background-color: #2d2d30;
                color: #cccccc;
            }
            QLineEdit {
                background-color: #383838;
                color: #ffffff;
                border: 1px solid #3e3e42;
                padding: 4px;
                border-radius: 3px;
            }
        """)
        
        # 비디오 매니저 초기화
        self.video_manager = VideoManager() if VideoManager else None
        if self.video_manager:
            # 다운로드 진행률 시그널 연결
            self.video_manager.downloader.download_progress.connect(self.on_download_progress)
            self.video_manager.downloader.download_completed.connect(self.on_download_completed)
            self.video_manager.downloader.download_error.connect(self.on_download_error)
        
        # 설정 파일 경로
        self.latest_music_config_path = os.path.join(
            os.path.dirname(__file__), '..', 'config', 'latest_music.json'
        )
        
        # 최신음악 목록 로드
        self.load_latest_music_config()
        
        self.setup_ui()
        self.setup_managers()
    
    def create_control_card(self, title: str) -> QGroupBox:
        """완전히 심플한 흑백 카드 생성"""
        card = QGroupBox(title)
        card.setStyleSheet("""
            QGroupBox {
                font-size: 14px;
                font-weight: bold;
                color: #000000;
                border: 1px solid #cccccc;
                border-radius: 4px;
                margin-top: 12px;
                padding: 15px;
                background-color: #ffffff;
                min-width: 200px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 15px;
                padding: 4px 8px;
                background-color: #f0f0f0;
                color: #000000;
                border: 1px solid #cccccc;
                border-radius: 3px;
                font-size: 12px;
            }
        """)
        
        layout = QVBoxLayout(card)
        layout.setSpacing(8)
        return card
    
    def create_modern_button(self, text: str) -> QPushButton:
        """완전히 심플한 흑백 버튼 생성"""
        button = QPushButton(text)
        button.setStyleSheet("""
            QPushButton {
                background-color: #f0f0f0;
                color: #000000;
                border: 1px solid #cccccc;
                padding: 8px 12px;
                border-radius: 3px;
                font-weight: normal;
                font-size: 13px;
                min-height: 25px;
            }
            QPushButton:hover {
                background-color: #e0e0e0;
                border-color: #999999;
            }
            QPushButton:pressed {
                background-color: #d0d0d0;
            }
            QPushButton:disabled {
                background-color: #f8f8f8;
                color: #999999;
                border-color: #e0e0e0;
            }
        """)
        return button
        
    def setup_menubar(self):
        """메뉴바 설정"""
        menubar = self.menuBar()
        
        # 파일 메뉴
        file_menu = menubar.addMenu('파일(&F)')
        
        # 최신음악 관리 액션
        latest_music_action = file_menu.addAction('최신음악 관리(&L)')
        latest_music_action.triggered.connect(self.open_latest_music_manager)
        
        file_menu.addSeparator()
        
        # 종료 액션
        exit_action = file_menu.addAction('종료(&X)')
        exit_action.triggered.connect(self.close)
        
        # 도구 메뉴
        tools_menu = menubar.addMenu('도구(&T)')
        
        # 설정 액션
        settings_action = tools_menu.addAction('시스템 설정(&S)')
        settings_action.triggered.connect(self.show_settings)
        
        # 로그 보기 액션
        log_action = tools_menu.addAction('로그 보기(&L)')
        log_action.triggered.connect(self.show_logs)
        
        # 도움말 메뉴
        help_menu = menubar.addMenu('도움말(&H)')
        
        # 정보 액션
        about_action = help_menu.addAction('프로그램 정보(&A)')
        about_action.triggered.connect(self.show_about)
        
    def setup_ui(self):
        """UI 초기화 - 3단 구조 (왼쪽 트리, 중앙 메인, 오른쪽 사이드바)"""
        self.setWindowTitle("QR Music System - 관리자")
        self.setGeometry(100, 100, 1400, 900)
        
        # 메뉴바 설정
        self.setup_menubar()
        
        # 중앙 위젯
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # 메인 수평 레이아웃 (3단 구조)
        main_layout = QHBoxLayout(central_widget)
        main_layout.setSpacing(0)
        main_layout.setContentsMargins(0, 0, 0, 0)
        
        # 왼쪽 패널 (폴더 트리 스타일)
        left_panel = QWidget()
        left_panel.setFixedWidth(250)
        left_panel.setStyleSheet("""
            QWidget {
                background-color: #2d2d30;
                border-right: 1px solid #3e3e42;
            }
        """)
        
        left_layout = QVBoxLayout(left_panel)
        left_layout.setSpacing(5)
        left_layout.setContentsMargins(10, 10, 10, 10)
        
        # 왼쪽 패널 제목
        left_title = QLabel("시스템 제어")
        left_title.setStyleSheet("""
            QLabel {
                color: #cccccc;
                font-size: 14px;
                font-weight: bold;
                padding: 10px 5px;
                border-bottom: 1px solid #3e3e42;
                margin-bottom: 10px;
            }
        """)
        left_layout.addWidget(left_title)
        
        # 서버 제어 섹션
        server_section = self.create_tree_section("웹서버", [
            ("시작", lambda: self.start_server()),
            ("중지", lambda: self.stop_server()),
            ("브라우저 열기", lambda: self.open_in_browser())
        ])
        left_layout.addWidget(server_section)
        
        # 출력창 제어 섹션
        player_section = self.create_tree_section("출력창", [
            ("열기", lambda: self.open_player()),
            ("닫기", lambda: self.close_player())
        ])
        left_layout.addWidget(player_section)
        
        left_layout.addStretch()
        
        # 상태 표시
        self.server_status_label = QLabel("서버: 중지됨")
        self.server_status_label.setStyleSheet("""
            QLabel {
                color: #cccccc;
                font-size: 11px;
                padding: 5px;
                background-color: #383838;
                border-radius: 3px;
            }
        """)
        left_layout.addWidget(self.server_status_label)
        
        self.player_status_label = QLabel("출력창: 닫힘")
        self.player_status_label.setStyleSheet("""
            QLabel {
                color: #cccccc;
                font-size: 11px;
                padding: 5px;
                background-color: #383838;
                border-radius: 3px;
            }
        """)
        left_layout.addWidget(self.player_status_label)
        
        main_layout.addWidget(left_panel)
        
        # 중앙 패널 (메인 콘텐츠)
        center_panel = QWidget()
        center_panel.setStyleSheet("""
            QWidget {
                background-color: #1e1e1e;
            }
        """)
        
        center_layout = QVBoxLayout(center_panel)
        center_layout.setSpacing(10)
        center_layout.setContentsMargins(15, 15, 15, 15)
        
        # 탭 위젯 (다크 테마)
        tab_widget = QTabWidget()
        tab_widget.setStyleSheet("""
            QTabWidget::pane {
                border: 1px solid #3e3e42;
                background-color: #252526;
                border-radius: 4px;
            }
            QTabWidget::tab-bar {
                alignment: center;
            }
            QTabBar::tab {
                background-color: #2d2d30;
                color: #cccccc;
                border: 1px solid #3e3e42;
                border-bottom: none;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
                padding: 10px 20px;
                margin-right: 2px;
                font-weight: bold;
                font-size: 13px;
                min-width: 100px;
            }
            QTabBar::tab:selected {
                background-color: #252526;
                color: #ffffff;
                border-color: #3e3e42;
                border-bottom: 1px solid #252526;
            }
            QTabBar::tab:hover:!selected {
                background-color: #383838;
            }
        """)
        
        # 곡 관리 탭
        self.song_list_widget = SongListWidget()
        tab_widget.addTab(self.song_list_widget, "곡 목록 관리")
        
        # 최신음악 관리 탭
        self.latest_music_widget = self.create_latest_music_widget()
        tab_widget.addTab(self.latest_music_widget, "최신음악 관리")
        
        # 오버레이 설정 탭
        self.overlay_widget = OverlaySettingsWidget()
        tab_widget.addTab(self.overlay_widget, "텍스트 오버레이 설정")
        
        # 시스템 로그 탭
        log_widget = QWidget()
        log_layout = QVBoxLayout(log_widget)
        log_layout.setSpacing(10)
        
        # 로그 헤더
        log_header = QLabel("시스템 로그")
        log_header.setStyleSheet("""
            QLabel {
                font-size: 16px;
                font-weight: bold;
                color: #ffffff;
                padding: 15px;
                background-color: #2d2d30;
                border: 1px solid #3e3e42;
                border-radius: 4px;
                margin-bottom: 10px;
            }
        """)
        log_layout.addWidget(log_header)
        
        self.log_browser = QTextBrowser()
        self.log_browser.setStyleSheet("""
            QTextBrowser {
                border: 1px solid #3e3e42;
                border-radius: 4px;
                padding: 10px;
                background-color: #1e1e1e;
                font-family: 'Consolas', 'Monaco', monospace;
                font-size: 12px;
                line-height: 1.4;
                color: #cccccc;
            }
        """)
        log_layout.addWidget(self.log_browser)
        
        log_clear_btn = self.create_dark_button("로그 지우기")
        log_clear_btn.clicked.connect(self.log_browser.clear)
        log_layout.addWidget(log_clear_btn)
        
        tab_widget.addTab(log_widget, "시스템 로그")
        
        center_layout.addWidget(tab_widget)
        main_layout.addWidget(center_panel)
        
        # 오른쪽 패널 (사이드바)
        right_panel = QWidget()
        right_panel.setFixedWidth(300)
        right_panel.setStyleSheet("""
            QWidget {
                background-color: #252526;
                border-left: 1px solid #3e3e42;
            }
        """)
        
        right_layout = QVBoxLayout(right_panel)
        right_layout.setSpacing(10)
        right_layout.setContentsMargins(15, 15, 15, 15)
        
        # 오른쪽 패널 제목
        right_title = QLabel("실시간 정보")
        right_title.setStyleSheet("""
            QLabel {
                color: #ffffff;
                font-size: 14px;
                font-weight: bold;
                padding: 10px 5px;
                border-bottom: 1px solid #3e3e42;
                margin-bottom: 15px;
            }
        """)
        right_layout.addWidget(right_title)
        
        # 현재 재생 정보
        current_play_card = self.create_info_card("현재 재생")
        self.current_song_info = QLabel("재생 중인 곡이 없습니다")
        self.current_song_info.setStyleSheet("""
            QLabel {
                color: #cccccc;
                font-size: 12px;
                padding: 10px;
                background-color: #1e1e1e;
                border-radius: 4px;
                border: 1px solid #3e3e42;
            }
        """)
        self.current_song_info.setWordWrap(True)
        current_play_layout = current_play_card.layout()
        current_play_layout.addWidget(self.current_song_info)
        right_layout.addWidget(current_play_card)
        
        # 대기열 정보
        queue_card = self.create_info_card("대기열")
        self.queue_count_label = QLabel("대기 중인 곡: 0개")
        self.queue_count_label.setStyleSheet("""
            QLabel {
                color: #cccccc;
                font-size: 12px;
                padding: 10px;
                background-color: #1e1e1e;
                border-radius: 4px;
                border: 1px solid #3e3e42;
            }
        """)
        queue_layout = queue_card.layout()
        queue_layout.addWidget(self.queue_count_label)
        right_layout.addWidget(queue_card)
        
        # 시스템 상태
        system_card = self.create_info_card("시스템 상태")
        self.system_status_label = QLabel("시스템 대기 중")
        self.system_status_label.setStyleSheet("""
            QLabel {
                color: #cccccc;
                font-size: 12px;
                padding: 10px;
                background-color: #1e1e1e;
                border-radius: 4px;
                border: 1px solid #3e3e42;
            }
        """)
        system_layout = system_card.layout()
        system_layout.addWidget(self.system_status_label)
        right_layout.addWidget(system_card)
        
        right_layout.addStretch()
        
        main_layout.addWidget(right_panel)
    
    def create_tree_section(self, title: str, items: list) -> QWidget:
        """트리 스타일 섹션 생성"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(2)
        layout.setContentsMargins(0, 0, 0, 10)
        
        # 섹션 제목
        title_label = QLabel(f"▼ {title}")
        title_label.setStyleSheet("""
            QLabel {
                color: #ffffff;
                font-size: 12px;
                font-weight: bold;
                padding: 5px 0px;
            }
        """)
        layout.addWidget(title_label)
        
        # 섹션 아이템들
        for item_text, callback in items:
            item_btn = QPushButton(f"  • {item_text}")
            item_btn.setStyleSheet("""
                QPushButton {
                    background-color: transparent;
                    color: #cccccc;
                    border: none;
                    text-align: left;
                    padding: 5px 15px;
                    font-size: 11px;
                }
                QPushButton:hover {
                    background-color: #383838;
                    color: #ffffff;
                }
                QPushButton:pressed {
                    background-color: #404040;
                }
            """)
            item_btn.clicked.connect(callback)
            layout.addWidget(item_btn)
        
        return widget
    
    def create_info_card(self, title: str) -> QGroupBox:
        """정보 카드 생성"""
        card = QGroupBox(title)
        card.setStyleSheet("""
            QGroupBox {
                font-size: 12px;
                font-weight: bold;
                color: #ffffff;
                border: 1px solid #3e3e42;
                border-radius: 4px;
                margin-top: 12px;
                padding: 10px;
                background-color: #2d2d30;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 2px 6px;
                background-color: #2d2d30;
                color: #ffffff;
            }
        """)
        
        layout = QVBoxLayout(card)
        layout.setSpacing(5)
        return card
    
    def create_dark_button(self, text: str) -> QPushButton:
        """다크 테마 버튼 생성"""
        button = QPushButton(text)
        button.setStyleSheet("""
            QPushButton {
                background-color: #0e639c;
                color: #ffffff;
                border: 1px solid #1177bb;
                padding: 8px 12px;
                border-radius: 3px;
                font-weight: normal;
                font-size: 13px;
                min-height: 25px;
            }
            QPushButton:hover {
                background-color: #1177bb;
                border-color: #1385d1;
            }
            QPushButton:pressed {
                background-color: #094771;
            }
            QPushButton:disabled {
                background-color: #383838;
                color: #666666;
                border-color: #555555;
            }
        """)
        return button
    
    def create_latest_music_widget(self):
        """최신음악 관리 위젯 생성 - 다크 테마"""
        widget = QWidget()
        widget.setStyleSheet("""
            QWidget {
                background-color: #252526;
                color: #cccccc;
            }
        """)
        layout = QVBoxLayout(widget)
        layout.setSpacing(15)
        layout.setContentsMargins(15, 15, 15, 15)
        
        # 헤더
        header = QLabel("최신음악 관리")
        header.setStyleSheet("""
            QLabel {
                font-size: 18px;
                font-weight: bold;
                color: #ffffff;
                padding: 15px;
                background-color: #2d2d30;
                border-radius: 4px;
                border: 1px solid #3e3e42;
                margin-bottom: 10px;
            }
        """)
        layout.addWidget(header)
        
        # 상단 컨트롤 카드
        control_card = QGroupBox()
        control_card.setStyleSheet("""
            QGroupBox {
                background-color: #2d2d30;
                border: 1px solid #3e3e42;
                border-radius: 4px;
                padding: 15px;
                margin: 5px;
            }
        """)
        control_layout = QHBoxLayout(control_card)
        control_layout.setSpacing(15)
        
        add_btn = self.create_dark_button("YouTube 링크/재생목록 추가")
        add_btn.clicked.connect(self.add_latest_music)
        control_layout.addWidget(add_btn)
        
        remove_btn = QPushButton("선택 삭제")
        remove_btn.setStyleSheet("""
            QPushButton {
                background-color: #e74856;
                color: #ffffff;
                border: 1px solid #ff5566;
                padding: 8px 12px;
                border-radius: 3px;
                font-weight: normal;
                font-size: 13px;
                min-height: 25px;
            }
            QPushButton:hover {
                background-color: #ff5566;
            }
            QPushButton:pressed {
                background-color: #cc3344;
            }
        """)
        remove_btn.clicked.connect(self.remove_latest_music)
        control_layout.addWidget(remove_btn)
        
        control_layout.addStretch()
        
        # 자동재생 설정
        auto_play_container = QWidget()
        auto_play_container.setStyleSheet("""
            QWidget {
                background-color: #383838;
                border: 1px solid #3e3e42;
                border-radius: 4px;
                padding: 10px;
            }
        """)
        auto_play_layout = QHBoxLayout(auto_play_container)
        
        auto_play_icon = QLabel("♪")
        auto_play_icon.setStyleSheet("font-size: 16px; color: #ffffff; font-weight: bold;")
        auto_play_layout.addWidget(auto_play_icon)
        
        self.auto_play_checkbox = QCheckBox("신청곡이 없을 때 자동재생")
        self.auto_play_checkbox.setChecked(True)
        self.auto_play_checkbox.stateChanged.connect(self.toggle_auto_play)
        self.auto_play_checkbox.setStyleSheet("""
            QCheckBox {
                color: #ffffff;
                font-weight: bold;
                font-size: 13px;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border-radius: 3px;
                border: 2px solid #cccccc;
                background-color: #2d2d30;
            }
            QCheckBox::indicator:checked {
                background-color: #0e639c;
                border-color: #1177bb;
            }
        """)
        auto_play_layout.addWidget(self.auto_play_checkbox)
        
        control_layout.addWidget(auto_play_container)
        
        layout.addWidget(control_card)
        
        # 최신음악 목록 테이블
        self.latest_music_table = QTableWidget()
        self.latest_music_table.setColumnCount(4)
        self.latest_music_table.setHorizontalHeaderLabels(['제목', '아티스트', 'YouTube URL', '상태'])
        
        # 테이블 스타일링 - 다크 테마
        self.latest_music_table.setStyleSheet("""
            QTableWidget {
                gridline-color: #3e3e42;
                background-color: #1e1e1e;
                alternate-background-color: #2d2d30;
                border: 1px solid #3e3e42;
                border-radius: 4px;
                font-size: 13px;
                color: #cccccc;
            }
            QTableWidget::item {
                padding: 8px;
                border: none;
                color: #cccccc;
            }
            QTableWidget::item:selected {
                background-color: #383838;
                color: #ffffff;
            }
            QHeaderView::section {
                background-color: #2d2d30;
                color: #ffffff;
                font-weight: bold;
                font-size: 14px;
                padding: 10px;
                border: none;
                border-right: 1px solid #3e3e42;
                border-bottom: 1px solid #3e3e42;
            }
            QHeaderView::section:last {
                border-right: none;
            }
        """)
        
        # 테이블 설정
        self.latest_music_table.setAlternatingRowColors(True)
        self.latest_music_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        
        # 테이블 열 크기 조정
        header = self.latest_music_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)  # 제목
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)  # 아티스트
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)  # URL
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)  # 상태
        
        layout.addWidget(self.latest_music_table)
        
        # 하단 상태 카드
        status_card = QGroupBox()
        status_card.setStyleSheet("""
            QGroupBox {
                background-color: #2d2d30;
                border: 1px solid #3e3e42;
                border-radius: 4px;
                padding: 10px;
            }
        """)
        status_layout = QHBoxLayout(status_card)
        
        self.latest_music_status = QLabel("최신음악 목록: 0개")
        self.latest_music_status.setStyleSheet("""
            QLabel {
                color: #ffffff;
                font-weight: bold;
                font-size: 13px;
            }
        """)
        status_layout.addWidget(self.latest_music_status)
        
        status_layout.addStretch()
        
        self.current_auto_status = QLabel("자동재생: 대기 중")
        self.current_auto_status.setStyleSheet("""
            QLabel {
                font-weight: bold;
                color: #cccccc;
                font-size: 14px;
                padding: 6px 12px;
                background-color: #383838;
                border-radius: 4px;
                border: 1px solid #3e3e42;
            }
        """)
        status_layout.addWidget(self.current_auto_status)
        
        layout.addWidget(status_card)
        
        # 최신음악 목록 새로고침
        self.update_latest_music_table()
        
        return widget
    
    def add_latest_music(self):
        """최신음악 추가"""
        url, ok = QInputDialog.getText(self, '최신음악 추가', 'YouTube URL 또는 재생목록 URL을 입력하세요:')
        if ok and url:
            try:
                # YouTube URL 검증
                if not ('youtube.com' in url or 'youtu.be' in url):
                    QMessageBox.warning(self, "경고", "올바른 YouTube URL을 입력하세요.")
                    return
                
                if self.video_manager:
                    # 재생목록인지 확인
                    if self.video_manager.downloader.is_playlist_url(url):
                        self.process_playlist_simple(url)
                    else:
                        self.process_single_video(url)
                else:
                    # 수동 입력
                    video_id = self.extract_video_id_from_url(url)
                    if video_id:
                        self.manual_video_input(url, video_id)
                    
            except Exception as e:
                QMessageBox.critical(self, "오류", f"최신음악 추가 실패: {e}")
    
    def process_playlist_simple(self, playlist_url: str):
        """재생목록 처리 - 직접 동기 방식"""
        try:
            self.add_log(f"🎵 재생목록 처리 시작: {playlist_url}")
            self.add_log("📡 재생목록 정보를 가져오는 중...")
            
            # 직접 처리 (스레드 사용 안함)
            videos = self.video_manager.downloader.get_playlist_videos(playlist_url)
            
            if not videos or len(videos) == 0:
                self.add_log("❌ 재생목록에서 비디오를 찾을 수 없습니다.")
                QMessageBox.warning(self, "재생목록 오류", "재생목록에서 비디오를 찾을 수 없습니다.")
                return
            
            self.add_log(f"📋 {len(videos)}개 비디오 발견! 리스트에 추가 중...")
            
            added_count = 0
            skipped_count = 0
            
            for i, video_info in enumerate(videos):
                video_id = video_info.get('video_id')
                if not video_id:
                    continue
                
                title = video_info.get('title', 'Unknown')[:50]
                
                # 중복 확인
                already_exists = any(music.get('video_id') == video_id for music in self.latest_music_list)
                
                if not already_exists:
                    # 리스트에 추가
                    music_info = {
                        'title': video_info.get('title', ''),
                        'artist': video_info.get('uploader', ''),
                        'youtube_url': video_info.get('youtube_url', ''),
                        'video_id': video_id,
                        'status': '대기',
                        'duration': video_info.get('duration', 0),
                        'thumbnail': video_info.get('thumbnail', '')
                    }
                    
                    self.latest_music_list.append(music_info)
                    added_count += 1
                    
                    self.add_log(f"✅ [{i+1}/{len(videos)}] {title}")
                    
                    # UI 즉시 업데이트
                    self.update_latest_music_table()
                    QApplication.processEvents()  # UI 강제 갱신
                    
                    # 다운로드 큐에 추가
                    if self.video_manager:
                        self.video_manager.queue_download(
                            video_info.get('youtube_url', ''),
                            video_id,
                            video_info.get('title', ''),
                            video_info.get('uploader', '')
                        )
                else:
                    skipped_count += 1
                    self.add_log(f"⏭️ [{i+1}/{len(videos)}] 건너뜀: {title}")
            
            # 설정 저장
            self.save_latest_music_config()
            
            # 완료 메시지
            self.add_log(f"🎉 완료! {added_count}개 추가, {skipped_count}개 건너뜀")
            
            QMessageBox.information(
                self, "재생목록 추가 완료", 
                f"✅ {added_count}개의 비디오가 추가되었습니다!\n"
                f"⏭️ {skipped_count}개는 이미 존재하여 건너뛰었습니다."
            )
            
        except Exception as e:
            self.add_log(f"❌ 재생목록 처리 오류: {e}")
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "오류", f"재생목록 처리 중 오류가 발생했습니다:\n{e}")
    
    def add_videos_to_list(self, videos: list):
        """비디오들을 UI 리스트에 추가 (UI 스레드에서 실행)"""
        try:
            if not videos or len(videos) == 0:
                self.add_log("❌ 재생목록에서 비디오를 찾을 수 없습니다.")
                return
            
            self.add_log(f"📋 {len(videos)}개 비디오 발견, 리스트에 추가 중...")
            
            added_count = 0
            skipped_count = 0
            
            for i, video_info in enumerate(videos):
                video_id = video_info.get('video_id')
                if not video_id:
                    continue
                
                title = video_info.get('title', 'Unknown')[:50]
                
                # 중복 확인
                already_exists = any(music.get('video_id') == video_id for music in self.latest_music_list)
                
                if not already_exists:
                    # 리스트에 추가
                    music_info = {
                        'title': video_info.get('title', ''),
                        'artist': video_info.get('uploader', ''),
                        'youtube_url': video_info.get('youtube_url', ''),
                        'video_id': video_id,
                        'status': '대기',
                        'duration': video_info.get('duration', 0),
                        'thumbnail': video_info.get('thumbnail', '')
                    }
                    
                    self.latest_music_list.append(music_info)
                    added_count += 1
                    
                    self.add_log(f"✅ [{i+1}/{len(videos)}] {title}")
                    
                    # 다운로드 큐에 추가
                    if self.video_manager:
                        self.video_manager.queue_download(
                            video_info.get('youtube_url', ''),
                            video_id,
                            video_info.get('title', ''),
                            video_info.get('uploader', '')
                        )
                else:
                    skipped_count += 1
                    self.add_log(f"⏭️ [{i+1}/{len(videos)}] 건너뜀: {title}")
            
            # UI 업데이트
            self.update_latest_music_table()
            self.save_latest_music_config()
            
            # 완료 메시지
            self.add_log(f"🎉 완료: {added_count}개 추가, {skipped_count}개 건너뜀")
            
            QMessageBox.information(
                self, "재생목록 추가 완료", 
                f"✅ {added_count}개의 비디오가 추가되었습니다!\n"
                f"⏭️ {skipped_count}개는 이미 존재하여 건너뛰었습니다."
            )
            
        except Exception as e:
            self.add_log(f"❌ 비디오 추가 오류: {e}")
            import traceback
            traceback.print_exc()
    
    def process_playlist(self, playlist_url: str):
        """재생목록 처리"""
        try:
            self.add_log(f"재생목록 처리 시작: {playlist_url}")
            self.add_log("재생목록 정보를 가져오는 중... (최대 1분 소요)")
            
            # 진행 다이얼로그 표시
            progress_dialog = QProgressDialog("재생목록 처리 중...", "취소", 0, 0, self)
            progress_dialog.setWindowTitle("재생목록 추가")
            progress_dialog.setModal(True)
            progress_dialog.setAutoClose(True)
            progress_dialog.show()
            
            def get_playlist_info():
                try:
                    videos = self.video_manager.downloader.get_playlist_videos(playlist_url)
                    
                    # UI 스레드에서 처리
                    def handle_result():
                        try:
                            progress_dialog.close()
                            
                            if videos and len(videos) > 0:
                                self.add_log(f"재생목록에서 {len(videos)}개 비디오 발견 - 실시간 추가 시작")
                                # 즉시 UI에서 처리 (백그라운드 스레드가 아님)
                                self.process_playlist_videos_realtime(videos)
                            else:
                                self.add_log("재생목록에서 유효한 비디오를 찾을 수 없습니다.")
                                QMessageBox.warning(
                                    self, "재생목록 오류", 
                                    "재생목록을 처리할 수 없습니다.\n\n"
                                    "가능한 원인:\n"
                                    "• 재생목록이 비어있거나 비공개\n"
                                    "• 재생목록 URL이 잘못됨\n"
                                    "• 네트워크 연결 문제\n"
                                    "• YouTube API 제한\n\n"
                                    "다른 재생목록을 시도해보세요."
                                )
                        except Exception as e:
                            self.add_log(f"결과 처리 오류: {e}")
                    
                    QTimer.singleShot(0, handle_result)
                    
                except Exception as e:
                    def handle_error():
                        try:
                            progress_dialog.close()
                            error_msg = str(e)
                            self.add_log(f"재생목록 처리 오류: {error_msg}")
                            QMessageBox.critical(
                                self, "재생목록 처리 오류", 
                                f"재생목록 처리 중 오류가 발생했습니다:\n\n{error_msg}\n\n"
                                "URL을 다시 확인하고 재시도해주세요."
                            )
                        except Exception as inner_e:
                            self.add_log(f"오류 처리 중 추가 오류: {inner_e}")
                    
                    QTimer.singleShot(0, handle_error)
            
            # 별도 스레드에서 재생목록 정보 가져오기
            thread = threading.Thread(target=get_playlist_info, daemon=True)
            thread.start()
            
            # 취소 버튼 처리
            def on_cancel():
                progress_dialog.close()
                self.add_log("재생목록 처리가 취소되었습니다.")
            
            progress_dialog.canceled.connect(on_cancel)
            
        except Exception as e:
            self.add_log(f"재생목록 처리 초기화 오류: {e}")
    
    def process_playlist_videos_realtime(self, videos: list):
        """재생목록 비디오들을 UI 스레드에서 실시간 처리"""
        try:
            total_videos = len(videos)
            self.add_log(f"📋 총 {total_videos}개 비디오를 실시간으로 추가합니다...")
            
            # 카운터 초기화
            self.playlist_added_count = 0
            self.playlist_skipped_count = 0
            self.current_video_index = 0
            
            # 모든 비디오를 직접 처리 (타이머 없이)
            for i, video_info in enumerate(videos):
                video_id = video_info.get('video_id')
                if not video_id:
                    continue
                
                title = video_info.get('title', 'Unknown')[:50]
                self.add_log(f"🔄 처리 중: ({i+1}/{total_videos}) {title}")
                
                # 이미 추가된 비디오인지 확인
                already_exists = False
                for music in self.latest_music_list:
                    if music.get('video_id') == video_id:
                        already_exists = True
                        self.playlist_skipped_count += 1
                        self.add_log(f"⏭️ 건너뜀: {title} (이미 존재)")
                        break
                
                if not already_exists:
                    # 최신음악 목록에 추가
                    music_info = {
                        'title': video_info.get('title', ''),
                        'artist': video_info.get('uploader', ''),
                        'youtube_url': video_info.get('youtube_url', ''),
                        'video_id': video_id,
                        'status': '대기',
                        'duration': video_info.get('duration', 0),
                        'thumbnail': video_info.get('thumbnail', '')
                    }
                    
                    self.latest_music_list.append(music_info)
                    self.playlist_added_count += 1
                    
                    # 즉시 UI 업데이트
                    self.update_latest_music_table()
                    QApplication.processEvents()  # UI 이벤트 처리
                    
                    # 자동으로 다운로드 시작
                    if self.video_manager:
                        self.video_manager.queue_download(
                            video_info.get('youtube_url', ''),
                            video_id,
                            video_info.get('title', ''),
                            video_info.get('uploader', '')
                        )
                    
                    self.add_log(f"✅ 추가됨: {title}")
                
                # UI 반응성을 위한 작은 지연
                QApplication.processEvents()
                import time
                time.sleep(0.1)
            
            # 완료 처리
            self.finalize_playlist_addition()
            
        except Exception as e:
            self.add_log(f"❌ 실시간 재생목록 처리 오류: {e}")
            import traceback
            traceback.print_exc()
        """재생목록의 비디오들을 실시간으로 UI에서 처리"""
        try:
            total_videos = len(videos)
            self.add_log(f"총 {total_videos}개 비디오를 실시간으로 추가합니다...")
            
            # 진행 다이얼로그 표시
            progress_dialog = QProgressDialog(f"비디오 추가 중... (0/{total_videos})", "중지", 0, total_videos, self)
            progress_dialog.setWindowTitle("재생목록 추가 중")
            progress_dialog.setModal(False)  # 비모달로 변경
            progress_dialog.setMinimumDuration(0)  # 즉시 표시
            progress_dialog.show()
            progress_dialog.raise_()  # 다이얼로그를 앞으로 가져오기
            
            # 카운터 초기화
            self.playlist_added_count = 0
            self.playlist_skipped_count = 0
            self.current_video_index = 0
            self.playlist_cancelled = False
            
            def process_next_video():
                if self.playlist_cancelled or self.current_video_index >= len(videos):
                    # 모든 처리 완료
                    progress_dialog.close()
                    self.finalize_playlist_addition()
                    return
                
                video_info = videos[self.current_video_index]
                video_id = video_info.get('video_id')
                
                # 진행 상황 업데이트
                progress_dialog.setValue(self.current_video_index)
                title = video_info.get('title', 'Unknown')[:40]
                progress_dialog.setLabelText(f"추가 중: {title}... ({self.current_video_index + 1}/{total_videos})")
                
                if video_id:
                    # 이미 추가된 비디오인지 확인
                    already_exists = False
                    for music in self.latest_music_list:
                        if music.get('video_id') == video_id:
                            already_exists = True
                            self.playlist_skipped_count += 1
                            self.add_log(f"⏭️ 건너뜀: {title} (이미 존재)")
                            break
                    
                    if not already_exists:
                        # 최신음악 목록에 추가
                        music_info = {
                            'title': video_info.get('title', ''),
                            'artist': video_info.get('uploader', ''),
                            'youtube_url': video_info.get('youtube_url', ''),
                            'video_id': video_id,
                            'status': '대기',
                            'duration': video_info.get('duration', 0),
                            'thumbnail': video_info.get('thumbnail', '')
                        }
                        
                        self.latest_music_list.append(music_info)
                        self.playlist_added_count += 1
                        
                        # 실시간으로 UI 업데이트 (강제 업데이트)
                        self.update_latest_music_table()
                        QApplication.processEvents()  # 강제로 UI 이벤트 처리
                        
                        # 자동으로 다운로드 시작
                        if self.video_manager:
                            self.video_manager.queue_download(
                                video_info.get('youtube_url', ''),
                                video_id,
                                video_info.get('title', ''),
                                video_info.get('uploader', '')
                            )
                        
                        self.add_log(f"✅ 추가됨: {title}")
                        
                        # UI 갱신을 위한 추가 처리
                        self.repaint()  # 강제 화면 다시 그리기
                
                self.current_video_index += 1
                
                # 다음 비디오 처리 (약간의 지연으로 UI 반응성 유지)
                QTimer.singleShot(100, process_next_video)
            
            # 취소 처리
            def on_cancel():
                self.playlist_cancelled = True
                progress_dialog.close()
                self.add_log(f"재생목록 추가 중단됨: {self.playlist_added_count}개 추가됨")
                self.finalize_playlist_addition()
            
            progress_dialog.canceled.connect(on_cancel)
            
            # 첫 번째 비디오 처리 시작
            QTimer.singleShot(200, process_next_video)
            
        except Exception as e:
            self.add_log(f"실시간 재생목록 처리 오류: {e}")
    
    def finalize_playlist_addition(self):
        """재생목록 추가 완료 처리"""
        try:
            # 설정 저장
            self.save_latest_music_config()
            
            # 최종 로그 및 메시지
            self.add_log(f"🎵 재생목록 추가 완료: {self.playlist_added_count}개 추가, {self.playlist_skipped_count}개 건너뜀")
            
            if self.playlist_added_count > 0:
                QMessageBox.information(
                    self, "재생목록 추가 완료", 
                    f"✅ {self.playlist_added_count}개의 비디오가 성공적으로 추가되었습니다!\n"
                    f"⏭️ {self.playlist_skipped_count}개의 비디오는 이미 존재하여 건너뛰었습니다.\n\n"
                    f"🔽 추가된 비디오들이 자동으로 다운로드를 시작합니다."
                )
            else:
                QMessageBox.information(
                    self, "재생목록 처리 완료",
                    "ℹ️ 새로 추가된 비디오가 없습니다.\n모든 비디오가 이미 목록에 존재합니다."
                )
                
        except Exception as e:
            self.add_log(f"재생목록 완료 처리 오류: {e}")
    
    def process_single_video(self, url: str):
        """단일 비디오 처리"""
        video_id = self.extract_video_id_from_url(url)
        if not video_id:
            QMessageBox.warning(self, "경고", "올바른 YouTube URL을 입력하세요.")
            return
        
        # 이미 추가된 비디오인지 확인
        for music in self.latest_music_list:
            if music.get('video_id') == video_id:
                QMessageBox.information(self, "알림", "이미 추가된 음악입니다.")
                return
        
        self.add_log("비디오 정보를 가져오는 중...")
        
        def get_video_info():
            try:
                video_info = self.video_manager.downloader.get_video_info(url)
                if video_info:
                    # UI 스레드에서 실행
                    QTimer.singleShot(0, lambda: self.process_video_info(url, video_id, video_info))
                else:
                    # 수동 입력으로 대체
                    QTimer.singleShot(0, lambda: self.manual_video_input(url, video_id))
            except Exception as e:
                self.add_log(f"비디오 정보 가져오기 실패: {e}")
                QTimer.singleShot(0, lambda: self.manual_video_input(url, video_id))
        
        # 별도 스레드에서 정보 가져오기
        thread = threading.Thread(target=get_video_info)
        thread.daemon = True
        thread.start()
    
    def extract_video_id_from_url(self, url: str) -> str:
        """URL에서 비디오 ID 추출"""
        try:
            if 'youtube.com/watch?v=' in url:
                return url.split('watch?v=')[1].split('&')[0]
            elif 'youtu.be/' in url:
                return url.split('youtu.be/')[1].split('?')[0]
        except:
            pass
        return None
    
    def process_video_info(self, url: str, video_id: str, video_info: dict):
        """비디오 정보 처리 (UI 스레드에서 실행)"""
        try:
            title = video_info.get('title', '')
            artist = video_info.get('uploader', '')
            
            # 최신음악 목록에 추가
            music_info = {
                'title': title,
                'artist': artist,
                'youtube_url': url,
                'video_id': video_id,
                'status': '대기',
                'duration': video_info.get('duration', 0),
                'thumbnail': video_info.get('thumbnail', '')
            }
            
            self.latest_music_list.append(music_info)
            self.update_latest_music_table()
            self.add_log(f"최신음악 추가: {artist} - {title}")
            
            # 자동으로 다운로드 시작
            if self.video_manager:
                self.video_manager.queue_download(url, video_id, title, artist)
                self.add_log(f"다운로드 시작: {artist} - {title}")
            
            # 설정 저장
            self.save_latest_music_config()
            
        except Exception as e:
            self.add_log(f"비디오 정보 처리 오류: {e}")
            self.manual_video_input(url, video_id)
    
    def manual_video_input(self, url: str, video_id: str):
        """수동으로 비디오 정보 입력"""
        try:
            title, ok = QInputDialog.getText(self, '제목 입력', '곡 제목을 입력하세요:')
            if not ok or not title:
                return
            
            artist, ok = QInputDialog.getText(self, '아티스트 입력', '아티스트명을 입력하세요:')
            if not ok or not artist:
                return
            
            # 최신음악 목록에 추가
            music_info = {
                'title': title,
                'artist': artist,
                'youtube_url': url,
                'video_id': video_id,
                'status': '대기'
            }
            
            self.latest_music_list.append(music_info)
            self.update_latest_music_table()
            self.add_log(f"최신음악 추가: {artist} - {title}")
            
            # 자동으로 다운로드 시작
            if self.video_manager:
                self.video_manager.queue_download(url, video_id, title, artist)
                self.add_log(f"다운로드 시작: {artist} - {title}")
                
            # 설정 저장
            self.save_latest_music_config()
                
        except Exception as e:
            self.add_log(f"수동 입력 오류: {e}")
    
    def remove_latest_music(self):
        """선택된 최신음악 삭제"""
        current_row = self.latest_music_table.currentRow()
        if current_row >= 0:
            music_info = self.latest_music_list[current_row]
            self.latest_music_list.pop(current_row)
            self.update_latest_music_table()
            self.add_log(f"최신음악 삭제: {music_info['artist']} - {music_info['title']}")
            # 설정 저장
            self.save_latest_music_config()
        else:
            QMessageBox.information(self, "알림", "삭제할 항목을 선택하세요.")
    
    def update_latest_music_table(self):
        """최신음악 테이블 업데이트"""
        self.latest_music_table.setRowCount(len(self.latest_music_list))
        
        for i, music in enumerate(self.latest_music_list):
            self.latest_music_table.setItem(i, 0, QTableWidgetItem(music['title']))
            self.latest_music_table.setItem(i, 1, QTableWidgetItem(music['artist']))
            self.latest_music_table.setItem(i, 2, QTableWidgetItem(music['youtube_url']))
            self.latest_music_table.setItem(i, 3, QTableWidgetItem(music['status']))
        
        self.latest_music_status.setText(f"최신음악 목록: {len(self.latest_music_list)}개")
    
    def toggle_auto_play(self, state):
        """자동재생 토글"""
        if state == 2:  # Checked
            self.auto_play_timer.start(5000)  # 5초마다 확인
            self.current_auto_status.setText("자동재생: 활성화")
            self.add_log("자동재생 활성화")
        else:
            self.auto_play_timer.stop()
            self.current_auto_status.setText("자동재생: 비활성화")
            self.add_log("자동재생 비활성화")
        
        # 설정 저장
        self.save_latest_music_config()
    
    def check_and_play_latest(self):
        """신청곡이 없으면 최신음악 자동재생"""
        try:
            if not self.latest_music_list:
                return
            
            # 데이터베이스에서 신청곡 수 확인
            db_path = os.path.join(os.path.dirname(__file__), '..', 'database', 'music_system.db')
            if os.path.exists(db_path):
                conn = sqlite3.connect(db_path)
                cursor = conn.cursor()
                
                cursor.execute("SELECT COUNT(*) FROM song_requests WHERE status = 'pending'")
                pending_count = cursor.fetchone()[0]
                
                conn.close()
                
                # 신청곡이 없고 자동재생 중이 아니라면 최신음악 재생
                if pending_count == 0 and not self.current_auto_playing:
                    self.play_random_latest_music()
                elif pending_count > 0 and self.current_auto_playing:
                    # 신청곡이 있으면 자동재생 중단
                    self.stop_auto_playing()
                    
        except Exception as e:
            self.add_log(f"자동재생 확인 오류: {e}")
    
    def play_random_latest_music(self):
        """랜덤으로 최신음악 재생"""
        if not self.latest_music_list:
            return
        
        import random
        music = random.choice(self.latest_music_list)
        
        try:
            # 데이터베이스에 자동재생 곡 추가
            db_path = os.path.join(os.path.dirname(__file__), '..', 'database', 'music_system.db')
            if os.path.exists(db_path):
                conn = sqlite3.connect(db_path)
                cursor = conn.cursor()
                
                # 자동재생 곡을 임시로 song_requests에 추가
                cursor.execute("""
                    INSERT INTO song_requests (title, artist, youtube_url, requester_name, status)
                    VALUES (?, ?, ?, '자동재생', 'playing')
                """, (music['title'], music['artist'], music['youtube_url']))
                
                auto_song_id = cursor.lastrowid
                
                # 현재 재생곡으로 설정
                cursor.execute("""
                    INSERT OR REPLACE INTO admin_settings (key, value)
                    VALUES ('current_playing_id', ?)
                """, (str(auto_song_id),))
                
                conn.commit()
                conn.close()
                
                self.current_auto_playing = True
                self.current_auto_status.setText(f"자동재생 중: {music['artist']} - {music['title']}")
                self.add_log(f"자동재생 시작: {music['artist']} - {music['title']}")
                
                # 상태 업데이트
                for i, m in enumerate(self.latest_music_list):
                    if m == music:
                        self.latest_music_list[i]['status'] = '재생 중'
                        break
                self.update_latest_music_table()
                
        except Exception as e:
            self.add_log(f"자동재생 오류: {e}")
    
    def stop_auto_playing(self):
        """자동재생 중단"""
        self.current_auto_playing = False
        self.current_auto_status.setText("자동재생: 활성화")
        
        # 모든 최신음악 상태를 '대기'로 변경
        for music in self.latest_music_list:
            music['status'] = '대기'
        self.update_latest_music_table()
        
        self.add_log("자동재생 중단됨")
    
    def on_download_progress(self, video_id: str, progress: int):
        """다운로드 진행률 업데이트"""
        # 테이블에서 해당 항목 찾아서 상태 업데이트
        for i, music in enumerate(self.latest_music_list):
            if music.get('video_id') == video_id:
                self.latest_music_list[i]['status'] = f'다운로드 중 ({progress}%)'
                break
        self.update_latest_music_table()
    
    def on_download_completed(self, video_id: str, local_path: str):
        """다운로드 완료"""
        for i, music in enumerate(self.latest_music_list):
            if music.get('video_id') == video_id:
                self.latest_music_list[i]['status'] = '로컬 저장됨'
                self.latest_music_list[i]['local_path'] = local_path
                self.add_log(f"다운로드 완료: {music['artist']} - {music['title']}")
                break
        self.update_latest_music_table()
    
    def on_download_error(self, video_id: str, error_msg: str):
        """다운로드 오류"""
        for i, music in enumerate(self.latest_music_list):
            if music.get('video_id') == video_id:
                self.latest_music_list[i]['status'] = '다운로드 오류'
                self.add_log(f"다운로드 오류: {music['artist']} - {music['title']} ({error_msg})")
                break
        self.update_latest_music_table()
    
    # 메뉴 액션 메서드들
    def open_latest_music_manager(self):
        """최신음악 관리 탭으로 이동"""
        # 현재 탭을 최신음악 관리 탭으로 변경
        for i in range(self.centralWidget().layout().itemAt(1).widget().count()):
            if self.centralWidget().layout().itemAt(1).widget().tabText(i) == "최신음악 관리":
                self.centralWidget().layout().itemAt(1).widget().setCurrentIndex(i)
                break
    
    def show_settings(self):
        """시스템 설정 대화상자"""
        QMessageBox.information(self, "시스템 설정", "시스템 설정 기능은 향후 추가될 예정입니다.")
    
    def show_logs(self):
        """로그 보기 탭으로 이동"""
        for i in range(self.centralWidget().layout().itemAt(1).widget().count()):
            if self.centralWidget().layout().itemAt(1).widget().tabText(i) == "시스템 로그":
                self.centralWidget().layout().itemAt(1).widget().setCurrentIndex(i)
                break
    
    def show_about(self):
        """프로그램 정보"""
        QMessageBox.about(self, "프로그램 정보", 
                         "QR Music System v1.0\n\n"
                         "QR 코드를 통한 유튜브 뮤직비디오\n"
                         "신청 및 재생 시스템\n\n"
                         "개발: 2024")
    
    def load_latest_music_config(self):
        """최신음악 설정 파일 로드"""
        try:
            if os.path.exists(self.latest_music_config_path):
                with open(self.latest_music_config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    self.latest_music_list = config.get('latest_music', [])
                    auto_play_enabled = config.get('auto_play_enabled', True)
                    
                    # UI 업데이트는 setup_ui 후에 실행
                    QTimer.singleShot(100, lambda: self.update_ui_from_config(auto_play_enabled))
        except Exception as e:
            print(f"최신음악 설정 로드 오류: {e}")
            self.latest_music_list = []
    
    def update_ui_from_config(self, auto_play_enabled):
        """설정에서 UI 업데이트"""
        try:
            if hasattr(self, 'auto_play_checkbox'):
                self.auto_play_checkbox.setChecked(auto_play_enabled)
                self.update_latest_music_table()
        except Exception as e:
            print(f"UI 업데이트 오류: {e}")
    
    def save_latest_music_config(self):
        """최신음악 설정 파일 저장"""
        try:
            config = {
                'latest_music': self.latest_music_list,
                'auto_play_enabled': getattr(self, 'auto_play_checkbox', None) and self.auto_play_checkbox.isChecked() or True,
                'download_path': 'downloads',
                'max_concurrent_downloads': 2
            }
            
            os.makedirs(os.path.dirname(self.latest_music_config_path), exist_ok=True)
            
            with open(self.latest_music_config_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"최신음악 설정 저장 오류: {e}")
    
    def setup_managers(self):
        """매니저 설정"""
        # 서버 매니저
        self.server_manager = ServerManager()
        self.server_manager.server_started.connect(self.on_server_started)
        self.server_manager.server_stopped.connect(self.on_server_stopped)
        self.server_manager.server_error.connect(self.on_server_error)
        self.server_manager.log_message.connect(self.add_log)
        
        # 데이터베이스 모니터
        self.db_monitor = DatabaseMonitor()
        self.db_monitor.songs_updated.connect(self.song_list_widget.update_songs)
        self.db_monitor.current_song_changed.connect(self.song_list_widget.update_current_song)
        self.db_monitor.start()
        
    @pyqtSlot(str)
    def on_server_started(self, url):
        """서버 시작됨"""
        self.server_status_label.setText("서버: 실행 중")
        self.server_status_label.setStyleSheet("""
            QLabel {
                color: #ffffff;
                font-size: 11px;
                padding: 5px;
                background-color: #0e639c;
                border-radius: 3px;
            }
        """)
        if hasattr(self, 'system_status_label'):
            self.system_status_label.setText(f"서버 실행 중: {url}")
        self.add_log(f"웹서버 시작: {url}")
    
    @pyqtSlot()
    def on_server_stopped(self):
        """서버 중지됨"""
        self.server_status_label.setText("서버: 중지됨")
        self.server_status_label.setStyleSheet("""
            QLabel {
                color: #cccccc;
                font-size: 11px;
                padding: 5px;
                background-color: #383838;
                border-radius: 3px;
            }
        """)
        if hasattr(self, 'system_status_label'):
            self.system_status_label.setText("시스템 대기 중")
        self.add_log("웹서버 중지됨")
    
    @pyqtSlot(str)
    def on_server_error(self, error):
        """서버 오류"""
        QMessageBox.critical(self, "서버 오류", error)
        self.add_log(f"서버 오류: {error}")
    
    @pyqtSlot(str)
    def add_log(self, message):
        """로그 추가"""
        from datetime import datetime
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_browser.append(f"[{timestamp}] {message}")
        
        # 자동 스크롤
        cursor = self.log_browser.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self.log_browser.setTextCursor(cursor)
    
    def start_server(self):
        """웹서버 시작"""
        self.server_manager.start_server(5555)
    
    def stop_server(self):
        """웹서버 중지"""
        self.server_manager.stop_server()
    
    def open_player(self):
        """출력창 열기"""
        try:
            if self.player_process and self.player_process.poll() is None:
                self.add_log("출력창이 이미 실행 중입니다.")
                return
            
            player_script = os.path.join(os.path.dirname(__file__), 'player_window.py')
            player_script = os.path.abspath(player_script)
            
            self.player_process = subprocess.Popen([sys.executable, player_script])
            
            self.player_status_label.setText("출력창: 열림")
            self.player_status_label.setStyleSheet("""
                QLabel {
                    color: #ffffff;
                    font-size: 11px;
                    padding: 5px;
                    background-color: #0e639c;
                    border-radius: 3px;
                }
            """)
            if hasattr(self, 'system_status_label'):
                self.system_status_label.setText("출력창 실행 중")
            self.add_log("출력창 실행됨")
            
        except Exception as e:
            QMessageBox.critical(self, "출력창 오류", f"출력창 실행 실패: {e}")
            self.add_log(f"출력창 실행 실패: {e}")
    
    def close_player(self):
        """출력창 닫기"""
        try:
            if self.player_process and self.player_process.poll() is None:
                self.player_process.terminate()
                self.add_log("출력창 종료됨")
            
            self.player_status_label.setText("출력창: 닫힘")
            self.player_status_label.setStyleSheet("""
                QLabel {
                    color: #cccccc;
                    font-size: 11px;
                    padding: 5px;
                    background-color: #383838;
                    border-radius: 3px;
                }
            """)
            if hasattr(self, 'system_status_label'):
                self.system_status_label.setText("시스템 대기 중")
            
        except Exception as e:
            QMessageBox.critical(self, "출력창 오류", f"출력창 종료 실패: {e}")
            self.add_log(f"출력창 종료 실패: {e}")
    
    def open_in_browser(self):
        """브라우저에서 열기"""
        if self.server_manager.is_running:
            url = f"http://localhost:{self.server_manager.server_port}"
            os.startfile(url)  # Windows에서 기본 브라우저로 열기
            self.add_log(f"브라우저에서 열기: {url}")
    
    def closeEvent(self, event):
        """창 닫을 때 정리 작업"""
        try:
            # 서버 중지
            if hasattr(self, 'server_manager') and self.server_manager.is_running:
                self.server_manager.stop_server()
            
            # 출력창 닫기
            if self.player_process and self.player_process.poll() is None:
                self.player_process.terminate()
            
            # 데이터베이스 모니터 중지
            if hasattr(self, 'db_monitor'):
                self.db_monitor.stop()
                self.db_monitor.wait(1000)  # 1초만 대기
        
        except Exception as e:
            print(f"Shutdown error: {e}")
        
        finally:
            # 정상적으로 종료
            event.accept()
    
    def finish_shutdown(self, event):
        """사용하지 않음 - 단순화된 closeEvent 사용"""
        event.accept()

def main():
    app = QApplication(sys.argv)
    
    # 고DPI 지원 (새로운 PyQt6 버전에서는 기본적으로 활성화됨)
    # app.setAttribute(Qt.ApplicationAttribute.AA_EnableHighDpiScaling)
    # app.setAttribute(Qt.ApplicationAttribute.AA_UseHighDpiPixmaps)
    
    # 메인 통합 관리창 생성
    window = MainControlWindow()
    window.show()
    
    sys.exit(app.exec())

if __name__ == "__main__":
    main()

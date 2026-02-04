import sys
import os
import json
import sqlite3
from typing import Optional, Dict, Any
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QLineEdit, QColorDialog, QSlider, QComboBox, 
    QGroupBox, QGridLayout, QListWidget, QListWidgetItem, QMessageBox,
    QSpinBox, QCheckBox, QTextEdit, QTabWidget, QFrame, QSplitter
)
from PyQt6.QtCore import (
    Qt, QTimer, QThread, pyqtSignal, pyqtSlot
)
from PyQt6.QtGui import (
    QColor, QFont, QPalette, QPixmap, QIcon
)

# 상위 디렉토리를 Python 경로에 추가
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class DatabaseManager(QThread):
    """데이터베이스 작업을 처리하는 스레드"""
    
    songs_loaded = pyqtSignal(list)
    song_updated = pyqtSignal(str)
    
    def __init__(self):
        super().__init__()
        self.db_path = os.path.join(os.path.dirname(__file__), '..', 'database', 'music_system.db')
        
    def load_songs(self):
        """모든 곡 목록 로드"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT id, title, artist, youtube_url, status, requested_at 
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
                    'status': row[4],
                    'requested_at': row[5]
                })
                
            conn.close()
            self.songs_loaded.emit(songs)
            
        except Exception as e:
            print(f"곡 목록 로드 실패: {e}")
    
    def set_current_playing(self, song_id):
        """현재 재생곡 설정"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # 현재 재생곡 설정
            cursor.execute("""
                INSERT OR REPLACE INTO admin_settings (key, value) 
                VALUES ('current_playing_id', ?)
            """, (str(song_id),))
            
            # 곡 상태를 '재생 중'으로 변경
            cursor.execute("""
                UPDATE song_requests 
                SET status = 'playing' 
                WHERE id = ?
            """, (song_id,))
            
            conn.commit()
            conn.close()
            
            self.song_updated.emit(f"곡 ID {song_id}가 재생 중으로 설정되었습니다.")
            
        except Exception as e:
            print(f"현재 재생곡 설정 실패: {e}")
    
    def delete_song(self, song_id):
        """곡 삭제"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute("DELETE FROM song_requests WHERE id = ?", (song_id,))
            
            conn.commit()
            conn.close()
            
            self.song_updated.emit(f"곡 ID {song_id}가 삭제되었습니다.")
            
        except Exception as e:
            print(f"곡 삭제 실패: {e}")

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
        
        # 텍스트 내용
        text_layout.addWidget(QLabel("텍스트:"), 0, 0)
        self.text_edit = QLineEdit()
        self.text_edit.setPlaceholderText("예: ♪ 노래 제목 - 아티스트")
        text_layout.addWidget(self.text_edit, 0, 1, 1, 2)
        
        # 위치 X (%)
        text_layout.addWidget(QLabel("위치 X:"), 1, 0)
        self.x_slider = QSlider(Qt.Orientation.Horizontal)
        self.x_slider.setRange(0, 100)
        self.x_slider.setValue(50)
        text_layout.addWidget(self.x_slider, 1, 1)
        self.x_label = QLabel("50%")
        text_layout.addWidget(self.x_label, 1, 2)
        
        # 위치 Y (%)
        text_layout.addWidget(QLabel("위치 Y:"), 2, 0)
        self.y_slider = QSlider(Qt.Orientation.Horizontal)
        self.y_slider.setRange(0, 100)
        self.y_slider.setValue(90)
        text_layout.addWidget(self.y_slider, 2, 1)
        self.y_label = QLabel("90%")
        text_layout.addWidget(self.y_label, 2, 2)
        
        # 글자 크기
        text_layout.addWidget(QLabel("글자 크기:"), 3, 0)
        self.font_size_spin = QSpinBox()
        self.font_size_spin.setRange(12, 72)
        self.font_size_spin.setValue(32)
        self.font_size_spin.setSuffix("px")
        text_layout.addWidget(self.font_size_spin, 3, 1, 1, 2)
        
        # 글자 색상
        text_layout.addWidget(QLabel("글자 색상:"), 4, 0)
        self.text_color_btn = QPushButton()
        self.text_color_btn.setFixedSize(50, 30)
        self.text_color_btn.setStyleSheet("background-color: #FFFFFF; border: 1px solid black;")
        self.text_color_btn.clicked.connect(self.choose_text_color)
        text_layout.addWidget(self.text_color_btn, 4, 1)
        self.text_color = QColor("#FFFFFF")
        
        # 배경 색상
        text_layout.addWidget(QLabel("배경 색상:"), 5, 0)
        self.bg_color_btn = QPushButton()
        self.bg_color_btn.setFixedSize(50, 30)
        self.bg_color_btn.setStyleSheet("background-color: #000000B4; border: 1px solid black;")
        self.bg_color_btn.clicked.connect(self.choose_bg_color)
        text_layout.addWidget(self.bg_color_btn, 5, 1)
        self.bg_color = QColor("#000000B4")
        
        # 투명도
        text_layout.addWidget(QLabel("배경 투명도:"), 6, 0)
        self.opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self.opacity_slider.setRange(0, 255)
        self.opacity_slider.setValue(180)
        text_layout.addWidget(self.opacity_slider, 6, 1)
        self.opacity_label = QLabel("70%")
        text_layout.addWidget(self.opacity_label, 6, 2)
        
        # 폰트 패밀리
        text_layout.addWidget(QLabel("폰트:"), 7, 0)
        self.font_combo = QComboBox()
        self.font_combo.addItems(["Arial", "Times New Roman", "맑은 고딕", "나눔고딕", "굴림"])
        text_layout.addWidget(self.font_combo, 7, 1, 1, 2)
        
        layout.addWidget(text_group)
        
        # 실시간 미리보기
        preview_group = QGroupBox("실시간 미리보기")
        preview_layout = QVBoxLayout(preview_group)
        
        self.preview_frame = QFrame()
        self.preview_frame.setFixedHeight(100)
        self.preview_frame.setStyleSheet("""
            QFrame {
                background-color: #1a1a1a;
                border: 1px solid #333;
                border-radius: 5px;
            }
        """)
        preview_layout.addWidget(self.preview_frame)
        
        layout.addWidget(preview_group)
        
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
        
        self.reset_btn = QPushButton("초기화")
        self.reset_btn.clicked.connect(self.reset_settings)
        button_layout.addWidget(self.reset_btn)
        
        layout.addLayout(button_layout)
        
        # 시그널 연결
        self.x_slider.valueChanged.connect(lambda v: self.x_label.setText(f"{v}%"))
        self.y_slider.valueChanged.connect(lambda v: self.y_label.setText(f"{v}%"))
        self.opacity_slider.valueChanged.connect(lambda v: self.opacity_label.setText(f"{int(v/255*100)}%"))
        
        # 실시간 미리보기 업데이트 연결
        self.x_slider.valueChanged.connect(self.update_preview)
        self.y_slider.valueChanged.connect(self.update_preview)
        self.font_size_spin.valueChanged.connect(self.update_preview)
        self.opacity_slider.valueChanged.connect(self.update_preview)
        self.text_edit.textChanged.connect(self.update_preview)
        
    def choose_text_color(self):
        """텍스트 색상 선택"""
        color = QColorDialog.getColor(self.text_color, self)
        if color.isValid():
            self.text_color = color
            self.text_color_btn.setStyleSheet(f"background-color: {color.name()}; border: 1px solid black;")
            self.update_preview()
    
    def choose_bg_color(self):
        """배경 색상 선택"""
        color = QColorDialog.getColor(self.bg_color, self)
        if color.isValid():
            self.bg_color = color
            # 투명도 유지
            self.bg_color.setAlpha(self.opacity_slider.value())
            self.bg_color_btn.setStyleSheet(f"background-color: {color.name()}; border: 1px solid black;")
            self.update_preview()
    
    def update_preview(self):
        """실시간 미리보기 업데이트"""
        # 미리보기는 간단히 스타일시트로 표시
        text = self.text_edit.text() or "♪ 샘플 제목 - 아티스트"
        font_size = self.font_size_spin.value()
        
        bg_color = QColor(self.bg_color)
        bg_color.setAlpha(self.opacity_slider.value())
        
        preview_style = f"""
            QFrame {{
                background-color: rgba({bg_color.red()}, {bg_color.green()}, {bg_color.blue()}, {bg_color.alpha()});
                border: 1px solid #333;
                border-radius: 5px;
                color: {self.text_color.name()};
                font-size: {font_size}px;
                font-family: {self.font_combo.currentText()};
                text-align: center;
                qproperty-alignment: AlignCenter;
            }}
        """
        
        # QFrame에 텍스트를 직접 표시할 수 없으므로 QLabel 사용
        if not hasattr(self, 'preview_label'):
            self.preview_label = QLabel(self.preview_frame)
            self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.preview_label.setGeometry(self.preview_frame.rect())
        
        self.preview_label.setText(text)
        self.preview_label.setStyleSheet(f"""
            QLabel {{
                color: {self.text_color.name()};
                font-size: {font_size}px;
                font-family: {self.font_combo.currentText()};
                font-weight: bold;
                background: transparent;
            }}
        """)
        
        self.preview_frame.setStyleSheet(preview_style)
    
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
                    
                    font_family = overlay.get('font_family', 'Arial')
                    index = self.font_combo.findText(font_family)
                    if index >= 0:
                        self.font_combo.setCurrentIndex(index)
                    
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
            # 배경색에 투명도 적용
            bg_color = QColor(self.bg_color)
            bg_color.setAlpha(self.opacity_slider.value())
            
            settings = {
                'overlay': {
                    'x_position': self.x_slider.value(),
                    'y_position': self.y_slider.value(),
                    'font_size': self.font_size_spin.value(),
                    'font_family': self.font_combo.currentText(),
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
    
    def reset_settings(self):
        """설정 초기화"""
        self.x_slider.setValue(50)
        self.y_slider.setValue(90)
        self.font_size_spin.setValue(32)
        self.font_combo.setCurrentText("Arial")
        self.text_color = QColor("#FFFFFF")
        self.text_color_btn.setStyleSheet("background-color: #FFFFFF; border: 1px solid black;")
        self.bg_color = QColor("#000000B4")
        self.bg_color_btn.setStyleSheet("background-color: #000000B4; border: 1px solid black;")
        self.opacity_slider.setValue(180)
        self.update_preview()

class SongListWidget(QWidget):
    """곡 목록 관리 위젯"""
    
    def __init__(self):
        super().__init__()
        self.songs = []
        self.setup_ui()
        self.setup_database()
        
    def setup_ui(self):
        """UI 설정"""
        layout = QVBoxLayout(self)
        
        # 상단 버튼들
        button_layout = QHBoxLayout()
        
        self.refresh_btn = QPushButton("새로고침")
        self.refresh_btn.clicked.connect(self.refresh_songs)
        button_layout.addWidget(self.refresh_btn)
        
        self.clear_all_btn = QPushButton("전체 삭제")
        self.clear_all_btn.clicked.connect(self.clear_all_songs)
        self.clear_all_btn.setStyleSheet("background-color: #f44336; color: white;")
        button_layout.addWidget(self.clear_all_btn)
        
        button_layout.addStretch()
        layout.addLayout(button_layout)
        
        # 곡 목록
        self.song_list = QListWidget()
        self.song_list.itemDoubleClicked.connect(self.on_song_double_clicked)
        layout.addWidget(self.song_list)
        
        # 하단 컨트롤
        control_layout = QHBoxLayout()
        
        self.play_btn = QPushButton("재생")
        self.play_btn.clicked.connect(self.play_selected_song)
        self.play_btn.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold;")
        control_layout.addWidget(self.play_btn)
        
        self.delete_btn = QPushButton("삭제")
        self.delete_btn.clicked.connect(self.delete_selected_song)
        self.delete_btn.setStyleSheet("background-color: #f44336; color: white;")
        control_layout.addWidget(self.delete_btn)
        
        layout.addLayout(control_layout)
        
    def setup_database(self):
        """데이터베이스 매니저 설정"""
        self.db_manager = DatabaseManager()
        self.db_manager.songs_loaded.connect(self.on_songs_loaded)
        self.db_manager.song_updated.connect(self.on_song_updated)
        
        # 초기 로드
        self.refresh_songs()
        
        # 주기적 새로고침
        self.refresh_timer = QTimer()
        self.refresh_timer.timeout.connect(self.refresh_songs)
        self.refresh_timer.start(5000)  # 5초마다 새로고침
        
    def refresh_songs(self):
        """곡 목록 새로고침"""
        self.db_manager.load_songs()
        
    @pyqtSlot(list)
    def on_songs_loaded(self, songs):
        """곡 목록 로드 완료"""
        self.songs = songs
        self.song_list.clear()
        
        for song in songs:
            item_text = f"[{song['status'].upper()}] {song['title']} - {song['artist']}"
            item = QListWidgetItem(item_text)
            item.setData(Qt.ItemDataRole.UserRole, song['id'])
            
            # 상태별 색상
            if song['status'] == 'playing':
                item.setBackground(QColor("#4CAF50"))  # 녹색
                item.setForeground(QColor("white"))
            elif song['status'] == 'pending':
                item.setBackground(QColor("#FFC107"))  # 노란색
            elif song['status'] == 'completed':
                item.setBackground(QColor("#9E9E9E"))  # 회색
                
            self.song_list.addItem(item)
    
    @pyqtSlot(str)
    def on_song_updated(self, message):
        """곡 업데이트 완료"""
        QMessageBox.information(self, "알림", message)
        self.refresh_songs()
    
    def on_song_double_clicked(self, item):
        """곡 더블클릭시 재생"""
        self.play_selected_song()
    
    def play_selected_song(self):
        """선택된 곡 재생"""
        current_item = self.song_list.currentItem()
        if current_item:
            song_id = current_item.data(Qt.ItemDataRole.UserRole)
            self.db_manager.set_current_playing(song_id)
    
    def delete_selected_song(self):
        """선택된 곡 삭제"""
        current_item = self.song_list.currentItem()
        if current_item:
            song_id = current_item.data(Qt.ItemDataRole.UserRole)
            
            reply = QMessageBox.question(self, "곡 삭제", 
                                       "선택된 곡을 삭제하시겠습니까?",
                                       QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            
            if reply == QMessageBox.StandardButton.Yes:
                self.db_manager.delete_song(song_id)
    
    def clear_all_songs(self):
        """모든 곡 삭제"""
        reply = QMessageBox.question(self, "전체 삭제", 
                                   "모든 곡을 삭제하시겠습니까? 이 작업은 되돌릴 수 없습니다.",
                                   QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        
        if reply == QMessageBox.StandardButton.Yes:
            for song in self.songs:
                self.db_manager.delete_song(song['id'])

class AdminWindow(QMainWindow):
    """관리자 창"""
    
    def __init__(self):
        super().__init__()
        self.setup_ui()
        
    def setup_ui(self):
        """UI 초기화"""
        self.setWindowTitle("QR Music System - 관리창")
        self.setGeometry(150, 150, 800, 600)
        
        # 중앙 위젯 및 탭
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        layout = QVBoxLayout(central_widget)
        
        # 탭 위젯
        tab_widget = QTabWidget()
        
        # 곡 관리 탭
        self.song_list_widget = SongListWidget()
        tab_widget.addTab(self.song_list_widget, "곡 목록 관리")
        
        # 오버레이 설정 탭
        self.overlay_widget = OverlaySettingsWidget()
        tab_widget.addTab(self.overlay_widget, "텍스트 오버레이 설정")
        
        layout.addWidget(tab_widget)
        
        # 상태바
        self.statusBar().showMessage("관리 창이 실행 중입니다.")
        
        # 스타일 적용
        self.setStyleSheet("""
            QMainWindow {
                background-color: #f5f5f5;
            }
            QTabWidget::pane {
                border: 1px solid #d0d0d0;
                background-color: white;
            }
            QTabWidget::tab-bar {
                alignment: center;
            }
            QTabBar::tab {
                background-color: #e0e0e0;
                border: 1px solid #d0d0d0;
                padding: 8px 16px;
                margin-right: 2px;
            }
            QTabBar::tab:selected {
                background-color: white;
                border-bottom: none;
            }
            QTabBar::tab:hover {
                background-color: #f0f0f0;
            }
        """)

def main():
    app = QApplication(sys.argv)
    
    # 고DPI 지원 (새로운 PyQt6 버전에서는 기본적으로 활성화됨)
    # app.setAttribute(Qt.ApplicationAttribute.AA_EnableHighDpiScaling)
    # app.setAttribute(Qt.ApplicationAttribute.AA_UseHighDpiPixmaps)
    
    # 관리자 창 생성
    window = AdminWindow()
    window.show()
    
    sys.exit(app.exec())

if __name__ == "__main__":
    main()

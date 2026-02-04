import sys
from PyQt6.QtWidgets import (
    QApplication, QDialog, QVBoxLayout, QHBoxLayout, 
    QLabel, QProgressBar, QWidget
)
from PyQt6.QtCore import Qt, QTimer, QThread, pyqtSignal
from PyQt6.QtGui import QFont, QPixmap, QPainter, QColor, QBrush

class LoadingDialog(QDialog):
    """로딩 대화상자"""
    
    def __init__(self, parent=None, title="로딩 중...", message="시스템을 준비하는 중입니다..."):
        super().__init__(parent)
        self.setWindowTitle("QR Music System")
        self.setFixedSize(400, 200)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        
        self.setup_ui(title, message)
        self.center_on_screen()
        
    def setup_ui(self, title, message):
        """UI 설정"""
        # 메인 컨테이너
        main_widget = QWidget()
        main_widget.setStyleSheet("""
            QWidget {
                background-color: white;
                border-radius: 15px;
                border: 2px solid #e0e0e0;
            }
        """)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(main_widget)
        
        # 내부 레이아웃
        inner_layout = QVBoxLayout(main_widget)
        inner_layout.setSpacing(20)
        inner_layout.setContentsMargins(30, 30, 30, 30)
        
        # 아이콘/로고
        icon_label = QLabel("🎵")
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_label.setStyleSheet("""
            QLabel {
                font-size: 48px;
                color: #666666;
                background: none;
                border: none;
            }
        """)
        inner_layout.addWidget(icon_label)
        
        # 타이틀
        title_label = QLabel(title)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setStyleSheet("""
            QLabel {
                font-size: 18px;
                font-weight: bold;
                color: #333333;
                background: none;
                border: none;
            }
        """)
        inner_layout.addWidget(title_label)
        
        # 메시지
        message_label = QLabel(message)
        message_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        message_label.setWordWrap(True)
        message_label.setStyleSheet("""
            QLabel {
                font-size: 12px;
                color: #666666;
                background: none;
                border: none;
            }
        """)
        inner_layout.addWidget(message_label)
        
        # 메시지 레이블 참조 저장
        self.message_label = message_label
        
        # 프로그레스 바
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)  # 무한 로딩
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                border: 1px solid #e0e0e0;
                border-radius: 8px;
                text-align: center;
                font-size: 11px;
                color: #666666;
                background-color: #f5f5f5;
                height: 20px;
            }
            QProgressBar::chunk {
                background-color: #666666;
                border-radius: 6px;
            }
        """)
        inner_layout.addWidget(self.progress_bar)
        
    def center_on_screen(self):
        """화면 중앙에 위치시키기"""
        screen = QApplication.primaryScreen().availableGeometry()
        x = (screen.width() - self.width()) // 2 + screen.x()
        y = (screen.height() - self.height()) // 2 + screen.y()
        self.move(x, y)
    
    def update_message(self, message):
        """메시지 업데이트"""
        try:
            if hasattr(self, 'message_label'):
                self.message_label.setText(message)
            else:
                # 메시지 레이블을 찾아서 업데이트
                for child in self.findChildren(QLabel):
                    if "font-size: 12px" in child.styleSheet():
                        child.setText(message)
                        break
        except Exception as e:
            print(f"LoadingDialog update error: {e}")

class StartupLoader(QThread):
    """시작 로더"""
    progress_update = pyqtSignal(str)
    finished = pyqtSignal()
    
    def __init__(self):
        super().__init__()
        
    def run(self):
        """로딩 프로세스 실행"""
        import time
        
        self.progress_update.emit("시스템 모듈 로딩 중...")
        time.sleep(0.8)
        
        self.progress_update.emit("데이터베이스 연결 중...")
        time.sleep(0.6)
        
        self.progress_update.emit("서버 설정 확인 중...")
        time.sleep(0.5)
        
        self.progress_update.emit("UI 구성요소 준비 중...")
        time.sleep(0.7)
        
        self.progress_update.emit("시작 준비 완료!")
        time.sleep(0.4)
        
        self.finished.emit()

class ShutdownLoader(QThread):
    """종료 로더"""
    progress_update = pyqtSignal(str)
    finished = pyqtSignal()
    
    def __init__(self):
        super().__init__()
        
    def run(self):
        """종료 프로세스 실행"""
        import time
        
        self.progress_update.emit("서버 연결 종료 중...")
        time.sleep(0.5)
        
        self.progress_update.emit("데이터 저장 중...")
        time.sleep(0.4)
        
        self.progress_update.emit("리소스 정리 중...")
        time.sleep(0.3)
        
        self.progress_update.emit("종료 준비 완료!")
        time.sleep(0.3)
        
        self.finished.emit()

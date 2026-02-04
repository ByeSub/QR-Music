# QR 기반 유튜브 뮤직비디오 신청 및 재생 시스템

이 프로젝트는 사용자가 QR 코드를 통해 웹 페이지에 접속하여 노래를 신청하면, PyQt6 기반의 데스크톱 애플리케이션에서 해당 뮤직비디오를 자동으로 재생하는 시스템입니다.

## 주요 기능

### 사용자 기능 (웹 기반)

-  QR 코드 스캔을 통한 웹 페이지 접속
-  노래 제목과 가수를 입력하여 신청
-  모바일 최적화된 반응형 웹 디자인

### 관리자 기능 (PyQt6 데스크톱 애플리케이션)

-  자동 뮤직비디오 재생 (YouTube API 연동)
-  공식 뮤직비디오 우선 선별
-  실시간 텍스트, 이미지, 그림 출력 제어
-  보안 로그인 시스템

## 시스템 구조

```
.
├── backend/           # Flask 웹 서버 및 API
├── frontend/          # 웹 신청 페이지 (HTML/CSS/JS)
├── desktop_app/       # PyQt6 데스크톱 애플리케이션
├── database/          # SQLite 데이터베이스 파일
├── config/           # 설정 파일
└── requirements.txt   # Python 의존성
```

## 기술 스택

-  **백엔드**: Python, Flask, SQLite, WebSocket
-  **프론트엔드**: HTML5, CSS3, JavaScript
-  **데스크톱**: Python, PyQt6, QWebEngineView
-  **API**: YouTube Data API v3

## 설치 및 실행

### 1. 의존성 설치

```bash
pip install -r requirements.txt
```

### 2. 환경 설정

1. `config/config.json`에서 YouTube API 키 설정
2. 데이터베이스 초기화 (자동으로 생성됨)

### 3. 실행

```bash
# 웹 서버 실행
python backend/app.py

# 데스크톱 애플리케이션 실행 (별도 터미널)
python desktop_app/main.py
```

## 라이선스

MIT License

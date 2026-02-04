# QR Music System 설정 가이드

## 1. 필수 설정

### YouTube API 키 설정

1. [Google Cloud Console](https://console.cloud.google.com/)에 접속하여 프로젝트를 생성하세요.
2. YouTube Data API v3를 활성화하세요.
3. API 키를 생성하세요.
4. `config/config.json` 파일에서 `YOUR_YOUTUBE_API_KEY_HERE`를 실제 API 키로 교체하세요.

```json
{
   "youtube": {
      "api_key": "실제_API_키를_여기에_입력",
      "max_results": 5
   }
}
```

### 관리자 계정 설정

`config/config.json` 파일에서 관리자 계정 정보를 변경하세요:

```json
{
   "admin": {
      "username": "원하는_사용자명",
      "password": "안전한_비밀번호"
   }
}
```

## 2. 실행 방법

### 방법 1: 배치 파일 사용 (권장)

1. **웹 서버 시작**

   ```
   start_server.bat 더블클릭
   ```

2. **데스크톱 애플리케이션 시작** (새 터미널에서)

   ```
   start_desktop.bat 더블클릭
   ```

3. **QR 코드 생성**
   ```
   generate_qr.bat 더블클릭
   ```

### 방법 2: 수동 실행

1. **Python 가상환경 생성 및 활성화**

   ```bash
   python -m venv venv
   venv\Scripts\activate  # Windows
   ```

2. **의존성 설치**

   ```bash
   pip install -r requirements.txt
   ```

3. **데이터베이스 초기화**

   ```bash
   python database/db_manager.py
   ```

4. **웹 서버 실행**

   ```bash
   python backend/app.py
   ```

5. **데스크톱 애플리케이션 실행** (새 터미널에서)
   ```bash
   python desktop_app/main.py
   ```

## 3. 시스템 구성 요소

### 웹 서버 (Flask)

-  **포트**: 5000 (기본값)
-  **접속 URL**: http://localhost:5000
-  **관리자 페이지**: http://localhost:5000/admin

### 데스크톱 애플리케이션 (PyQt6)

-  뮤직비디오 재생 화면
-  실시간 오버레이 제어
-  WebSocket 통신을 통한 서버 연동

### 데이터베이스 (SQLite)

-  **파일 위치**: database/music_system.db
-  자동 생성 및 초기화

## 4. 주요 기능

### 사용자 기능

-  QR 코드 스캔을 통한 웹 페이지 접속
-  모바일 최적화된 노래 신청 인터페이스
-  실시간 대기열 확인

### 관리자 기능

-  보안 로그인 시스템
-  실시간 텍스트 오버레이
-  이미지 오버레이
-  직접 그리기 기능
-  재생 제어

### 자동 기능

-  YouTube API를 통한 공식 뮤직비디오 검색
-  자동 대기열 재생
-  기본 재생목록 활용

## 5. 문제 해결

### 자주 발생하는 문제

1. **YouTube API 키 오류**

   -  config.json에서 API 키 확인
   -  Google Cloud Console에서 API 활성화 상태 확인

2. **PyQt6 설치 오류**

   -  Python 3.8 이상 필요
   -  가상환경 사용 권장

3. **WebSocket 연결 실패**

   -  웹 서버가 먼저 실행되었는지 확인
   -  방화벽 설정 확인

4. **QR 코드 생성 실패**
   -  pillow 패키지 설치 확인: `pip install pillow`

## 6. 네트워크 설정

### 로컬 네트워크에서 사용하기

1. `config/config.json`에서 host 설정 변경:

   ```json
   {
      "server": {
         "host": "0.0.0.0",
         "port": 5000
      }
   }
   ```

2. 방화벽에서 5000번 포트 허용

3. QR 코드 재생성:
   ```bash
   python generate_qr.py
   ```

## 7. 성능 최적화

### 권장 사양

-  **CPU**: Intel i5 이상 또는 동급
-  **RAM**: 8GB 이상
-  **네트워크**: 안정적인 인터넷 연결 (유튜브 API 사용)

### 최적화 팁

-  불필요한 백그라운드 프로그램 종료
-  전체화면 모드에서 실행
-  안정적인 Wi-Fi 또는 유선 연결 사용

## 8. 라이선스 및 주의사항

-  YouTube API 사용량 제한 고려 (일일 1만 쿼터)
-  저작권 보호된 음악 사용 시 주의
-  상업적 사용 시 관련 라이선스 확인 필요

## 9. 지원 및 문의

시스템 사용 중 문제가 발생하면:

1. 로그 파일 확인
2. 터미널/콘솔 오류 메시지 확인
3. 설정 파일 검증
4. 네트워크 연결 상태 확인

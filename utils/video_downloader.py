import os
import yt_dlp
import asyncio
import threading
from typing import Optional, Dict, Any
from PyQt6.QtCore import QObject, pyqtSignal

class VideoDownloader(QObject):
    """YouTube 비디오 다운로더"""
    
    # 시그널
    download_progress = pyqtSignal(str, int)  # video_id, progress_percent
    download_completed = pyqtSignal(str, str)  # video_id, local_path
    download_error = pyqtSignal(str, str)  # video_id, error_message
    
    def __init__(self):
        super().__init__()
        self.downloads_dir = os.path.join(os.path.dirname(__file__), '..', 'downloads')
        if not os.path.exists(self.downloads_dir):
            os.makedirs(self.downloads_dir)
    
    def progress_hook(self, d, video_id):
        """다운로드 진행률 콜백"""
        if d['status'] == 'downloading':
            if 'total_bytes' in d and d['total_bytes']:
                percent = int(d['downloaded_bytes'] / d['total_bytes'] * 100)
                self.download_progress.emit(video_id, percent)
            elif '_percent_str' in d:
                # 퍼센트 문자열에서 숫자만 추출
                percent_str = d['_percent_str'].replace('%', '').strip()
                try:
                    percent = int(float(percent_str))
                    self.download_progress.emit(video_id, percent)
                except:
                    pass
        elif d['status'] == 'finished':
            self.download_completed.emit(video_id, d['filename'])
    
    def download_video(self, youtube_url: str, video_id: str, title: str = "", artist: str = ""):
        """비디오 다운로드 (별도 스레드에서 실행)"""
        def _download():
            try:
                # 파일명 생성 (특수문자 제거)
                safe_title = "".join(c for c in f"{artist}_{title}" if c.isalnum() or c in (' ', '-', '_')).strip()
                if not safe_title:
                    safe_title = video_id
                
                output_template = os.path.join(self.downloads_dir, f"{safe_title}_{video_id}.%(ext)s")
                
                ydl_opts = {
                    'format': 'best[height<=720]/best',  # 720p 이하의 최고 품질
                    'outtmpl': output_template,
                    'progress_hooks': [lambda d: self.progress_hook(d, video_id)],
                    'extractaudio': False,
                    'audioformat': 'mp3',
                    'embed_subs': False,
                    'writesubtitles': False,
                    'writeautomaticsub': False,
                }
                
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([youtube_url])
                    
            except Exception as e:
                self.download_error.emit(video_id, str(e))
        
        # 별도 스레드에서 다운로드 실행
        thread = threading.Thread(target=_download)
        thread.daemon = True
        thread.start()
    
    def get_local_video_path(self, video_id: str) -> Optional[str]:
        """로컬에 저장된 비디오 파일 경로 반환"""
        try:
            for filename in os.listdir(self.downloads_dir):
                if video_id in filename and filename.endswith(('.mp4', '.mkv', '.webm', '.avi')):
                    return os.path.join(self.downloads_dir, filename)
            return None
        except:
            return None
    
    def is_video_downloaded(self, video_id: str) -> bool:
        """비디오가 이미 다운로드되었는지 확인"""
        return self.get_local_video_path(video_id) is not None
    
    def get_video_info(self, youtube_url: str) -> Dict[str, Any]:
        """YouTube 비디오 정보 가져오기"""
        try:
            ydl_opts = {
                'quiet': True,
                'no_warnings': True,
            }
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(youtube_url, download=False)
                
                return {
                    'title': info.get('title', ''),
                    'uploader': info.get('uploader', ''),
                    'duration': info.get('duration', 0),
                    'thumbnail': info.get('thumbnail', ''),
                    'video_id': info.get('id', ''),
                    'description': info.get('description', ''),
                }
        except Exception as e:
            print(f"Error getting video info: {e}")
            return {}
    
    def get_playlist_videos(self, playlist_url: str) -> list:
        """YouTube 재생목록의 모든 비디오 정보 가져오기"""
        try:
            print(f"재생목록 처리 시작: {playlist_url}")
            
            # URL에서 list 파라미터 추출
            if '&list=' in playlist_url:
                # watch URL에서 재생목록 ID 추출
                list_id = playlist_url.split('&list=')[1].split('&')[0]
                playlist_url = f"https://www.youtube.com/playlist?list={list_id}"
                print(f"재생목록 URL로 변환: {playlist_url}")
            elif 'list=' in playlist_url and 'watch?' in playlist_url:
                # watch URL에서 재생목록 ID 추출
                list_id = playlist_url.split('list=')[1].split('&')[0]
                playlist_url = f"https://www.youtube.com/playlist?list={list_id}"
                print(f"재생목록 URL로 변환: {playlist_url}")
            
            # URL 검증
            if not self.is_playlist_url(playlist_url):
                print("단일 비디오 URL로 감지됨. 단일 비디오 처리 시도...")
                video_info = self.get_video_info(playlist_url)
                if video_info:
                    return [video_info]
                return []
            
            ydl_opts = {
                'quiet': False,  # 디버그 정보 표시
                'no_warnings': False,
                'extract_flat': True,
                'playlistend': 30,  # 최대 30개로 제한
                'ignoreerrors': True,
                'no_color': True,
            }
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                print("재생목록 정보 추출 중...")
                try:
                    playlist_info = ydl.extract_info(playlist_url, download=False)
                    print(f"재생목록 정보 추출 완료: {type(playlist_info)}")
                    
                    if playlist_info:
                        print(f"재생목록 제목: {playlist_info.get('title', 'Unknown')}")
                        print(f"재생목록 항목 수: {len(playlist_info.get('entries', []))}")
                    
                except Exception as e:
                    print(f"재생목록 추출 오류: {e}")
                    return []
                
                if not playlist_info:
                    print("재생목록 정보를 가져올 수 없습니다.")
                    return []
                
                videos = []
                entries = playlist_info.get('entries', [])
                
                if entries:
                    valid_entries = [e for e in entries if e and e.get('id')]
                    print(f"유효한 항목: {len(valid_entries)}개")
                    
                    for i, entry in enumerate(valid_entries[:20]):  # 최대 20개로 제한
                        try:
                            print(f"처리 중: {i+1}/{min(len(valid_entries), 20)} - ID: {entry['id']}")
                            print(f"  제목: {entry.get('title', 'Unknown')}")
                            
                            video_url = f"https://www.youtube.com/watch?v={entry['id']}"
                            
                            video_info = {
                                'title': entry.get('title', 'Unknown Title'),
                                'uploader': entry.get('uploader', 'Unknown Artist'),
                                'duration': entry.get('duration', 0),
                                'thumbnail': f"https://img.youtube.com/vi/{entry['id']}/maxresdefault.jpg",
                                'video_id': entry['id'],
                                'youtube_url': video_url,
                                'description': entry.get('description', ''),
                            }
                            videos.append(video_info)
                            print(f"  ✓ 추가됨: {video_info['title'][:50]}")
                            
                        except Exception as e:
                            print(f"비디오 {i+1} 처리 오류: {e}")
                            continue
                        
                        # API 제한 방지
                        if i % 10 == 9:
                            import time
                            print("API 제한 방지 대기...")
                            time.sleep(0.5)
                else:
                    print("재생목록에 항목이 없습니다.")
                
                print(f"재생목록 처리 완료: {len(videos)}개 비디오 성공")
                return videos
                
        except Exception as e:
            print(f"재생목록 처리 중 전체 오류 발생: {e}")
            import traceback
            traceback.print_exc()
            return []
    
    def is_playlist_url(self, url: str) -> bool:
        """URL이 재생목록인지 확인"""
        playlist_indicators = [
            'list=',
            '/playlist?',
            'youtube.com/playlist',
            'youtube.com/channel/',
            'youtube.com/c/',
            'youtube.com/user/',
            '@'  # 새로운 YouTube 핸들 형식
        ]
        
        return any(indicator in url for indicator in playlist_indicators)

class VideoManager:
    """비디오 관리 클래스"""
    
    def __init__(self):
        self.downloader = VideoDownloader()
        self.download_queue = []
        self.currently_downloading = set()
    
    def queue_download(self, youtube_url: str, video_id: str, title: str = "", artist: str = ""):
        """다운로드 큐에 추가"""
        if video_id not in self.currently_downloading and not self.downloader.is_video_downloaded(video_id):
            self.download_queue.append({
                'url': youtube_url,
                'video_id': video_id,
                'title': title,
                'artist': artist
            })
            self.process_download_queue()
    
    def process_download_queue(self):
        """다운로드 큐 처리"""
        if self.download_queue and len(self.currently_downloading) < 2:  # 최대 2개 동시 다운로드
            video_info = self.download_queue.pop(0)
            video_id = video_info['video_id']
            
            self.currently_downloading.add(video_id)
            
            # 다운로드 완료 시그널 연결
            def on_completed(completed_video_id, path):
                if completed_video_id == video_id:
                    self.currently_downloading.discard(video_id)
                    self.process_download_queue()  # 다음 다운로드 처리
            
            def on_error(error_video_id, error_msg):
                if error_video_id == video_id:
                    self.currently_downloading.discard(video_id)
                    self.process_download_queue()  # 다음 다운로드 처리
                    print(f"Download error for {video_id}: {error_msg}")
            
            self.downloader.download_completed.connect(on_completed)
            self.downloader.download_error.connect(on_error)
            
            # 다운로드 시작
            self.downloader.download_video(
                video_info['url'],
                video_id,
                video_info['title'],
                video_info['artist']
            )
    
    def get_local_video_path(self, video_id: str) -> Optional[str]:
        """로컬 비디오 파일 경로 반환"""
        return self.downloader.get_local_video_path(video_id)
    
    def is_video_available_locally(self, video_id: str) -> bool:
        """로컬에 비디오가 있는지 확인"""
        return self.downloader.is_video_downloaded(video_id)

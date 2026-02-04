import requests
import json
import re
from typing import List, Dict, Optional

class YouTubeAPI:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://www.googleapis.com/youtube/v3"
        
    def search_videos(self, query: str, max_results: int = 5) -> List[Dict]:
        """유튜브에서 비디오 검색"""
        search_url = f"{self.base_url}/search"
        
        params = {
            'part': 'snippet',
            'q': query,
            'type': 'video',
            'maxResults': max_results,
            'key': self.api_key,
            'order': 'relevance',
            'videoDuration': 'any',
            'videoEmbeddable': 'true'
        }
        
        try:
            response = requests.get(search_url, params=params)
            response.raise_for_status()
            
            data = response.json()
            
            videos = []
            for item in data.get('items', []):
                video_info = {
                    'video_id': item['id']['videoId'],
                    'title': item['snippet']['title'],
                    'description': item['snippet']['description'],
                    'channel_title': item['snippet']['channelTitle'],
                    'published_at': item['snippet']['publishedAt'],
                    'thumbnail_url': item['snippet']['thumbnails']['default']['url']
                }
                videos.append(video_info)
            
            return videos
            
        except requests.exceptions.RequestException as e:
            print(f"YouTube API 요청 오류: {e}")
            return []
        except Exception as e:
            print(f"비디오 검색 중 오류 발생: {e}")
            return []
    
    def get_video_details(self, video_id: str) -> Optional[Dict]:
        """특정 비디오의 상세 정보 조회"""
        details_url = f"{self.base_url}/videos"
        
        params = {
            'part': 'snippet,statistics,contentDetails',
            'id': video_id,
            'key': self.api_key
        }
        
        try:
            response = requests.get(details_url, params=params)
            response.raise_for_status()
            
            data = response.json()
            
            if not data.get('items'):
                return None
                
            item = data['items'][0]
            
            video_details = {
                'video_id': video_id,
                'title': item['snippet']['title'],
                'description': item['snippet']['description'],
                'channel_title': item['snippet']['channelTitle'],
                'view_count': int(item['statistics'].get('viewCount', 0)),
                'like_count': int(item['statistics'].get('likeCount', 0)),
                'duration': item['contentDetails']['duration'],
                'published_at': item['snippet']['publishedAt']
            }
            
            return video_details
            
        except requests.exceptions.RequestException as e:
            print(f"YouTube API 요청 오류: {e}")
            return None
        except Exception as e:
            print(f"비디오 상세 정보 조회 중 오류 발생: {e}")
            return None
    
    def find_official_music_video(self, title: str, artist: str) -> Optional[Dict]:
        """공식 뮤직비디오 검색 (우선순위 로직 포함)"""
        # 검색 쿼리 생성
        queries = [
            f"{artist} {title} official music video",
            f"{artist} {title} official video",
            f"{artist} {title} music video",
            f"{title} {artist} official",
            f"{title} {artist}"
        ]
        
        for query in queries:
            videos = self.search_videos(query, max_results=10)
            
            if not videos:
                continue
                
            # 공식 비디오 우선순위 점수 계산
            scored_videos = []
            
            for video in videos:
                score = self._calculate_official_score(video, title, artist)
                scored_videos.append((video, score))
            
            # 점수순 정렬
            scored_videos.sort(key=lambda x: x[1], reverse=True)
            
            # 가장 높은 점수의 비디오가 임계값 이상이면 반환
            if scored_videos and scored_videos[0][1] > 50:
                best_video = scored_videos[0][0]
                
                # 상세 정보 추가
                details = self.get_video_details(best_video['video_id'])
                if details:
                    best_video.update(details)
                
                return best_video
        
        return None
    
    def _calculate_official_score(self, video: Dict, title: str, artist: str) -> int:
        """공식 비디오 점수 계산"""
        score = 0
        
        video_title = video['title'].lower()
        channel_title = video['channel_title'].lower()
        description = video['description'].lower()
        
        title_lower = title.lower()
        artist_lower = artist.lower()
        
        # 채널명이 아티스트명과 유사한지 확인
        if artist_lower in channel_title or self._fuzzy_match(artist_lower, channel_title):
            score += 30
        
        # 제목에 'official' 포함
        if 'official' in video_title:
            score += 25
        
        # 제목에 'music video' 포함
        if 'music video' in video_title or 'mv' in video_title:
            score += 20
        
        # 제목이 정확히 매치되는지 확인
        if title_lower in video_title and artist_lower in video_title:
            score += 15
        
        # 설명에 공식 관련 키워드
        official_keywords = ['official', 'music video', 'official music video']
        for keyword in official_keywords:
            if keyword in description:
                score += 10
                break
        
        # VEVO, 공식 음악 채널 등
        official_indicators = ['vevo', 'records', 'music', 'entertainment', 'official']
        for indicator in official_indicators:
            if indicator in channel_title:
                score += 15
                break
        
        # 제목 길이가 너무 길면 감점 (리믹스, 커버 등 제외)
        if len(video_title) > 100:
            score -= 10
        
        # 라이브, 커버, 리믹스 등은 감점
        negative_keywords = ['live', 'cover', 'remix', 'acoustic', 'karaoke', 'instrumental']
        for keyword in negative_keywords:
            if keyword in video_title:
                score -= 15
        
        return max(0, score)
    
    def _fuzzy_match(self, text1: str, text2: str, threshold: float = 0.7) -> bool:
        """간단한 유사도 매칭"""
        # 단순한 포함 관계 확인
        words1 = set(text1.split())
        words2 = set(text2.split())
        
        if not words1 or not words2:
            return False
        
        intersection = len(words1.intersection(words2))
        union = len(words1.union(words2))
        
        similarity = intersection / union if union > 0 else 0
        return similarity >= threshold
    
    def get_best_alternative(self, title: str, artist: str) -> Optional[Dict]:
        """공식 뮤직비디오를 찾지 못했을 때 최고의 대안 검색"""
        query = f"{title} {artist}"
        videos = self.search_videos(query, max_results=10)
        
        if not videos:
            return None
        
        # 조회수 기반으로 정렬하기 위해 상세 정보 조회
        detailed_videos = []
        for video in videos:
            details = self.get_video_details(video['video_id'])
            if details:
                detailed_videos.append(details)
        
        if not detailed_videos:
            return videos[0]  # 상세 정보를 가져올 수 없으면 첫 번째 결과 반환
        
        # 조회수 순으로 정렬
        detailed_videos.sort(key=lambda x: x.get('view_count', 0), reverse=True)
        
        return detailed_videos[0]

def test_youtube_api():
    """YouTube API 테스트 함수"""
    # 테스트용 - 실제 API 키 필요
    api_key = "YOUR_API_KEY_HERE"  # 실제 API 키로 교체 필요
    
    if api_key == "YOUR_API_KEY_HERE":
        print("YouTube API 키를 설정해주세요.")
        return
    
    youtube = YouTubeAPI(api_key)
    
    # 테스트 검색
    result = youtube.find_official_music_video("Shape of You", "Ed Sheeran")
    
    if result:
        print("검색 결과:")
        print(f"제목: {result['title']}")
        print(f"채널: {result['channel_title']}")
        print(f"비디오 ID: {result['video_id']}")
        print(f"조회수: {result.get('view_count', '정보 없음')}")
    else:
        print("검색 결과를 찾을 수 없습니다.")

if __name__ == "__main__":
    test_youtube_api()

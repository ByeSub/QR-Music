#!/usr/bin/env python3
"""
오디오 재생 테스트 스크립트
"""

import os
import sys
import tempfile
import time

def test_audio_playback(video_path):
    """비디오 파일의 오디오 재생 테스트"""
    
    print(f"오디오 재생 테스트: {os.path.basename(video_path)}")
    
    if not os.path.exists(video_path):
        print(f"파일이 존재하지 않습니다: {video_path}")
        return False
    
    try:
        # 라이브러리 import 테스트
        print("라이브러리 로딩 중...")
        from moviepy.editor import VideoFileClip
        import pygame
        
        print("비디오 클립 로딩 중...")
        video = VideoFileClip(video_path)
        
        if video.audio is None:
            print("이 비디오에는 오디오가 없습니다.")
            return False
        
        print("오디오 추출 중...")
        # 임시 파일 생성
        temp_audio = tempfile.mktemp(suffix='.wav')
        
        # 오디오를 WAV로 저장
        video.audio.write_audiofile(temp_audio, verbose=False, logger=None)
        
        print("pygame 초기화 중...")
        pygame.mixer.init()
        
        print("오디오 재생 시작...")
        pygame.mixer.music.load(temp_audio)
        pygame.mixer.music.play()
        
        # 10초간 재생 테스트
        print("10초간 재생 중...")
        for i in range(10):
            if pygame.mixer.music.get_busy():
                print(f"재생 중... {i+1}/10")
                time.sleep(1)
            else:
                print("재생 완료됨")
                break
        
        # 정리
        pygame.mixer.music.stop()
        pygame.mixer.quit()
        
        if os.path.exists(temp_audio):
            os.unlink(temp_audio)
        
        video.close()
        
        print("오디오 재생 테스트 성공!")
        return True
        
    except Exception as e:
        print(f"오디오 재생 테스트 실패: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    # downloads 폴더에서 첫 번째 비디오 파일 찾기
    downloads_path = os.path.join(os.path.dirname(__file__), "downloads")
    
    if os.path.exists(downloads_path):
        video_files = [f for f in os.listdir(downloads_path) if f.endswith('.mp4')]
        
        if video_files:
            video_path = os.path.join(downloads_path, video_files[0])
            test_audio_playback(video_path)
        else:
            print("downloads 폴더에 비디오 파일이 없습니다.")
    else:
        print("downloads 폴더가 존재하지 않습니다.")

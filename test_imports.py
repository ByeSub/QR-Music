import sys
import os

# 사용자 패키지 경로 추가
user_packages = r"C:\Users\iroyd\AppData\Roaming\Python\Python311\site-packages"
if os.path.exists(user_packages) and user_packages not in sys.path:
    sys.path.insert(0, user_packages)

try:
    import moviepy.editor
    print("moviepy import 성공!")
except ImportError as e:
    print(f"moviepy import 실패: {e}")

try:
    import pygame
    print("pygame import 성공!")
except ImportError as e:
    print(f"pygame import 실패: {e}")

print("라이브러리 테스트 완료!")

import qrcode
import json
import os
from PIL import Image, ImageDraw, ImageFont

def generate_qr_code(url: str, filename: str = "music_system_qr.png", 
                    logo_path: str = None, title: str = "QR Music System"):
    """QR 코드 생성"""
    
    # QR 코드 생성
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_H,  # 높은 오류 수정 레벨
        box_size=10,
        border=4,
    )
    
    qr.add_data(url)
    qr.make(fit=True)
    
    # QR 코드 이미지 생성
    qr_img = qr.make_image(fill_color="black", back_color="white")
    
    # 로고 추가 (선택사항)
    if logo_path and os.path.exists(logo_path):
        try:
            logo = Image.open(logo_path)
            
            # 로고 크기 조정 (QR 코드의 10% 크기)
            qr_width, qr_height = qr_img.size
            logo_size = min(qr_width, qr_height) // 10
            logo = logo.resize((logo_size, logo_size), Image.Resampling.LANCZOS)
            
            # 로고를 중앙에 배치
            logo_pos = ((qr_width - logo_size) // 2, (qr_height - logo_size) // 2)
            qr_img.paste(logo, logo_pos)
            
        except Exception as e:
            print(f"로고 추가 중 오류 발생: {e}")
    
    # 제목과 설명이 포함된 최종 이미지 생성
    final_width = qr_img.width + 100  # 여백
    final_height = qr_img.height + 200  # 제목과 설명을 위한 공간
    
    final_img = Image.new('RGB', (final_width, final_height), 'white')
    
    # QR 코드를 중앙에 배치
    qr_pos = (50, 100)
    final_img.paste(qr_img, qr_pos)
    
    # 텍스트 추가
    try:
        # 폰트 설정 (시스템에 따라 다를 수 있음)
        try:
            title_font = ImageFont.truetype("arial.ttf", 32)
            desc_font = ImageFont.truetype("arial.ttf", 20)
        except:
            title_font = ImageFont.load_default()
            desc_font = ImageFont.load_default()
        
        draw = ImageDraw.Draw(final_img)
        
        # 제목
        title_bbox = draw.textbbox((0, 0), title, font=title_font)
        title_width = title_bbox[2] - title_bbox[0]
        title_x = (final_width - title_width) // 2
        draw.text((title_x, 30), title, font=title_font, fill='black')
        
        # 설명
        description = "스마트폰으로 QR 코드를 스캔하여\n노래를 신청하세요!"
        desc_lines = description.split('\n')
        
        for i, line in enumerate(desc_lines):
            desc_bbox = draw.textbbox((0, 0), line, font=desc_font)
            desc_width = desc_bbox[2] - desc_bbox[0]
            desc_x = (final_width - desc_width) // 2
            desc_y = qr_pos[1] + qr_img.height + 20 + (i * 30)
            draw.text((desc_x, desc_y), line, font=desc_font, fill='gray')
            
    except Exception as e:
        print(f"텍스트 추가 중 오류 발생: {e}")
    
    # 이미지 저장
    final_img.save(filename)
    print(f"QR 코드가 생성되었습니다: {filename}")
    
    return filename

def main():
    """메인 함수"""
    # 설정 파일에서 서버 정보 로드
    config_path = os.path.join(os.path.dirname(__file__), 'config', 'config.json')
    
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        host = config['server']['host']
        port = config['server']['port']
        
        # 로컬 IP 주소 자동 감지
        if host == "0.0.0.0":
            import socket
            hostname = socket.gethostname()
            local_ip = socket.gethostbyname(hostname)
            server_url = f"http://{local_ip}:{port}"
        else:
            server_url = f"http://{host}:{port}"
            
    except Exception as e:
        print(f"설정 파일 로드 오류: {e}")
        server_url = "http://localhost:5000"
    
    print(f"QR 코드 생성 중...")
    print(f"서버 URL: {server_url}")
    
    # QR 코드 생성
    qr_filename = generate_qr_code(
        url=server_url,
        filename="qr_code_music_system.png",
        title="🎵 QR Music System"
    )
    
    print(f"QR 코드가 생성되었습니다: {qr_filename}")
    print("이 QR 코드를 출력하여 사용자들이 스캔할 수 있도록 배치하세요.")
    
    # 브라우저에서 미리보기 (선택사항)
    try:
        import webbrowser
        import os
        
        reply = input("생성된 QR 코드를 브라우저에서 보시겠습니까? (y/n): ")
        if reply.lower() in ['y', 'yes', '예']:
            webbrowser.open('file://' + os.path.realpath(qr_filename))
            
    except Exception as e:
        print(f"브라우저 열기 오류: {e}")

if __name__ == "__main__":
    main()

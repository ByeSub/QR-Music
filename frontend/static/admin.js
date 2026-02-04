// DOM 요소들
const loginScreen = document.getElementById('loginScreen')
const adminDashboard = document.getElementById('adminDashboard')
const loginForm = document.getElementById('loginForm')
const loginMessage = document.getElementById('loginMessage')

// 관리자 제어 요소들
const currentSongDiv = document.getElementById('currentSong')
const adminQueueDiv = document.getElementById('adminQueue')

// 텍스트 제어
const displayText = document.getElementById('displayText')
const fontSize = document.getElementById('fontSize')
const fontSizeValue = document.getElementById('fontSizeValue')
const textColor = document.getElementById('textColor')
const backgroundColor = document.getElementById('backgroundColor')
const textPosition = document.getElementById('textPosition')

// 이미지 제어
const imageFile = document.getElementById('imageFile')
const imagePreview = document.getElementById('imagePreview')
const imageSize = document.getElementById('imageSize')
const imageSizeValue = document.getElementById('imageSizeValue')
const imagePosition = document.getElementById('imagePosition')

// 그리기 제어
const penColor = document.getElementById('penColor')
const penWidth = document.getElementById('penWidth')
const penWidthValue = document.getElementById('penWidthValue')

// Socket.IO 연결
const socket = io()

// 전역 변수
let isLoggedIn = false
let currentImageData = null

// 페이지 로드 시 초기화
document.addEventListener('DOMContentLoaded', function () {
   setupEventListeners()
   setupSocketListeners()
   updateRangeValues()
})

// 이벤트 리스너 설정
function setupEventListeners() {
   // 로그인
   loginForm.addEventListener('submit', handleLogin)
   document.getElementById('logoutBtn').addEventListener('click', handleLogout)

   // 재생 제어
   document.getElementById('skipBtn').addEventListener('click', () => {
      socket.emit('play_next_song')
   })

   // 텍스트 제어
   document.getElementById('showTextBtn').addEventListener('click', showText)
   document.getElementById('hideTextBtn').addEventListener('click', hideText)

   // 이미지 제어
   imageFile.addEventListener('change', handleImageUpload)
   document.getElementById('showImageBtn').addEventListener('click', showImage)
   document.getElementById('hideImageBtn').addEventListener('click', hideImage)

   // 그리기 제어
   document.getElementById('enableDrawingBtn').addEventListener('click', enableDrawing)
   document.getElementById('disableDrawingBtn').addEventListener('click', disableDrawing)
   document.getElementById('clearDrawingBtn').addEventListener('click', clearDrawing)

   // 시스템 제어
   document.getElementById('clearAllBtn').addEventListener('click', clearAll)
   document.getElementById('refreshQueueBtn').addEventListener('click', refreshQueue)

   // 범위 입력 이벤트
   fontSize.addEventListener('input', updateRangeValues)
   imageSize.addEventListener('input', updateRangeValues)
   penWidth.addEventListener('input', updateRangeValues)
}

// 소켓 이벤트 리스너 설정
function setupSocketListeners() {
   socket.on('connect', function () {
      console.log('관리자: 서버에 연결되었습니다.')
      if (isLoggedIn) {
         refreshQueue()
      }
   })

   socket.on('disconnect', function () {
      console.log('관리자: 서버 연결이 끊어졌습니다.')
   })

   socket.on('queue_update', function (data) {
      updateAdminQueue(data.queue)
   })

   socket.on('play_song', function (data) {
      updateCurrentSong(data)
   })

   socket.on('new_song_request', function (data) {
      refreshQueue()
   })
}

// 로그인 처리
async function handleLogin(e) {
   e.preventDefault()

   const username = document.getElementById('username').value
   const password = document.getElementById('password').value

   try {
      const response = await fetch('/api/admin/login', {
         method: 'POST',
         headers: {
            'Content-Type': 'application/json',
         },
         body: JSON.stringify({ username, password }),
      })

      const result = await response.json()

      if (result.success) {
         isLoggedIn = true
         loginScreen.style.display = 'none'
         adminDashboard.style.display = 'block'
         refreshQueue()
         showLoginMessage('로그인 성공!', 'success')
      } else {
         showLoginMessage(result.message, 'error')
      }
   } catch (error) {
      console.error('로그인 오류:', error)
      showLoginMessage('네트워크 오류가 발생했습니다.', 'error')
   }
}

// 로그아웃 처리
function handleLogout() {
   isLoggedIn = false
   loginScreen.style.display = 'flex'
   adminDashboard.style.display = 'none'
   loginForm.reset()
}

// 로그인 메시지 표시
function showLoginMessage(message, type) {
   loginMessage.textContent = message
   loginMessage.className = `message ${type}`
   loginMessage.style.display = 'block'

   setTimeout(() => {
      loginMessage.style.display = 'none'
   }, 3000)
}

// 범위 입력값 업데이트
function updateRangeValues() {
   fontSizeValue.textContent = fontSize.value + 'px'
   imageSizeValue.textContent = imageSize.value + '%'
   penWidthValue.textContent = penWidth.value + 'px'
}

// 텍스트 표시
async function showText() {
   const text = displayText.value.trim()

   if (!text) {
      alert('표시할 텍스트를 입력해주세요.')
      return
   }

   const data = {
      type: 'text',
      action: 'show',
      content: text,
      fontSize: fontSize.value,
      textColor: textColor.value,
      backgroundColor: backgroundColor.value,
      position: textPosition.value,
   }

   await sendAdminControl(data)
}

// 텍스트 숨김
async function hideText() {
   const data = {
      type: 'text',
      action: 'hide',
   }

   await sendAdminControl(data)
}

// 이미지 업로드 처리
function handleImageUpload(e) {
   const file = e.target.files[0]

   if (!file) {
      return
   }

   if (!file.type.startsWith('image/')) {
      alert('이미지 파일만 업로드 가능합니다.')
      return
   }

   const reader = new FileReader()

   reader.onload = function (e) {
      currentImageData = e.target.result

      // 미리보기 표시
      imagePreview.innerHTML = `
            <img src="${currentImageData}" alt="이미지 미리보기">
        `
   }

   reader.readAsDataURL(file)
}

// 이미지 표시
async function showImage() {
   if (!currentImageData) {
      alert('먼저 이미지 파일을 선택해주세요.')
      return
   }

   const data = {
      type: 'image',
      action: 'show',
      imageData: currentImageData,
      size: imageSize.value,
      position: imagePosition.value,
   }

   await sendAdminControl(data)
}

// 이미지 숨김
async function hideImage() {
   const data = {
      type: 'image',
      action: 'hide',
   }

   await sendAdminControl(data)
}

// 그리기 모드 활성화
async function enableDrawing() {
   const data = {
      type: 'drawing',
      action: 'enable',
      penColor: penColor.value,
      penWidth: penWidth.value,
   }

   await sendAdminControl(data)
}

// 그리기 모드 비활성화
async function disableDrawing() {
   const data = {
      type: 'drawing',
      action: 'disable',
   }

   await sendAdminControl(data)
}

// 그림 지우기
async function clearDrawing() {
   const data = {
      type: 'drawing',
      action: 'clear',
   }

   await sendAdminControl(data)
}

// 모든 오버레이 제거
async function clearAll() {
   const data = {
      type: 'system',
      action: 'clear_all',
   }

   await sendAdminControl(data)
}

// 관리자 제어 명령 전송
async function sendAdminControl(data) {
   try {
      const response = await fetch('/api/admin/control', {
         method: 'POST',
         headers: {
            'Content-Type': 'application/json',
         },
         body: JSON.stringify(data),
      })

      const result = await response.json()

      if (!result.success) {
         console.error('제어 명령 오류:', result.message)
         alert('제어 명령 전송에 실패했습니다: ' + result.message)
      }
   } catch (error) {
      console.error('제어 명령 전송 오류:', error)
      alert('네트워크 오류가 발생했습니다.')
   }
}

// 대기열 새로고침
async function refreshQueue() {
   try {
      const response = await fetch('/api/queue')
      const result = await response.json()

      if (result.success) {
         updateAdminQueue(result.queue)
      }
   } catch (error) {
      console.error('대기열 새로고침 오류:', error)
   }
}

// 관리자 대기열 업데이트
function updateAdminQueue(queue) {
   if (!queue || queue.length === 0) {
      adminQueueDiv.innerHTML = `
            <div style="text-align: center; padding: 20px; color: #666;">
                현재 대기 중인 곡이 없습니다.
            </div>
        `
      return
   }

   const queueHTML = queue
      .map((song, index) => {
         const position = index + 1
         const requesterText = song.requester_name || '익명'

         return `
            <div class="queue-item">
                <div class="song-title">${position}. ${escapeHtml(song.title)} - ${escapeHtml(song.artist)}</div>
                <div class="song-details">
                    <span>신청자: ${escapeHtml(requesterText)}</span>
                    <span>${new Date(song.created_at).toLocaleTimeString()}</span>
                </div>
                ${
                   song.youtube_title
                      ? `
                    <div style="font-size: 0.8rem; color: #888; margin-top: 5px;">
                        🎥 ${escapeHtml(song.youtube_title)}
                    </div>
                `
                      : ''
                }
            </div>
        `
      })
      .join('')

   adminQueueDiv.innerHTML = queueHTML
}

// 현재 재생 곡 업데이트
function updateCurrentSong(songData) {
   if (!songData) {
      currentSongDiv.innerHTML = '<p>재생 중인 곡이 없습니다.</p>'
      return
   }

   const requesterText = songData.requester_name && songData.requester_name !== 'System' ? `신청: ${songData.requester_name}` : songData.requester_name === 'System' ? '기본 재생목록' : '신청자 정보 없음'

   currentSongDiv.innerHTML = `
        <div class="current-song-info">
            <h3>${escapeHtml(songData.title)}</h3>
            <p><strong>아티스트:</strong> ${escapeHtml(songData.artist)}</p>
            <p><strong>${requesterText}</strong></p>
            ${
               songData.youtube_title
                  ? `
                <p style="font-size: 0.9rem; opacity: 0.8;">
                    🎥 ${escapeHtml(songData.youtube_title)}
                </p>
            `
                  : ''
            }
        </div>
    `
}

// HTML 이스케이프 함수
function escapeHtml(text) {
   if (!text) return ''

   const map = {
      '&': '&amp;',
      '<': '&lt;',
      '>': '&gt;',
      '"': '&quot;',
      "'": '&#039;',
   }

   return text.toString().replace(/[&<>"']/g, function (m) {
      return map[m]
   })
}

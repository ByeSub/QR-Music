// DOM 요소들
const songForm = document.getElementById('songRequestForm')
const messageDiv = document.getElementById('message')
const queueDiv = document.getElementById('currentQueue')
const submitBtn = songForm.querySelector('.submit-btn')
const btnText = submitBtn.querySelector('.btn-text')
const btnLoading = submitBtn.querySelector('.btn-loading')

// Socket.IO 연결
const socket = io()

// 페이지 로드 시 초기화
document.addEventListener('DOMContentLoaded', function () {
   loadQueue()
   setupSocketListeners()
})

// 소켓 이벤트 리스너 설정
function setupSocketListeners() {
   socket.on('connect', function () {
      console.log('서버에 연결되었습니다.')
      showMessage('서버에 연결되었습니다.', 'success')
   })

   socket.on('disconnect', function () {
      console.log('서버 연결이 끊어졌습니다.')
      showMessage('서버 연결이 끊어졌습니다. 새로고침해주세요.', 'error')
   })

   socket.on('queue_update', function (data) {
      updateQueueDisplay(data.queue)
   })

   socket.on('new_song_request', function (data) {
      // 새 신청곡이 추가되면 대기열 다시 로드
      loadQueue()
   })
}

// 노래 신청 폼 제출
songForm.addEventListener('submit', async function (e) {
   e.preventDefault()

   const title = document.getElementById('title').value.trim()
   const artist = document.getElementById('artist').value.trim()
   const requesterName = document.getElementById('requesterName').value.trim()

   if (!title || !artist) {
      showMessage('곡 제목과 가수를 모두 입력해주세요.', 'error')
      return
   }

   // 버튼 로딩 상태로 변경
   setButtonLoading(true)

   try {
      const response = await fetch('/api/request_song', {
         method: 'POST',
         headers: {
            'Content-Type': 'application/json',
         },
         body: JSON.stringify({
            title: title,
            artist: artist,
            requester_name: requesterName,
         }),
      })

      const result = await response.json()

      if (result.success) {
         showMessage(result.message, 'success')

         // 폼 초기화
         songForm.reset()

         // 대기열 갱신
         setTimeout(() => {
            loadQueue()
         }, 1000)
      } else {
         showMessage(result.message || '신청 처리 중 오류가 발생했습니다.', 'error')
      }
   } catch (error) {
      console.error('신청 오류:', error)
      showMessage('네트워크 오류가 발생했습니다. 다시 시도해주세요.', 'error')
   } finally {
      setButtonLoading(false)
   }
})

// 버튼 로딩 상태 설정
function setButtonLoading(isLoading) {
   if (isLoading) {
      submitBtn.disabled = true
      btnText.style.display = 'none'
      btnLoading.style.display = 'inline'
   } else {
      submitBtn.disabled = false
      btnText.style.display = 'inline'
      btnLoading.style.display = 'none'
   }
}

// 메시지 표시
function showMessage(message, type = 'info') {
   messageDiv.textContent = message
   messageDiv.className = `message ${type}`
   messageDiv.style.display = 'block'

   // 3초 후 메시지 숨김
   setTimeout(() => {
      messageDiv.style.display = 'none'
   }, 3000)
}

// 대기열 로드
async function loadQueue() {
   try {
      const response = await fetch('/api/queue')
      const result = await response.json()

      if (result.success) {
         updateQueueDisplay(result.queue)
      } else {
         console.error('대기열 로드 오류:', result.message)
      }
   } catch (error) {
      console.error('대기열 로드 오류:', error)
      queueDiv.innerHTML = '<p class="loading">대기열을 불러올 수 없습니다.</p>'
   }
}

// 대기열 표시 업데이트
function updateQueueDisplay(queue) {
   if (!queue || queue.length === 0) {
      queueDiv.innerHTML = `
            <div class="empty-queue">
                <p>🎵 현재 대기 중인 곡이 없습니다.</p>
                <p>첫 번째 신청자가 되어보세요!</p>
            </div>
        `
      return
   }

   const queueHTML = queue
      .map((song, index) => {
         const position = index + 1
         const requesterText = song.requester_name ? `신청: ${song.requester_name}` : '익명 신청'

         return `
            <div class="queue-item">
                <div class="song-info">
                    <div class="song-details">
                        <div class="song-title">${position}. ${escapeHtml(song.title)}</div>
                        <div class="song-artist">${escapeHtml(song.artist)}</div>
                    </div>
                    <div class="requester">${escapeHtml(requesterText)}</div>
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

   queueDiv.innerHTML = queueHTML
}

// HTML 이스케이프 함수
function escapeHtml(text) {
   const map = {
      '&': '&amp;',
      '<': '&lt;',
      '>': '&gt;',
      '"': '&quot;',
      "'": '&#039;',
   }

   return text.replace(/[&<>"']/g, function (m) {
      return map[m]
   })
}

// 주기적으로 대기열 갱신 (30초마다)
setInterval(loadQueue, 30000)

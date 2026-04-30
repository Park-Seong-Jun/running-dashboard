# Running-dashboard-2026

Dashboard for runner using Garmin

## 🚀 매일 사용하는 커맨드

### 대시보드 실행

```bash
# 1. 프로젝트 폴더로 이동
cd running-dashboard

# 2. 가상환경 활성화
venv\Scripts\activate        # Command Prompt
source venv/Scripts/activate  # Git Bash

# 3. 최신 데이터 동기화
python -m scripts.initial_sync

# 4. 대시보드 실행
streamlit run dashboard/app.py

# 5. 브라우저 접속
http://localhost:8501
```

### 깃허브 업로드

```bash
# 변경사항 저장 후 깃허브에 올리기
git add .
git commit -m "feat: 변경 내용 설명"
git push origin main
```

### 자주 쓰는 커밋 메시지 형식

```bash
git commit -m "feat: 새 기능 추가"     # 기능 추가
git commit -m "fix: 버그 수정"          # 버그 수정
git commit -m "docs: 문서 수정"         # README 등 문서
git commit -m "style: UI 수정"          # 화면 변경
```

#!/bin/bash

# --- 스크립트 설정 ---

# 가상 환경 디렉토리 경로 (현재 디렉토리에 .venv가 있다고 가정)
VENV_DIR=".venv"

# 실행할 Python 스크립트 파일명
SCRIPT_NAME="skill_builder.py"

# --- 실행 로직 ---

echo "========================================"
echo "Python 가상 환경 실행 및 스크립트 실행"
echo "========================================"

# 1. 가상 환경 디렉토리 확인
if [ ! -d "$VENV_DIR" ]; then
    echo "오류: 가상 환경 디렉토리 ($VENV_DIR)가 현재 위치에 없습니다."
    echo "먼저 'python3 -m venv .venv' 명령으로 가상 환경을 생성하거나 경로를 확인하세요."
    exit 1
fi

# 2. 실행할 스크립트 파일 확인
if [ ! -f "$SCRIPT_NAME" ]; then
    echo "오류: 실행할 스크립트 파일 ($SCRIPT_NAME)이 현재 위치에 없습니다."
    exit 1
fi

# 3. 가상 환경 활성화
echo "✅ 가상 환경을 활성화합니다: $VENV_DIR"
source "$VENV_DIR/bin/activate"

# 4. 가상 환경의 python3으로 스크립트 실행
echo "▶️ $SCRIPT_NAME 스크립트를 실행합니다..."
# 'which python3' 명령어를 통해 가상 환경의 파이썬이 사용되는지 확인할 수 있습니다.
python3 "$SCRIPT_NAME"

# 5. 실행 결과 확인 및 비활성화
if [ $? -eq 0 ]; then
    echo "✅ 스크립트 실행이 성공적으로 완료되었습니다."
else
    echo "❌ 스크립트 실행 중 오류가 발생했습니다."
fi

echo "👋 가상 환경을 비활성화합니다."
deactivate

echo "========================================"

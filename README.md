# PC Resource Guard & Thermal Optimizer

**작성자:** 박중희 교수 (연세대학교 심리학과 겸임교수)

Windows 로컬 PC에서 **CPU·RAM 사용량**, **실시간 그래프**, **프로세스 목록**(막대 시각화), **긴급 쿨다운(보호 목록 포함)** 기능을 제공하는 경량 도구입니다.  
Python + Tkinter + `psutil` 기반입니다.

---

## 기능 요약

- 실시간 CPU / RAM / 온도(센서·추정) 대시보드 및 100 포인트 롤링 차트  
- 활성 프로세스 표시: CPU·RAM 수치와 막대, 서멀 등급(색·배지)  
- 실시간 **CPU·RAM 상위 점유** 프로세스 각 5건 요약  
- **원클릭 긴급 쿨다운**: 보호(제외) 목록 편집 후 고부하 프로세스에 대해 종료 시도 (`cooldown_excludes.json`)  
- 선택 프로세스 강제 종료 등

---

## 실행 파일 받기 (`dist/PC_Resource_Guard.exe`)

이 저장소의 **`dist`** 폴더에 빌드된 **`PC_Resource_Guard.exe`** 가 포함될 수 있으나, Git에는 용량·보안 때문에 **exe를 포함하지 않는 경우**가 많습니다. 아래 순서 중 하나로 받으면 됩니다.

### 방법 A · GitHub Actions 아티팩트 (추천 · `dist`와 동일한 산출물)

소스 저장소가 GitHub에 올라가 있고 워크플로가 실행된 경우, **최근 성공 빌드**에서 exe를 받을 수 있습니다.

1. GitHub 저장소 상단 **`Actions`** 탭으로 이동합니다.  
2. **`Build PC Resource Guard (Windows)`** 워크플로를 선택합니다.  
3. 가장 최근 **초록 체크(성공)** 가 있는 실행을 엽니다.  
4. 하단 **`Artifacts`** 영역에서 **`PC_Resource_Guard-Windows-x64`** 를 내려받습니다.  
5. 압축을 풀면 `PC_Resource_Guard.exe` 가 포함되어 있습니다.

> **워크플로 진입 바로가기**  
> GitHub 페이지 주소가 `https://github.com/<소유자>/<저장소>` 라면 브라우저에서 다음과 같이 열 수 있습니다.  
> `https://github.com/<소유자>/<저장소>/actions/workflows/build-windows.yml`

배포용 **직접 다운로드 URL**(예: Releases에 올린 `PC_Resource_Guard.exe` 한 개 링크)은 저장소 소유자가 [Releases](https://docs.github.com/repositories/releasing-projects-on-github/managing-releases-in-a-repository)에 자산을 올리면 `https://github.com/<소유자>/<저장소>/releases/latest/download/파일명.exe` 형태로 안내할 수 있습니다. 현재 레포에는 기본값으로 Actions 아티팩트 경로 위주로 두었습니다.

### 방법 B · 로컬에서 직접 빌드

저장소를 클론한 뒤 Windows에서 프로젝트 루트에서:

```bat
build_exe.bat
```

완료 후 실행 파일 위치:

`dist\PC_Resource_Guard.exe`

### 방법 C · Python으로 소스 실행

```bat
py -3 -m pip install -r requirements.txt
Run_PC_Monitor.bat
```

(또는 `python pc_monitor_optimizer.py`)

---

## 사용 방법 (요약)

1. **`PC_Resource_Guard.exe`** 또는 **`Run_PC_Monitor.bat`** 실행  
2. 오른쪽 목록에서 정렬(CPU/RAM)·프로세스 확인  
3. **긴급 쿨다운** 클릭 → 보호할 프로세스 이름을 오른쪽 목록에 두고 저장 후 실행합니다. 이후 CPU 사용률이 25%를 넘는 프로세스에 종료 시도할 수 있습니다. **`시스템 기본 보호 목록`**과 **`사용자 보호(제외) 목록`**에 있는 프로세스는 종료되지 않습니다.  
4. 종료·쿨다운은 저장되지 않은 작업이 있을 경우 데이터 손실이 있을 수 있으므로 주의  

관리자 권한으로 실행하면 일부 프로세스 접근 성공 가능성이 높아집니다.

---

## 프로젝트 구조 (참고)

| 경로 | 설명 |
|------|------|
| `pc_monitor_optimizer.py` | 메인 애플리케이션 |
| `requirements.txt` | `psutil` 등 의존성 |
| `build_exe.bat` | 로컬 PyInstaller 빌드 |
| `.github/workflows/build-windows.yml` | GitHub Actions Windows 빌드 |
| `dist/PC_Resource_Guard.exe` | 빌드 산출물(로컬 빌드 시) |
| `cooldown_excludes.json` | 실행 폴더에 생성되는 쿨다운 보호 목록(선택) |

---

## 작성자

**박중희 교수** — 연세대학교 심리학과 겸임교수

(문서 상단에도 동일 정보를 두었습니다.)

---

## 배지 (Actions 상태)

저장소를 GitHub에 푸시한 뒤 **README 상단 주소와 `<소유자>/<저장소>`** 에 맞게 아래 줄의 `OWNER`, `REPO` 를 바꿔 두면 빌드 상태가 표시됩니다.

```markdown
[![Build PC Resource Guard (Windows)](https://github.com/OWNER/REPO/actions/workflows/build-windows.yml/badge.svg)](https://github.com/OWNER/REPO/actions/workflows/build-windows.yml)
```

GitHub 렌더링용으로 주소만 바꿔 같은 줄 한 개를 넣어도 됩니다.

※ 이 저장소의 실제 `OWNER` / `REPO` 는 사용자 GitHub 설정에 따라 다릅니다.

---

## 라이선스 및 면책

본 도구는 **교육·모니터링 목적**으로 제공됩니다. 프로세스 강제 종료 및 긴급 쿨다운으로 인한 **시스템·데이터 손실 또는 서비스 중단은 사용자 책임** 하에 이용해 주세요.

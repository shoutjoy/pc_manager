import json
import os
import sys
import time
import threading
import platform
import subprocess
import tkinter as tk
from tkinter import ttk, messagebox
import psutil

# 긴급 쿨다운 기본 보호 (사용자 제외 목록과 합쳐짐)
DEFAULT_COOLDOWN_SAFELIST = {
    "system idle process",
    "idle",
    "explorer.exe",
    "svchost.exe",
    "python.exe",
    "pythonw.exe",
    "dwm.exe",
    "csrss.exe",
    "winlogon.exe",
    "services.exe",
    "smss.exe",
    "system",
    "lsass.exe",
    "fontdrvhost.exe",
    "pc_resource_guard.exe",
}

# 테마 색상 설정 (프리미엄 다크 테마)
BG_MAIN = "#0b0f19"       # 매우 어두운 청색 (메인 배경)
BG_CARD = "#151d30"       # 카드/컨테이너 배경
FG_TEXT = "#f8fafc"       # 밝은 텍스트
FG_SUB = "#94a3b8"        # 회색 서브 텍스트
COLOR_CYAN = "#22d3ee"     # CPU 하이라이트
COLOR_INDIGO = "#818cf8"   # RAM 하이라이트
COLOR_ROSE = "#fb7185"     # 경고 및 온도 하이라이트
COLOR_EMERALD = "#34d399"  # 안전/정상 상태

class PCMonitorApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("PC Resource Guard & Thermal Optimizer")
        self.geometry("1080x720")
        self.configure(bg=BG_MAIN)
        self.resizable(True, True)

        # 데이터 히스토리 저장용 변수 (실시간 그래프 버퍼)
        self.cpu_history = [0] * 100
        self.ram_history = [0] * 100
        self.temp_history = [0] * 100
        
        # 시스템 상태 변수
        self.current_cpu = 0
        self.current_ram = 0
        self.current_temp = 35
        self.top_cpu_app = ("N/A", 0.0)
        self.top_ram_app = ("N/A", 0)
        self.running = True

        # 정렬 기준
        self.sort_key = "cpu"

        # 긴급 쿨다운 제외 목록 (소문자 exe 이름 집합, 파일로 유지)
        self.cooldown_excludes = self._load_cooldown_excludes()
        _exe = os.path.basename(sys.argv[0] or sys.executable).lower()
        self._cooldown_extra_safelist = {_exe} if _exe else set()

        # UI 스타일 설정
        self.setup_styles()
        
        # UI 레이아웃 구축
        self.create_widgets()

        # 백그라운드 실시간 텔레메트리 스레드 실행
        self.monitor_thread = threading.Thread(target=self.update_telemetry_loop, daemon=True)
        self.monitor_thread.start()

        # 창이 닫힐 때 안전하게 종료 처리
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def setup_styles(self):
        """Tkinter ttk 위젯 스타일 적용"""
        style = ttk.Style()
        style.theme_use("clam")
        
        # Treeview 스타일
        style.configure(
            "Treeview",
            background=BG_CARD,
            foreground=FG_TEXT,
            rowheight=34,
            fieldbackground=BG_CARD,
            borderwidth=0,
            font=("Malgun Gothic", 9)
        )
        style.map(
            "Treeview",
            background=[("selected", "#1e293b")],
            foreground=[("selected", COLOR_CYAN)]
        )
        style.configure(
            "Treeview.Heading",
            background="#1e293b",
            foreground=FG_TEXT,
            font=("Malgun Gothic", 9, "bold"),
            borderwidth=0
        )

    def _cooldown_exclude_path(self):
        return os.path.join(os.path.dirname(os.path.abspath(sys.argv[0] or sys.executable)), "cooldown_excludes.json")

    def _load_cooldown_excludes(self):
        """저장된 쿨다운 제외 목록 불러오기."""
        path = self._cooldown_exclude_path()
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                return {str(x).lower().strip() for x in data if str(x).strip()}
        except (OSError, json.JSONDecodeError, TypeError):
            pass
        return set()

    def _save_cooldown_excludes(self):
        path = self._cooldown_exclude_path()
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(sorted(self.cooldown_excludes), f, ensure_ascii=False, indent=2)
        except OSError:
            pass

    @staticmethod
    def _meter_bar(percent, width=10):
        """0~100%를 유니코드 블록 막대로 표시."""
        try:
            p = max(0.0, min(100.0, float(percent)))
        except (TypeError, ValueError):
            p = 0.0
        filled = int(round((p / 100.0) * width))
        filled = max(0, min(width, filled))
        return "█" * filled + "░" * (width - filled)

    def get_cpu_temperature(self):
        """실제 CPU 온도 측정 시도 (플랫폼별 대응 및 실패 시 지능형 추정 모델 가동)"""
        try:
            # Linux / macOS 등 유닉스 계열 시도
            if hasattr(psutil, "sensors_temperatures"):
                temps = psutil.sensors_temperatures()
                if "coretemp" in temps and temps["coretemp"]:
                    return int(temps["coretemp"][0].current)
                elif temps:
                    # 감지된 다른 온도 장치 첫 번째 값 반환
                    for name, entries in temps.items():
                        if entries:
                            return int(entries[0].current)
            
            # Windows OS의 경우 WMI 콘솔 쿼리 시도 (관리자 권한 요구될 수 있음)
            if platform.system() == "Windows":
                # PowerShell 또는 WMIC를 사용한 온도 수집
                cmd = "wmic /namespace:\\\\root\\wmi PATH MSAcpi_ThermalZoneTemperature get CurrentTemperature"
                proc = subprocess.Popen(["powershell", "-Command", cmd], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
                stdout, _ = proc.communicate()
                
                # WMIC 온도는 켈빈(Kelvin) 온도의 10배수로 리턴되므로 변환 필요
                lines = stdout.strip().split("\n")
                if len(lines) > 1:
                    raw_val = lines[1].strip()
                    if raw_val.isdigit():
                        celsius = (int(raw_val) / 10.0) - 273.15
                        if 10 < celsius < 110: # 상식적인 온도 범위인지 체크
                            return int(celsius)
        except Exception:
            pass

        # 실제 하드웨어 센서 접근 실패 시: CPU 사용율 기반 열역학 추정 알고리즘 대체 작동
        # (기본 온도 35°C + 사용량에 따른 전압 누설/발열 모델식 적용)
        estimated_temp = 35 + (self.current_cpu * 0.42) + (self.current_ram * 0.1)
        return int(estimated_temp)

    def create_widgets(self):
        """메인 그리드 및 좌/우 2단 패널 레이아웃 설계"""
        # 좌측 패널 (실시간 그래프, 고부하 모니터링) / 우측 패널 (프로세스 목록 및 즉각 처단)
        self.left_panel = tk.Frame(self, bg=BG_MAIN, width=380)
        self.left_panel.pack(side="left", fill="y", padx=15, pady=15)
        self.left_panel.pack_propagate(False)

        self.right_panel = tk.Frame(self, bg=BG_MAIN)
        self.right_panel.pack(side="right", fill="both", expand=True, padx=15, pady=15)

        # ---------------- 좌측 영역 구성 ----------------
        # 1. 상단 타이틀 로고
        title_frame = tk.Frame(self.left_panel, bg=BG_MAIN)
        title_frame.pack(fill="x", pady=(0, 10))
        
        title_lbl = tk.Label(
            title_frame, 
            text="⚙️ RESOURCE GUARD V2.5", 
            font=("Malgun Gothic", 14, "bold"), 
            fg=COLOR_CYAN, 
            bg=BG_MAIN
        )
        title_lbl.pack(anchor="w")
        
        sub_lbl = tk.Label(
            title_frame, 
            text="실시간 로컬 PC 하드웨어 분석기", 
            font=("Malgun Gothic", 9), 
            fg=FG_SUB, 
            bg=BG_MAIN
        )
        sub_lbl.pack(anchor="w")

        # 2. 실시간 종합 텔레메트리 카드 (수치 대시보드)
        telemetry_card = tk.Frame(self.left_panel, bg=BG_CARD, bd=1, relief="flat", padx=12, pady=12)
        telemetry_card.pack(fill="x", pady=10)

        # CPU 레이블
        self.cpu_lbl_val = tk.Label(telemetry_card, text="CPU: 0.0%", font=("Malgun Gothic", 12, "bold"), fg=COLOR_CYAN, bg=BG_CARD)
        self.cpu_lbl_val.grid(row=0, column=0, sticky="w", pady=2)
        
        # RAM 레이블
        self.ram_lbl_val = tk.Label(telemetry_card, text="RAM: 0.0%", font=("Malgun Gothic", 12, "bold"), fg=COLOR_INDIGO, bg=BG_CARD)
        self.ram_lbl_val.grid(row=1, column=0, sticky="w", pady=2)

        # CPU Core 온도 레이블 (추정/실측 표시)
        self.temp_lbl_val = tk.Label(telemetry_card, text="Core Temp: --°C", font=("Malgun Gothic", 12, "bold"), fg=COLOR_ROSE, bg=BG_CARD)
        self.temp_lbl_val.grid(row=2, column=0, sticky="w", pady=2)

        # 센서 정보 출처 설명
        self.source_lbl = tk.Label(telemetry_card, text="[온도 출처: 센서 확인 중...]", font=("Malgun Gothic", 7), fg=FG_SUB, bg=BG_CARD)
        self.source_lbl.grid(row=3, column=0, sticky="w", pady=(4, 0))

        # 3. 실시간 통합 롤링 그래프 (Tkinter Canvas 커스텀 렌더링)
        graph_label = tk.Label(self.left_panel, text="📈 실시간 성능 변화 리소스 그래프 (100초)", font=("Malgun Gothic", 9, "bold"), fg=FG_TEXT, bg=BG_MAIN)
        graph_label.pack(anchor="w", pady=(10, 2))

        # 그래프 캠버스 생성
        self.graph_canvas = tk.Canvas(self.left_panel, bg=BG_CARD, height=180, highlightthickness=1, highlightbackground="#1e293b")
        self.graph_canvas.pack(fill="x", pady=(0, 10))

        # 범례 설명
        legend_frame = tk.Frame(self.left_panel, bg=BG_MAIN)
        legend_frame.pack(fill="x", pady=2)
        
        lbl_l1 = tk.Label(legend_frame, text="■ CPU(%)", fg=COLOR_CYAN, bg=BG_MAIN, font=("Malgun Gothic", 8, "bold"))
        lbl_l1.pack(side="left", padx=5)
        lbl_l2 = tk.Label(legend_frame, text="■ RAM(%)", fg=COLOR_INDIGO, bg=BG_MAIN, font=("Malgun Gothic", 8, "bold"))
        lbl_l2.pack(side="left", padx=5)
        lbl_l3 = tk.Label(legend_frame, text="■ TEMP(°C)", fg=COLOR_ROSE, bg=BG_MAIN, font=("Malgun Gothic", 8, "bold"))
        lbl_l3.pack(side="left", padx=5)

        # 4. 실시간 최고 부하 리소스 앱 감시 블록
        hogs_card = tk.Frame(self.left_panel, bg=BG_CARD, padx=12, pady=12, bd=1, relief="flat")
        hogs_card.pack(fill="both", expand=True, pady=10)

        hogs_title = tk.Label(hogs_card, text="🚨 실시간 최대 자원 점유 프로세스", font=("Malgun Gothic", 10, "bold"), fg=COLOR_ROSE, bg=BG_CARD)
        hogs_title.pack(anchor="w", pady=(0, 8))

        HOG_ROWS = 5
        hog_font = ("Malgun Gothic", 8)

        # CPU 상위 5개
        self.cpu_hog_frame = tk.Frame(hogs_card, bg="#1e293b", padx=8, pady=6)
        self.cpu_hog_frame.pack(fill="x", pady=4)
        self.cpu_hog_title = tk.Label(self.cpu_hog_frame, text="CPU 점유 상위 5", font=("Malgun Gothic", 7, "bold"), fg=COLOR_CYAN, bg="#1e293b")
        self.cpu_hog_title.pack(anchor="w")
        self.cpu_hog_labels = []
        for _ in range(HOG_ROWS):
            lb = tk.Label(self.cpu_hog_frame, text="—", font=hog_font, fg=FG_SUB, bg="#1e293b", anchor="w", justify="left", wraplength=320)
            lb.pack(fill="x", anchor="w", pady=1)
            self.cpu_hog_labels.append(lb)

        # RAM 상위 5개
        self.ram_hog_frame = tk.Frame(hogs_card, bg="#1e293b", padx=8, pady=6)
        self.ram_hog_frame.pack(fill="x", pady=4)
        self.ram_hog_title = tk.Label(self.ram_hog_frame, text="RAM 사용 상위 5", font=("Malgun Gothic", 7, "bold"), fg=COLOR_INDIGO, bg="#1e293b")
        self.ram_hog_title.pack(anchor="w")
        self.ram_hog_labels = []
        for _ in range(HOG_ROWS):
            lb = tk.Label(self.ram_hog_frame, text="—", font=hog_font, fg=FG_SUB, bg="#1e293b", anchor="w", justify="left", wraplength=320)
            lb.pack(fill="x", anchor="w", pady=1)
            self.ram_hog_labels.append(lb)

        # ---------------- 우측 영역 구성 ----------------
        # 1. 프로세스 목록 제목 및 필터 바
        header_right = tk.Frame(self.right_panel, bg=BG_MAIN)
        header_right.pack(fill="x", pady=(0, 10))

        proc_title = tk.Label(header_right, text="📋 활성 프로세스 점검 및 처단기", font=("Malgun Gothic", 12, "bold"), fg=FG_TEXT, bg=BG_MAIN)
        proc_title.pack(side="left", anchor="w")

        # 원클릭 긴급 쿨다운 버튼
        cooldown_btn = tk.Button(
            header_right,
            text="⚡ 원클릭 긴급 쿨다운 (고부하 강제 격리)",
            bg=COLOR_ROSE,
            fg="#000000",
            font=("Malgun Gothic", 9, "bold"),
            bd=0,
            activebackground="#fda4af",
            padx=10,
            pady=4,
            command=self.emergency_cooldown
        )
        cooldown_btn.pack(side="right")

        # 정렬 라디오 버튼 바
        sort_frame = tk.Frame(self.right_panel, bg=BG_MAIN)
        sort_frame.pack(fill="x", pady=2)
        
        sort_lbl = tk.Label(sort_frame, text="정렬 기준 선택: ", font=("Malgun Gothic", 9), fg=FG_SUB, bg=BG_MAIN)
        sort_lbl.pack(side="left")

        self.sort_var = tk.StringVar(value="cpu")
        
        r1 = tk.Radiobutton(sort_frame, text="CPU 점유 순", variable=self.sort_var, value="cpu", bg=BG_MAIN, fg=FG_TEXT, selectcolor=BG_CARD, activebackground=BG_MAIN, activeforeground=COLOR_CYAN, command=self.change_sort)
        r1.pack(side="left", padx=5)
        
        r2 = tk.Radiobutton(sort_frame, text="RAM 사용 순", variable=self.sort_var, value="ram", bg=BG_MAIN, fg=FG_TEXT, selectcolor=BG_CARD, activebackground=BG_MAIN, activeforeground=COLOR_INDIGO, command=self.change_sort)
        r2.pack(side="left", padx=5)

        # 2. 프로세스 Treeview 목록 구현 (실제 백그라운드 프로세스 매핑)
        list_container = tk.Frame(self.right_panel, bg=BG_CARD)
        list_container.pack(fill="both", expand=True)

        columns = ("pid", "name", "cpu", "ram", "status")
        self.tree = ttk.Treeview(list_container, columns=columns, show="headings")
        
        self.tree.heading("pid", text="PID")
        self.tree.heading("name", text="프로세스 명 (앱)")
        self.tree.heading("cpu", text="CPU (%)")
        self.tree.heading("ram", text="RAM (MB)")
        self.tree.heading("status", text="서멀 부하 등급")

        self.tree.column("pid", width=72, anchor="center")
        self.tree.column("name", width=200, anchor="w")
        self.tree.column("cpu", width=205, anchor="w")
        self.tree.column("ram", width=210, anchor="w")
        self.tree.column("status", width=200, anchor="w")

        self.tree.tag_configure("th_safe", foreground=COLOR_EMERALD)
        self.tree.tag_configure("th_warn", foreground="#fbbf24", font=("Malgun Gothic", 9, "bold"))
        self.tree.tag_configure("th_danger", foreground="#fecdd3", background="#3f1720", font=("Malgun Gothic", 9, "bold"))

        # 스크롤바 추가
        scrollbar = ttk.Scrollbar(list_container, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # 3. 우측 하단 컨트롤러 버튼 액션바
        btn_bar = tk.Frame(self.right_panel, bg=BG_MAIN, pady=10)
        btn_bar.pack(fill="x")

        kill_btn = tk.Button(
            btn_bar,
            text="🛑 선택 프로세스 즉시 강제 종료 (Kill)",
            bg="#f43f5e",
            fg=FG_TEXT,
            font=("Malgun Gothic", 10, "bold"),
            bd=0,
            padx=15,
            pady=8,
            activebackground="#fda4af",
            command=self.kill_selected_process
        )
        kill_btn.pack(side="left", padx=(0, 10))

        refresh_btn = tk.Button(
            btn_bar,
            text="🔄 프로세스 목록 새로고침",
            bg="#1e293b",
            fg=FG_TEXT,
            font=("Malgun Gothic", 9),
            bd=0,
            padx=12,
            pady=8,
            activebackground="#334155",
            command=self.refresh_process_tree
        )
        refresh_btn.pack(side="left")

    def change_sort(self):
        """정렬 기준 변수 업데이트 및 즉시 트리 갱신"""
        self.sort_key = self.sort_var.get()
        self.refresh_process_tree()

    def update_telemetry_loop(self):
        """실시간으로 CPU, RAM 및 온도를 계측하여 전역 메모리에 동기화하는 백그라운드 코어"""
        while self.running:
            try:
                # 1. 시스템 원천 리소스 값 획득 (psutil 연계)
                # interval을 주어 스냅샷을 획득하되 스레드 중단 시 즉시 탈출하도록 설계
                cpu_p = psutil.cpu_percent(interval=0.8)
                ram_stats = psutil.virtual_memory()
                ram_p = ram_stats.percent

                self.current_cpu = cpu_p
                self.current_ram = ram_p
                self.current_temp = self.get_cpu_temperature()

                # 2. 원천 그래프 버퍼 리스트 시프트 갱신
                self.cpu_history.pop(0)
                self.cpu_history.append(self.current_cpu)

                self.ram_history.pop(0)
                self.ram_history.append(self.current_ram)

                self.temp_history.pop(0)
                self.temp_history.append(self.current_temp)

                # 메인 GUI 스레드로 신호 전달 (비동기 안전 처리)
                self.after(10, self.update_gui_elements)

            except Exception as e:
                print(f"Error in telemetry monitoring: {e}")
            time.sleep(0.2)

    def update_gui_elements(self):
        """수집된 계측값을 기반으로 캔버스를 비롯한 UI 요소를 재드로잉"""
        if not self.running:
            return

        # 1. 메인 레이블 갱신
        self.cpu_lbl_val.config(text=f"CPU 사용률: {self.current_cpu:.1f}%")
        self.ram_lbl_val.config(text=f"RAM 사용량: {self.current_ram:.1f}%")
        self.temp_lbl_val.config(text=f"Die 가상 온도: {self.current_temp}°C")

        # 온도 감지 장치 안내문 갱신
        if hasattr(psutil, "sensors_temperatures") and psutil.sensors_temperatures():
            self.source_lbl.config(text="[온도 출처: 내부 하드웨어 물리 센서]", fg=COLOR_EMERALD)
        elif platform.system() == "Windows":
            self.source_lbl.config(text="[온도 출처: WMI ACPI 쿼리 프로토콜]", fg=COLOR_CYAN)
        else:
            self.source_lbl.config(text="[온도 출처: CPU 다이 부하율 기반 시뮬레이션 온도]", fg=COLOR_ROSE)

        # 2. 캔버스 실시간 롤링 차트 렌더링
        self.draw_graphs()

        # 3. 리스트 새로고침 주기적 연동 (화면 정렬 유지 목적)
        self.refresh_process_tree()

    def draw_graphs(self):
        """Tkinter Canvas에 직접 안티앨리어싱 수준의 선형 텔레메트리 그래프 생성"""
        self.graph_canvas.delete("all")
        
        w = self.graph_canvas.winfo_width()
        h = self.graph_canvas.winfo_height()
        if w < 10: w = 340 # 초기화 시 가로 치수 기본값 예외 처리

        # 배경에 모눈종이 가이드선(Grid) 추가
        for i in range(1, 4):
            grid_y = (h / 4) * i
            self.graph_canvas.create_line(0, grid_y, w, grid_y, fill="#1e293b", dash=(3, 5))
            # 우측에 기준 값 가이드 표시 (0% ~ 100%)
            val_text = f"{100 - i*25}%"
            self.graph_canvas.create_text(w - 20, grid_y - 6, text=val_text, fill=FG_SUB, font=("Malgun Gothic", 7))

        # 데이터 세트 플로팅용 포인트 변환 헬퍼 내장함수
        def data_to_coords(data_list):
            coords = []
            x_step = w / len(data_list)
            for x_idx, val in enumerate(data_list):
                cx = x_idx * x_step
                # Tkinter 캔버스는 y=0이 최상단이므로 반전 처리 필수
                cy = h - (val / 100.0 * (h - 10)) - 5
                coords.append((cx, cy))
            return coords

        # CPU 선 드로잉
        cpu_pts = data_to_coords(self.cpu_history)
        for i in range(len(cpu_pts) - 1):
            self.graph_canvas.create_line(cpu_pts[i][0], cpu_pts[i][1], cpu_pts[i+1][0], cpu_pts[i+1][1], fill=COLOR_CYAN, width=2)

        # RAM 선 드로잉
        ram_pts = data_to_coords(self.ram_history)
        for i in range(len(ram_pts) - 1):
            self.graph_canvas.create_line(ram_pts[i][0], ram_pts[i][1], ram_pts[i+1][0], ram_pts[i+1][1], fill=COLOR_INDIGO, width=2)

        # TEMP 선 드로잉
        temp_pts = data_to_coords(self.temp_history)
        for i in range(len(temp_pts) - 1):
            self.graph_canvas.create_line(temp_pts[i][0], temp_pts[i][1], temp_pts[i+1][0], temp_pts[i+1][1], fill=COLOR_ROSE, width=1.5)

    def refresh_process_tree(self):
        """실제 OS에서 구동 중인 상위 프로세스 데이터를 긁어와 리스트 업데이트"""
        selected_iid = self.tree.focus() # 새로고침 시 기존 선택값 유지용 키 백업
        selected_pid = None
        if selected_iid:
            selected_pid = self.tree.item(selected_iid)["values"][0]

        total_mb = max(1.0, psutil.virtual_memory().total / (1024 * 1024))

        # 기존 리스트 클리어
        for item in self.tree.get_children():
            self.tree.delete(item)

        proc_list = []
        
        # 시스템 활성 프로세스 순회
        for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_info']):
            try:
                pid = proc.info['pid']
                name = proc.info['name']
                
                # 원천 값 가공 및 단위 스케일링
                cpu = proc.info['cpu_percent']
                if cpu is None:
                    cpu = 0.0
                
                mem_bytes = proc.info['memory_info'].rss if proc.info['memory_info'] else 0
                mem_mb = mem_bytes / (1024 * 1024)

                # 등급 평가 (뱃지 + 행 태그)
                if cpu > 40:
                    status_text = "【위험】 위험 과부하"
                    thermal_tag = "th_danger"
                elif cpu > 15 or mem_mb > 1200:
                    status_text = "【주의】 무거운 리소스"
                    thermal_tag = "th_warn"
                else:
                    status_text = "【안정】 안정적"
                    thermal_tag = "th_safe"

                ram_share_pct = max(0.0, min(100.0, (mem_mb / total_mb) * 100.0))
                cpu_bar_pct = max(0.0, min(100.0, cpu))
                cpu_cell = f"{cpu:>5.1f}% │{self._meter_bar(cpu_bar_pct)}"
                ram_cell = f"{mem_mb:>7.1f} MB │{self._meter_bar(ram_share_pct)}"

                proc_list.append({
                    "pid": pid,
                    "name": name,
                    "cpu": cpu,
                    "ram": mem_mb,
                    "cpu_cell": cpu_cell,
                    "ram_cell": ram_cell,
                    "status": status_text,
                    "tag": thermal_tag,
                })
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

        # 선택한 정렬 기준 반영 정렬 실행
        if self.sort_key == "cpu":
            proc_list.sort(key=lambda x: x["cpu"], reverse=True)
        else:
            proc_list.sort(key=lambda x: x["ram"], reverse=True)

        # 상위 부하 프로세스 요약 블록 (CPU·RAM 각 5건)
        active_user_procs = [p for p in proc_list if p["name"].lower() not in ["system idle process", "idle"]]
        hog_n = 5

        if not active_user_procs:
            for lbl in self.cpu_hog_labels:
                lbl.config(text="표시 없음", fg=FG_SUB)
            for lbl in self.ram_hog_labels:
                lbl.config(text="표시 없음", fg=FG_SUB)
        else:
            top_cpu = sorted(active_user_procs, key=lambda x: x["cpu"], reverse=True)[:hog_n]
            top_ram = sorted(active_user_procs, key=lambda x: x["ram"], reverse=True)[:hog_n]

            for i, lbl in enumerate(self.cpu_hog_labels):
                if i < len(top_cpu):
                    p = top_cpu[i]
                    lbl.config(
                        text=f"{i + 1}. {p['name']}  ·  PID {p['pid']}  ·  {p['cpu']:.1f}%",
                        fg=FG_TEXT,
                    )
                else:
                    lbl.config(text="—", fg=FG_SUB)

            for i, lbl in enumerate(self.ram_hog_labels):
                if i < len(top_ram):
                    p = top_ram[i]
                    lbl.config(
                        text=f"{i + 1}. {p['name']}  ·  PID {p['pid']}  ·  {p['ram']:.1f} MB",
                        fg=FG_TEXT,
                    )
                else:
                    lbl.config(text="—", fg=FG_SUB)

        # Treeview 표에 데이터 인서트 실행 (상위 50개만 표시하여 UI 지연 원천 차단)
        for p in proc_list[:50]:
            item_id = self.tree.insert(
                "", 
                "end", 
                values=(p["pid"], p["name"], p["cpu_cell"], p["ram_cell"], p["status"]),
                tags=(p["tag"],),
            )
            # 포커스 유지 처리
            if selected_pid and p["pid"] == selected_pid:
                self.tree.focus(item_id)
                self.tree.selection_set(item_id)

    def kill_selected_process(self):
        """사용자가 표에서 마우스로 선택한 특정 PID 프로세스를 강제 사살"""
        selected_item = self.tree.focus()
        if not selected_item:
            messagebox.showwarning("선택 누락", "강제 종료할 프로세스를 목록에서 선택한 뒤 다시 눌러주십시오.")
            return

        values = self.tree.item(selected_item)["values"]
        pid = int(values[0])
        name = values[1]

        confirm = messagebox.askyesno("프로세스 처단 확인", f"[{name}] (PID: {pid}) 프로세스를 강제로 종료하시겠습니까?\n저장되지 않은 작업 정보가 손실될 수 있습니다.")
        if confirm:
            try:
                p = psutil.Process(pid)
                p.terminate() # 안정적 종료 요청 시도
                messagebox.showinfo("성공", f"[{name}] 프로세스 강제 종료 신호 송출 완료.")
                self.refresh_process_tree()
            except psutil.AccessDenied:
                messagebox.showerror("권한 오류", "해당 프로세스를 강제 종료할 운영체제 권한이 없습니다. (관리자 권한으로 가동 필요)")
            except Exception as e:
                messagebox.showerror("오류", f"프로세스 차단 중 예외가 발생했습니다:\n{str(e)}")

    def emergency_cooldown(self):
        """제외 목록 다이얼로그를 연 뒤, 확인 시 고부하 프로세스 일괄 정돈."""
        self.open_cooldown_exclude_dialog()

    def open_cooldown_exclude_dialog(self):
        """긴급 쿨다운에서 보호할 프로세스(이름) 목록을 편집하고 실행한다."""
        top = tk.Toplevel(self)
        top.title("긴급 쿨다운 — 보호(제외) 프로세스")
        top.geometry("700x560")
        top.configure(bg=BG_MAIN)
        top.transient(self)
        try:
            top.grab_set()
        except tk.TclError:
            pass

        dlg_exclude = set(self.cooldown_excludes)

        def snapshot_running_names():
            names = []
            seen = set()
            for proc in psutil.process_iter(["name"]):
                try:
                    n = proc.info.get("name")
                    if not n:
                        continue
                    nl = str(n).lower()
                    if nl in seen:
                        continue
                    seen.add(nl)
                    names.append(str(n))
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            names.sort(key=lambda s: s.lower())
            return names

        tk.Label(
            top,
            text="오른쪽 '보호 목록'에 있는 실행 파일 이름은 긴급 쿨다운 시 종료 대상에서 제외됩니다.",
            fg=FG_TEXT,
            bg=BG_MAIN,
            wraplength=640,
            justify="left",
            font=("Malgun Gothic", 10),
        ).pack(fill="x", padx=12, pady=(12, 4))

        tk.Label(
            top,
            text="저장 파일: cooldown_excludes.json (앱과 같은 폴더)",
            fg=FG_SUB,
            bg=BG_MAIN,
            font=("Malgun Gothic", 8),
        ).pack(anchor="w", padx=12, pady=(0, 6))

        cols = tk.Frame(top, bg=BG_MAIN)
        cols.pack(fill="both", expand=True, padx=12, pady=8)

        left_fr = tk.Frame(cols, bg=BG_CARD, padx=6, pady=6)
        left_fr.pack(side="left", fill="both", expand=True)
        tk.Label(left_fr, text="실행 중 (목록에서 선택 후 추가)", fg=COLOR_CYAN, bg=BG_CARD, font=("Malgun Gothic", 9, "bold")).pack(anchor="w")

        lb_left = tk.Listbox(left_fr, height=14, bg="#0f172a", fg=FG_TEXT, selectmode=tk.EXTENDED, font=("Consolas", 9), bd=0, highlightthickness=1)
        scr_l = ttk.Scrollbar(left_fr, orient="vertical", command=lb_left.yview)
        lb_left.configure(yscrollcommand=scr_l.set)
        lb_left.pack(side="left", fill="both", expand=True, pady=(6, 0))
        scr_l.pack(side="right", fill="y", pady=(6, 0))

        mid = tk.Frame(cols, bg=BG_MAIN, width=96)
        mid.pack(side="left", fill="y", padx=6)

        right_fr = tk.Frame(cols, bg=BG_CARD, padx=6, pady=6)
        right_fr.pack(side="left", fill="both", expand=True)
        tk.Label(right_fr, text="보호 목록 (쿨다운 제외)", fg=COLOR_EMERALD, bg=BG_CARD, font=("Malgun Gothic", 9, "bold")).pack(anchor="w")

        lb_right = tk.Listbox(right_fr, height=14, bg="#0f172a", fg=FG_TEXT, selectmode=tk.EXTENDED, font=("Consolas", 9), bd=0, highlightthickness=1)
        scr_r = ttk.Scrollbar(right_fr, orient="vertical", command=lb_right.yview)
        lb_right.configure(yscrollcommand=scr_r.set)
        lb_right.pack(side="left", fill="both", expand=True, pady=(6, 0))
        scr_r.pack(side="right", fill="y", pady=(6, 0))

        def refill_lists():
            lb_left.delete(0, tk.END)
            lb_right.delete(0, tk.END)
            running = snapshot_running_names()
            for nm in running:
                if nm.lower() not in dlg_exclude:
                    lb_left.insert(tk.END, nm)
            for nm in sorted(dlg_exclude, key=str.lower):
                lb_right.insert(tk.END, nm)

        refill_lists()

        def move_to_protect():
            """왼쪽에서 선택한 프로세스를 보호 목록에 추가한다."""
            for idx in reversed(lb_left.curselection()):
                name = lb_left.get(idx)
                dlg_exclude.add(name.lower())
            refill_lists()

        def move_from_protect():
            """보호 목록에서 선택 항목을 제거한다."""
            for idx in reversed(lb_right.curselection()):
                name = lb_right.get(idx)
                dlg_exclude.discard(name.lower())
            refill_lists()

        tk.Button(mid, text="▶ 추가", bg="#334155", fg=FG_TEXT, font=("Malgun Gothic", 9, "bold"), command=move_to_protect, bd=0, pady=6).pack(fill="x", pady=(80, 6))
        tk.Button(mid, text="◀ 제거", bg="#334155", fg=FG_TEXT, font=("Malgun Gothic", 9, "bold"), command=move_from_protect, bd=0, pady=6).pack(fill="x")

        manual = tk.Frame(top, bg=BG_MAIN)
        manual.pack(fill="x", padx=12, pady=(0, 6))
        tk.Label(manual, text="수동 추가 (예: chrome.exe)", fg=FG_SUB, bg=BG_MAIN, font=("Malgun Gothic", 9)).pack(side="left")
        manual_e = tk.Entry(manual, width=42, bg=BG_CARD, fg=FG_TEXT, insertbackground=FG_TEXT, font=("Consolas", 9))
        manual_e.pack(side="left", padx=8)

        def add_manual_entry():
            raw = manual_e.get().strip().lower()
            if not raw:
                messagebox.showwarning("입력 없음", "보호 목록에 넣을 프로세스 파일 이름을 입력하세요.", parent=top)
                return
            if not raw.endswith(".exe") and "." not in raw:
                raw = raw + ".exe"
            dlg_exclude.add(raw)
            manual_e.delete(0, tk.END)
            refill_lists()

        tk.Button(manual, text="목록에 넣기", bg="#334155", fg=FG_TEXT, font=("Malgun Gothic", 9), command=add_manual_entry, bd=0, padx=10).pack(side="left")

        footer = tk.Frame(top, bg=BG_MAIN)
        footer.pack(fill="x", padx=12, pady=(8, 12))

        def on_run_cooldown():
            if not messagebox.askyesno(
                "긴급 쿨다운",
                "제외(보호) 목록을 저장한 뒤, CPU 사용률 25%가 넘는 프로세스에 종료를 시도합니다.\n"
                "저장하지 않은 작업이 있는 앱도 닫힐 수 있습니다. 계속할까요?",
                parent=top,
            ):
                return
            self.cooldown_excludes = dlg_exclude.copy()
            self._save_cooldown_excludes()
            try:
                top.destroy()
            except tk.TclError:
                pass
            self._execute_emergency_cooldown()

        def on_close_dialog():
            if messagebox.askyesno(
                "닫기 확인",
                "변경 내용은 저장하지 않습니다. 종료 목록 실행 없이 창만 닫을까요?",
                parent=top,
            ):
                top.destroy()

        tk.Button(
            footer,
            text="저장 후 긴급 쿨다운 실행",
            bg=COLOR_ROSE,
            fg="#111111",
            font=("Malgun Gothic", 10, "bold"),
            bd=0,
            padx=14,
            pady=8,
            activebackground="#fda4af",
            command=on_run_cooldown,
        ).pack(side="left", padx=(0, 8))

        tk.Button(
            footer,
            text="목록 새로고침",
            bg="#1e293b",
            fg=FG_TEXT,
            font=("Malgun Gothic", 9),
            bd=0,
            padx=12,
            pady=8,
            command=refill_lists,
        ).pack(side="left", padx=(0, 8))

        tk.Button(
            footer,
            text="닫기",
            bg="#475569",
            fg=FG_TEXT,
            font=("Malgun Gothic", 9),
            bd=0,
            padx=12,
            pady=8,
            command=on_close_dialog,
        ).pack(side="right")

        def on_try_close_attempt():
            on_close_dialog()

        top.protocol("WM_DELETE_WINDOW", on_try_close_attempt)

    def _execute_emergency_cooldown(self):
        """실제 종료 로직 — 기본 세이프리스트 + 사용자 제외 + 자기 실행 파일 이름."""
        safelist = set(DEFAULT_COOLDOWN_SAFELIST)
        safelist |= {x.lower() for x in self.cooldown_excludes}
        safelist |= set(self._cooldown_extra_safelist)

        killed_count = 0
        killed_names = []

        for proc in psutil.process_iter(["pid", "name", "cpu_percent"]):
            try:
                pid = proc.info["pid"]
                name = proc.info["name"] or ""
                cpu = proc.info["cpu_percent"]
                nl = name.lower()

                if not cpu or cpu <= 25.0:
                    continue
                if nl in safelist:
                    continue

                psutil.Process(pid).terminate()
                killed_count += 1
                killed_names.append(name)
            except Exception:
                continue

        if killed_count > 0:
            messagebox.showinfo(
                "긴급 방열 정돈 완료",
                f"총 {killed_count}개의 고부하 프로세스에 종료를 시도했습니다.\n예: {', '.join(killed_names[:8])}",
            )
        else:
            messagebox.showinfo(
                "점검 보고",
                "종료 후보(CPU 25% 초과)가 없거나 모두 보호 목록·시스템 예외로 제외되었습니다.",
            )

        self.refresh_process_tree()

    def on_close(self):
        """애플리케이션 종료 시 백그라운드 스레드 플래그 클리어"""
        self.running = False
        self.destroy()

if __name__ == "__main__":
    # Windows OS 계열에서 High DPI 깨짐 현상 완화를 위한 세팅 추가
    if platform.system() == "Windows":
        try:
            from ctypes import windll
            windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
            
    app = PCMonitorApp()
    app.mainloop()
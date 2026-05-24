Option Explicit

' 같은 폴더의 pc_monitor_optimizer.py를 콘솔 없이 실행합니다 (앱을 닫을 때까지 이 창은 대기합니다).

Dim fso, sh, folder, scriptPath, pyw, exitCode, Q

' VBScript Const에는 함수 호출(Chr 등) 사용 불가 — 런타임에 할당합니다.
Q = Chr(34)

Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("Wscript.Shell")
folder = fso.GetParentFolderName(WScript.ScriptFullName)
scriptPath = folder & "\pc_monitor_optimizer.py"

If Not fso.FileExists(scriptPath) Then
    MsgBox "pc_monitor_optimizer.py 을 찾을 수 없습니다." & vbCrLf & folder, vbCritical, "PC Monitor"
    WScript.Quit 1
End If

sh.CurrentDirectory = folder
pyw = folder & "\.venv\Scripts\pythonw.exe"

If fso.FileExists(pyw) Then
    exitCode = sh.Run(Q & pyw & Q & " " & Q & scriptPath & Q, 0, True)
    WScript.Quit exitCode
End If

exitCode = sh.Run("pythonw.exe " & Q & scriptPath & Q, 0, True)
If exitCode = 0 Then
    WScript.Quit 0
End If

exitCode = sh.Run("py -3w " & Q & scriptPath & Q, 0, True)
If exitCode = 0 Then
    WScript.Quit 0
End If

MsgBox "Python(pythonw / py -3w) 실행에 실패했습니다." & vbCrLf & vbCrLf & _
       "권장: 폴더에서 PowerShell을 열고" & vbCrLf & _
       "  py -m venv .venv" & vbCrLf & _
       "  .venv\Scripts\pip install -r requirements.txt" & vbCrLf & _
       "그 다음 Run_PC_Monitor.bat 을 다시 실행하세요.", vbExclamation, "PC Monitor"
WScript.Quit 1

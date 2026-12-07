Set shell = CreateObject("WScript.Shell")
Set fs = CreateObject("Scripting.FileSystemObject")
If WScript.Arguments.Count <> 1 Then WScript.Quit 2
job = WScript.Arguments(0)
If job <> "replay" And job <> "elearning" Then WScript.Quit 2
script = fs.BuildPath(fs.GetParentFolderName(WScript.ScriptFullName), "run-archive.ps1")
line = "powershell.exe -NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File """ & script & """ -Job " & job
WScript.Quit shell.Run(line, 0, True)

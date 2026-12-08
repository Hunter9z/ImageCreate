' Chay server.py an (khong cua so). Python lay tu paths_config.json (comfy_python), neu khong co thi dung "python".
Set fso = CreateObject("Scripting.FileSystemObject")
dir = fso.GetParentFolderName(WScript.ScriptFullName)
py = "python"
cfg = dir & "\paths_config.json"
If fso.FileExists(cfg) Then
  txt = fso.OpenTextFile(cfg, 1).ReadAll
  Set re = New RegExp
  re.Pattern = """comfy_python""\s*:\s*""([^""]+)"""
  Set m = re.Execute(txt)
  If m.Count > 0 Then py = Replace(m(0).SubMatches(0), "\\", "\")
End If
CreateObject("Wscript.Shell").Run """" & py & """ -X utf8 """ & dir & "\server.py""", 7, False

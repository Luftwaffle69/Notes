; Notable Interface - one-click installer script (Inno Setup 6)
; Build with: "C:\Users\<you>\AppData\Local\Programs\Inno Setup 6\ISCC.exe" installer.iss
; Output: dist\NotableInterface-Setup.exe
;
; Per-user install into %LOCALAPPDATA%\Notable Interface - no admin prompt, and
; writable, because the app keeps notes\ and scratchpad_state.json next to its exe.

#define AppName "Notable Interface"
#define AppVersion "1.1"
#define AppExe "Notable Interface.exe"

[Setup]
AppId={{8F3C2A64-5B1E-4E7D-9C42-6D1F0B7A2E11}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Luftwaffle69
AppPublisherURL=https://github.com/Luftwaffle69/Notes
AppSupportURL=https://github.com/Luftwaffle69/Notes/issues
AppUpdatesURL=https://github.com/Luftwaffle69/Notes/releases
DefaultDirName={localappdata}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
DisableDirPage=no
PrivilegesRequired=lowest
OutputDir=dist
OutputBaseFilename=NotableInterface-Setup
SetupIconFile=scratchpad.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
AllowNoIcons=yes
MinVersion=6.1sp1
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"; Flags: checkedonce

[Files]
Source: "dist\Notable Interface.exe"; DestDir: "{app}"; DestName: "{#AppExe}"; Flags: ignoreversion
Source: "scratchpad.ico"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"; IconFilename: "{app}\scratchpad.ico"; Comment: "Tiny always-on-top notes app"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; IconFilename: "{app}\scratchpad.ico"; Comment: "Tiny always-on-top notes app"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Launch {#AppName}"; Flags: nowait postinstall skipifsilent

[Code]
{ Uninstalling only removes the program. Your writing lives in notes\ next to the
  exe, so say out loud that it was kept instead of silently leaving it behind. }
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  NotesDir: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    NotesDir := ExpandConstant('{app}\notes');
    if not UninstallSilent and DirExists(NotesDir) then
      MsgBox('Your notes are still in:' + #13#10 + NotesDir + #13#10#13#10 +
             'They were not deleted - move or delete that folder yourself if you want it gone.',
             mbInformation, MB_OK);
  end;
end;

{ Keep the notes folder and saved window state when uninstalling. }
procedure CurStepChanged(CurStep: TSetupStep);
begin
end;

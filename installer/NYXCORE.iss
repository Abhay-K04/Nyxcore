; NYXCORE installer (Inno Setup 6).
; Build with tools\build_installer.ps1, which builds dist\ first and passes the version:
;   powershell -ExecutionPolicy Bypass -File tools\build_installer.ps1
; Output: dist\NYXCORE-Setup-<version>.exe
;
; Installed layout (the Studio finds the engine at ..\NYXCORE.exe):
;   {app}\NYXCORE.exe                 engine, tray and local API
;   {app}\studio\NyxcoreStudio.exe    the native Studio (WinUI 3, self-contained)
;
; NYXCORE is always stopped through `NYXCORE.exe --quit` (the same path as Quit in the tray),
; never killed: a killed engine never hands the keyboard back and leaves OMEN Light Studio suspended.

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#define AppName "NYXCORE"
#define AppExe "NYXCORE.exe"
#define StudioExe "NyxcoreStudio.exe"
#define Root AddBackslash(SourcePath) + ".."

[Setup]
; Never change AppId: it is how upgrades and the uninstaller find an existing install.
AppId={{1AD3A538-B612-4B2C-9791-228C998C0A79}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Abhay-K04
AppPublisherURL=https://github.com/Abhay-K04/Nyxcore
AppSupportURL=https://github.com/Abhay-K04/Nyxcore/issues
AppUpdatesURL=https://github.com/Abhay-K04/Nyxcore/releases
AppCopyright=Copyright (c) 2026 Abhay (Abhay-K04), MIT License
VersionInfoVersion={#AppVersion}
VersionInfoProductName={#AppName}
VersionInfoDescription={#AppName} Setup
; Per-user by default (no admin prompt); the first page lets someone pick "all users" instead.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
DefaultDirName={autopf}\{#AppName}
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
OutputDir={#Root}\dist
OutputBaseFilename=NYXCORE-Setup-{#AppVersion}
SetupIconFile={#Root}\nyxcore\assets\nyxcore.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
WizardStyle=modern
WizardImageFile={#SourcePath}wizard-large-100.bmp,{#SourcePath}wizard-large-200.bmp
WizardSmallImageFile={#SourcePath}wizard-small-100.bmp,{#SourcePath}wizard-small-200.bmp
Compression=lzma2/ultra64
SolidCompression=yes
LZMAUseSeparateProcess=yes
; We stop NYXCORE ourselves (see PrepareToInstall); the Restart Manager would force-close the engine.
CloseApplications=no
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; The Studio is a publish folder whose file list changes between versions: start it clean.
Type: filesandordirs; Name: "{app}\studio"

[Files]
Source: "{#Root}\dist\{#AppExe}"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Root}\dist\studio\*"; DestDir: "{app}\studio"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Root}\LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"; Comment: "NYXCORE RGB Command Center"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"; Comment: "NYXCORE RGB Command Center"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[Code]
const
  RunKey = 'Software\Microsoft\Windows\CurrentVersion\Run';
  StartupApprovedKey = 'Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run';

function IsProcessRunning(const ExeName: String): Boolean;
var
  ResultCode: Integer;
begin
  // find exits 0 only when tasklist printed a matching process.
  Result := Exec(ExpandConstant('{cmd}'),
    '/C tasklist /NH /FI "IMAGENAME eq ' + ExeName + '" | find /I "' + ExeName + '"',
    '', SW_HIDE, ewWaitUntilTerminated, ResultCode) and (ResultCode = 0);
end;

function WaitForExit(const ExeName: String; TimeoutMs: Integer): Boolean;
var
  Waited: Integer;
begin
  Waited := 0;
  while IsProcessRunning(ExeName) and (Waited < TimeoutMs) do
  begin
    Sleep(500);
    Waited := Waited + 500;
  end;
  Result := not IsProcessRunning(ExeName);
end;

// Quit a running NYXCORE the way its tray Quit does (hands the keyboard back to OMEN Light Studio).
// Returns True once nothing of NYXCORE is running.
function QuitNyxcore(const QuitExe: String): Boolean;
var
  ResultCode: Integer;
begin
  if IsProcessRunning('{#AppExe}') and FileExists(QuitExe) then
    Exec(QuitExe, '--quit', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Result := WaitForExit('{#AppExe}', 15000);
  if Result then
  begin
    // The Studio exits by itself once the engine is gone. It holds no keyboard state,
    // so if it lingers it is safe to close it.
    if not WaitForExit('{#StudioExe}', 10000) then
      Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM {#StudioExe}', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
    WaitForExit('{#StudioExe}', 5000);
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if not (IsProcessRunning('{#AppExe}') or IsProcessRunning('{#StudioExe}')) then
    Exit;
  // Use the engine we are about to install: its --quit reaches any running NYXCORE.
  ExtractTemporaryFile('{#AppExe}');
  while not QuitNyxcore(ExpandConstant('{tmp}\{#AppExe}')) do
  begin
    if SuppressibleMsgBox('NYXCORE is still running and did not quit.' + #13#10#13#10 +
        'Right-click the NYXCORE tray icon and choose Quit, then click Retry.',
        mbError, MB_RETRYCANCEL, IDCANCEL) <> IDRETRY then
    begin
      Result := 'NYXCORE is still running. Quit it from its tray icon, then run Setup again.';
      Exit;
    end;
  end;
end;

function InitializeUninstall(): Boolean;
begin
  Result := True;
  while not QuitNyxcore(ExpandConstant('{app}\{#AppExe}')) do
  begin
    if SuppressibleMsgBox('NYXCORE is still running and did not quit.' + #13#10#13#10 +
        'Right-click the NYXCORE tray icon and choose Quit, then click Retry.',
        mbError, MB_RETRYCANCEL, IDCANCEL) <> IDRETRY then
    begin
      Result := False;
      Exit;
    end;
  end;
end;

// Start-with-Windows is a NYXCORE setting that writes HKCU\...\Run\NYXCORE. Remove it only
// when it points into this install, so a separate copy of NYXCORE keeps its own entry.
procedure RemoveAutostart();
var
  Command: String;
begin
  if RegQueryStringValue(HKCU, RunKey, 'NYXCORE', Command) and
     (Pos(Lowercase(ExpandConstant('{app}')), Lowercase(Command)) > 0) then
  begin
    RegDeleteValue(HKCU, RunKey, 'NYXCORE');
    RegDeleteValue(HKCU, StartupApprovedKey, 'NYXCORE');
  end;
end;

procedure RemoveUserData();
begin
  DelTree(ExpandConstant('{userappdata}\OmenFLUX'), True, True, True);
  DelTree(ExpandConstant('{localappdata}\OmenFLUX'), True, True, True);
  DelTree(ExpandConstant('{userappdata}\OmenGlow\profiles'), True, True, True);
  RemoveDir(ExpandConstant('{userappdata}\OmenGlow'));  // only if nothing else is left in it
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
  begin
    RemoveAutostart();
    // Settings and profiles are kept unless the person asks; a silent uninstall keeps them.
    if (not UninstallSilent()) and
       (MsgBox('Also delete your NYXCORE profiles, custom effects and settings?' + #13#10#13#10 +
         'Choose No to keep them for a later reinstall.',
         mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES) then
      RemoveUserData();
  end;
end;

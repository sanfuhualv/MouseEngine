; MouseEngine Windows Installer (Inno Setup 6)
; - Per-user install into %LOCALAPPDATA%\Programs\MouseEngine (writable for config.toml & mouses/)
; - Fixed AppId enables seamless in-place self-upgrade while preserving config.toml & mouses/
; - Stops running MouseEngine & UI processes before upgrade/uninstall
; - Restores Windows system cursor registry entries on uninstall so no dead paths remain

#ifndef MyAppName
  #define MyAppName "MouseEngine"
#endif
#ifndef MyAppVersion
  #define MyAppVersion "V1.2"
#endif
#ifndef MyAppNumericVersion
  #define MyAppNumericVersion "1.2.0.0"
#endif
#ifndef MyAppPublisher
  #define MyAppPublisher "CIF3"
#endif
#ifndef MyAppURL
  #define MyAppURL "https://github.com/quanmouren/Wallpaper-Mouse"
#endif
#ifndef MyAppExeName
  #define MyAppExeName "MouseEngine.exe"
#endif
#ifndef MySourceDir
  #define MySourceDir "..\dist\MouseEngine-" + MyAppVersion + "-windows-x64"
#endif
#ifndef MyOutputDir
  #define MyOutputDir "..\dist"
#endif
#ifndef MyOutputBaseFilename
  #define MyOutputBaseFilename "MouseEngine-" + MyAppVersion + "-windows-x64-Setup"
#endif

[Setup]
; Fixed AppId guarantees Windows recognizes newer installers as in-place upgrades of the same app.
AppId={{7E8C4A2B-9D31-4F6E-B5A2-8C1F4D2E6B90}}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
VersionInfoVersion={#MyAppNumericVersion}
VersionInfoProductName={#MyAppName}
VersionInfoProductTextVersion={#MyAppVersion}
; Per-user install (no admin needed) so {app} is writable for config.toml and mouses/.
PrivilegesRequired=lowest
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
UsePreviousAppDir=yes
UsePreviousTasks=yes
UsePreviousLanguage=yes
DirExistsWarning=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
LicenseFile={#MySourceDir}\LICENSE.txt
SetupIconFile={#MySourceDir}\icon300.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
OutputDir={#MyOutputDir}
OutputBaseFilename={#MyOutputBaseFilename}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
CloseApplicationsFilter=*.exe,*.dll
RestartApplications=no

[Languages]
Name: "chinesesimplified"; MessagesFile: "compiler:Default.isl,ChineseSimplified.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"
#if FileExists(AddBackslash(CompilerPath) + "Languages\Japanese.isl")
Name: "japanese"; MessagesFile: "compiler:Languages\Japanese.isl"
#endif

[CustomMessages]
AutoStartTask=Launch MouseEngine automatically when Windows starts
RemoveUserDataPrompt=Do you also want to remove your MouseEngine configuration and custom cursor groups (config.toml and mouses folder)?%n%nChoose "No" if you plan to reinstall or upgrade later.
StoppingAppStatus=Stopping running MouseEngine processes...
english.AutoStartTask=Launch MouseEngine automatically when Windows starts
english.RemoveUserDataPrompt=Do you also want to remove your MouseEngine configuration and custom cursor groups (config.toml and mouses folder)?%n%nChoose "No" if you plan to reinstall or upgrade later.
english.StoppingAppStatus=Stopping running MouseEngine processes...
chinesesimplified.AutoStartTask=开机自动启动 MouseEngine
chinesesimplified.RemoveUserDataPrompt=是否同时删除您的配置文件和自定义鼠标组（config.toml 与 mouses 文件夹）？%n%n如果后续还会重新安装，建议选择“否”以保留个人数据。
chinesesimplified.StoppingAppStatus=正在关闭运行中的 MouseEngine 进程...
#if FileExists(AddBackslash(CompilerPath) + "Languages\Japanese.isl")
japanese.AutoStartTask=Windows 起動時に MouseEngine を自動起動する
japanese.RemoveUserDataPrompt=設定ファイルとカスタムカーソルグループ（config.toml と mouses フォルダ）も削除しますか？%n%n後で再インストールする場合は「いいえ」を選択してください。
japanese.StoppingAppStatus=実行中の MouseEngine プロセスを終了しています...
#endif

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "autostart"; Description: "{cm:AutoStartTask}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; Clean stale runtime/static assets on in-place upgrade without touching config.toml or mouses/.
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\html\css"
Type: filesandordirs; Name: "{app}\html\js"
Type: filesandordirs; Name: "{app}\html\image"
Type: files; Name: "{app}\html\*.html"

[Files]
Source: "{#MySourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon
; Exact same Startup shortcut name that MouseEngine Settings UI checks/manages (--autostart stays silent in tray).
Name: "{userstartup}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Parameters: "--autostart"; WorkingDir: "{app}"; Tasks: autostart

[Run]
; On fresh install MouseEngine launches WelcomeUI automatically; on upgrade it resumes directly in tray.
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Remove startup shortcut even if the user enabled autostart later inside Settings UI.
Type: files; Name: "{userstartup}\{#MyAppName}.lnk"
Type: files; Name: "{app}\temp_storage.toml"
Type: filesandordirs; Name: "{app}\html\cache"
Type: dirifempty; Name: "{app}\html"

[Code]
const
  ME_SINGLE_INSTANCE_MUTEX = 'Local\MouseEngine_SingleInstance';
  SPI_SETCURSORS = $0057;
  SPIF_SENDCHANGE = $0002;

function SystemParametersInfoW(uiAction, uiParam: UINT; pvParam: LongWord; fWinIni: UINT): BOOL;
  external 'SystemParametersInfoW@user32.dll stdcall';

procedure KillProcessByName(const ImageName: string; ForceKill: Boolean);
var
  Params: string;
  ResultCode: Integer;
begin
  if ForceKill then
    Params := '/F /T /IM ' + AddQuotes(ImageName)
  else
    Params := '/IM ' + AddQuotes(ImageName);
  Exec(ExpandConstant('{sys}\taskkill.exe'), Params, '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
end;

procedure StopRunningProcesses();
var
  WaitAttempts: Integer;
begin
  // First ask processes to close gracefully so MouseEngine can run its exit cleanup.
  KillProcessByName('NewUI.exe', False);
  KillProcessByName('Settings.exe', False);
  KillProcessByName('MouseGroupSettings.exe', False);
  KillProcessByName('WallpaperListSettings.exe', False);
  KillProcessByName('MouseEngine.exe', False);

  WaitAttempts := 0;
  while CheckForMutexes(ME_SINGLE_INSTANCE_MUTEX) and (WaitAttempts < 15) do
  begin
    Sleep(200);
    WaitAttempts := WaitAttempts + 1;
  end;

  // Fallback force termination to guarantee zero locked files during upgrade/uninstall.
  KillProcessByName('NewUI.exe', True);
  KillProcessByName('Settings.exe', True);
  KillProcessByName('MouseGroupSettings.exe', True);
  KillProcessByName('WallpaperListSettings.exe', True);
  KillProcessByName('MouseEngine.exe', True);
  Sleep(300);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  StopRunningProcesses();
end;

procedure InitializeWizard();
begin
  // Give task checkboxes extra vertical breathing room on high-DPI Chinese Windows.
  WizardForm.TasksList.MinItemHeight := ScaleY(24);
end;

procedure RestoreSystemCursorsOnUninstall();
var
  RegKey: string;
  CursorNames: array[0..14] of string;
  AppPrefix: string;
  CurVal: string;
  LowerVal: string;
  Changed: Boolean;
  I: Integer;
begin
  RegKey := 'Control Panel\Cursors';
  CursorNames[0] := 'Arrow';
  CursorNames[1] := 'Help';
  CursorNames[2] := 'AppStarting';
  CursorNames[3] := 'Wait';
  CursorNames[4] := 'Crosshair';
  CursorNames[5] := 'IBeam';
  CursorNames[6] := 'NWPen';
  CursorNames[7] := 'No';
  CursorNames[8] := 'SizeNS';
  CursorNames[9] := 'SizeWE';
  CursorNames[10] := 'SizeNWSE';
  CursorNames[11] := 'SizeNESW';
  CursorNames[12] := 'SizeAll';
  CursorNames[13] := 'Hand';
  CursorNames[14] := 'UpArrow';

  AppPrefix := Lowercase(AddBackslash(ExpandConstant('{app}')));
  Changed := False;

  for I := 0 to 14 do
  begin
    if RegQueryStringValue(HKCU, RegKey, CursorNames[I], CurVal) then
    begin
      if CurVal <> '' then
      begin
        LowerVal := Lowercase(CurVal);
        if (Pos(AppPrefix, LowerVal) = 1) or
           ((Pos('%', CurVal) = 0) and (not FileExists(CurVal))) then
        begin
          if RegWriteStringValue(HKCU, RegKey, CursorNames[I], '') then
            Changed := True;
        end;
      end;
    end;
  end;

  if Changed then
    SystemParametersInfoW(SPI_SETCURSORS, 0, 0, SPIF_SENDCHANGE);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  ConfigFile: string;
  MousesDir: string;
begin
  if CurUninstallStep = usUninstall then
  begin
    StopRunningProcesses();
    RestoreSystemCursorsOnUninstall();
  end
  else if CurUninstallStep = usPostUninstall then
  begin
    ConfigFile := ExpandConstant('{app}\config.toml');
    MousesDir := ExpandConstant('{app}\mouses');
    if (not UninstallSilent) and (FileExists(ConfigFile) or DirExists(MousesDir)) then
    begin
      if MsgBox(CustomMessage('RemoveUserDataPrompt'), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      begin
        DeleteFile(ConfigFile);
        DelTree(MousesDir, True, True, True);
        RemoveDir(ExpandConstant('{app}'));
      end;
    end;
  end;
end;

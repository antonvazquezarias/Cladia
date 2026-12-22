; Cladia's installer (Inno Setup 6). Built by scripts\build_installer.py, which
; stages the committed code and generates optional-tool includes from its plugins.
;
; Per user, no administrator rights: the program in %LOCALAPPDATA%\Cladia\app,
; then setup.bat (Python and its packages in %LOCALAPPDATA%\Cladia\venv; WSL
; checked, installed if missing: only that asks Windows for permission), then Cladia's
; own Linux with the basic tools (%LOCALAPPDATA%\Cladia\linux; a few minutes, once) and
; the tools ticked. When WSL can't start yet they are noted for when Cladia opens.
; Updating = running a newer installer over it: the program files are replaced,
; the packages updated when requirements.txt changed. The app moves an older
; library into its new named folder on first launch, preserving its contents.
; Uninstalling removes the program, its Python and its Linux, never the library
; (%USERPROFILE%\Cladia: the user's sequences).

#ifndef AppVersion
  #define AppVersion "0"
#endif
#ifndef OutputName
  #define OutputName "Cladia-setup-" + AppVersion
#endif
#ifndef Stage
  #define Stage "..\build\stage"
#endif

[Setup]
AppId={{6C1F3A52-5B0E-4E3B-9F2C-5E4C0D7A9B11}
AppName=Cladia
AppVersion={#AppVersion}
AppPublisher=Algas Galicia DNA
DefaultDirName={localappdata}\Cladia\app
UsePreviousAppDir=no
UsePreviousSetupType=no
DisableDirPage=yes
DefaultGroupName=Cladia
UsePreviousGroup=no
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\build
OutputBaseFilename={#OutputName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayName=Cladia
SetupIconFile={#Stage}\cladia\static\cladia.ico
UninstallDisplayIcon={app}\cladia\static\cladia.ico
; Cladia must be closed to replace its files (its Python runs from the venv)
CloseApplications=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Tasks]
Name: "desktopicon"; Description: "A shortcut on the desktop"; GroupDescription: "Shortcuts:"

[Types]
; Custom lets you tick optional tools to install now (or later in Settings > Tools).
Name: "default"; Description: "Default - Cladia and its usual tools"
Name: "custom"; Description: "Custom: choose optional tools"; Flags: iscustom

[Components]
#include AddBackslash(Stage) + "optional-tool-tasks.iss"

[InstallDelete]
; the previous version's program files (not Python, not the Linux, not the library)
Type: filesandordirs; Name: "{app}\cladia"

[Files]
Source: "{#Stage}\*"; DestDir: "{app}"; Excludes: "*.pyc,*.pyo,__pycache__,.pytest_cache"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
; AppUserModelID: the same as window.py's, so a pinned taskbar button is Cladia's
Name: "{group}\Cladia"; Filename: "{localappdata}\Cladia\venv\Scripts\pythonw.exe"; Parameters: "-m cladia"; WorkingDir: "{app}"; IconFilename: "{app}\cladia\static\cladia.ico"; AppUserModelID: "Cladia.App"; Comment: "Sequences, alignments, trees, annotation, mapping"
Name: "{group}\Check Cladia's tools"; Filename: "{app}\check.bat"; WorkingDir: "{app}"; IconFilename: "{app}\cladia\static\cladia.ico"
Name: "{group}\Uninstall Cladia"; Filename: "{uninstallexe}"
Name: "{userdesktop}\Cladia"; Filename: "{localappdata}\Cladia\venv\Scripts\pythonw.exe"; Parameters: "-m cladia"; WorkingDir: "{app}"; IconFilename: "{app}\cladia\static\cladia.ico"; AppUserModelID: "Cladia.App"; Tasks: desktopicon

[Run]
; Python and WSL are checked in CurStepChanged before queuing optional tools.
Filename: "{localappdata}\Cladia\venv\Scripts\pythonw.exe"; Parameters: "-m cladia"; WorkingDir: "{app}"; Description: "Start Cladia"; Flags: postinstall nowait skipifsilent

[UninstallRun]
; Only Cladia's managed Linux. An unmigrated older installation remains intact.
Filename: "{sys}\wsl.exe"; Parameters: "--unregister Cladia"; Flags: runhidden; RunOnceId: "UnregisterCladia"

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
Type: filesandordirs; Name: "{localappdata}\Cladia\venv"
Type: filesandordirs; Name: "{localappdata}\Cladia\linux"

[Code]
var
  ToolProgress: TOutputProgressWizardPage;
  ToolNumber, ToolCount, SkippedTools: Integer;
  CurrentTool: String;
  SetupLog: String;
  WslNeedsRestart, SetupFailed, ToolsLater: Boolean;
  WslProblem: String;  // what to do before the tools can run ('': nothing)

function CladiaIsRunning: Boolean;
var
  Locator, Service, Processes, Process: Variant;
  I: Integer;
  Executable, CurrentVenv, LegacyVenv: String;
begin
  Result := False;
  CurrentVenv := Lowercase(ExpandConstant('{localappdata}\Cladia\venv\Scripts\'));
  LegacyVenv := Lowercase(ExpandConstant('{localappdata}\SeqLab\venv\Scripts\'));
  Locator := CreateOleObject('WbemScripting.SWbemLocator');
  Service := Locator.ConnectServer('', 'root\CIMV2');
  Processes := Service.ExecQuery('SELECT ExecutablePath FROM Win32_Process WHERE Name=''python.exe'' OR Name=''pythonw.exe''');
  for I := 0 to Processes.Count - 1 do
  begin
    Process := Processes.ItemIndex(I);
    if not VarIsNull(Process.ExecutablePath) then
    begin
      Executable := Process.ExecutablePath;
      Executable := Lowercase(Executable);
      if (Pos(CurrentVenv, Executable) = 1) or (Pos(LegacyVenv, Executable) = 1) then
      begin
        Result := True;
        Exit;
      end;
    end;
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  try
    if CladiaIsRunning then
      Result := 'Close Cladia and wait for its jobs to finish, then click Next to retry. Setup cannot replace Python or application files while they are in use.';
  except
    Result := 'Could not check whether Cladia is running. Close Cladia and retry setup. ' + GetExceptionMessage;
  end;
end;

function InitializeUninstall: Boolean;
begin
  Result := False;
  try
    if CladiaIsRunning then
    begin
      MsgBox('Close Cladia and wait for its jobs to finish before uninstalling. This also protects its running Linux tools.', mbError, MB_OK);
      Exit;
    end;
    Result := True;
  except
    MsgBox('Could not check whether Cladia is running. Close Cladia and retry uninstalling. ' + GetExceptionMessage, mbError, MB_OK);
  end;
end;

procedure SetupOutput(const S: String; const Error, FirstLine: Boolean);
var
  Value, Detail: String;
  Separator, Amount: Integer;
begin
  Log(S);
  SaveStringToFile(SetupLog, S + #13#10, True);
  if Pos('CLADIA_PROGRESS:', S) = 1 then
  begin
    Value := Copy(S, 17, Length(S));
    Separator := Pos('|', Value);
    if Separator > 0 then
    begin
      Amount := StrToIntDef(Copy(Value, 1, Separator - 1), 0);
      Detail := Copy(Value, Separator + 1, Length(Value));
      if Amount < 0 then ToolProgress.ProgressBar.Style := npbstMarquee
      else
      begin
        ToolProgress.ProgressBar.Style := npbstNormal;
        ToolProgress.SetProgress(ToolNumber * 1000 + Amount, ToolCount * 1000);
      end;
      ToolProgress.SetText(CurrentTool, Detail);
    end;
  end
  else if Trim(S) <> '' then ToolProgress.SetText(CurrentTool, Copy(S, 1, 180));
end;

procedure InstallOptionalTool(Arguments, ToolLabel: String);
var
  ResultCode, Answer: Integer;
begin
  CurrentTool := 'Tool ' + IntToStr(ToolNumber + 1) + ' of ' + IntToStr(ToolCount) + ': ' + ToolLabel;
  ToolProgress.SetText(CurrentTool, 'Preparing download...');
  ToolProgress.SetProgress(ToolNumber * 1000, ToolCount * 1000);
  repeat
    if ToolsLater then
    begin
      Exec(ExpandConstant('{localappdata}\Cladia\venv\Scripts\python.exe'), '-m cladia.installer_downloads --later ' + Arguments,
        ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated, ResultCode);
      Log('For when Cladia opens: ' + Arguments);
      Break;
    end;
    if not ExecAndLogOutput(ExpandConstant('{localappdata}\Cladia\venv\Scripts\python.exe'),
      '-u -m cladia.installer_downloads ' + Arguments, ExpandConstant('{app}'),
      SW_SHOWNORMAL, ewWaitUntilTerminated, ResultCode, @SetupOutput) then ResultCode := -1;
    if ResultCode = 0 then Break;
    if WizardSilent then Answer := IDCANCEL
    else if Arguments = 'tools' then Answer := SuppressibleMsgBox('The basic tools could not be prepared.' + #13#10 +
      'Retry to try again, or Cancel to go on without them: Cladia will try again when you open it.' + #13#10 +
      'Details: ' + SetupLog, mbError, MB_RETRYCANCEL, IDCANCEL)
    else Answer := SuppressibleMsgBox('Could not install ' + ToolLabel + '.' + #13#10 +
      'Retry to try again, or Cancel to skip this tool.' + #13#10 + 'Details: ' + SetupLog, mbError, MB_RETRYCANCEL, IDCANCEL);
    if Answer = IDCANCEL then
    begin
      if Arguments = 'tools' then
      begin
        ToolsLater := True;  // the others need them: all wait
        Continue;
      end;
      SkippedTools := SkippedTools + 1;
      Break;
    end;
  until False;
  ToolNumber := ToolNumber + 1;
  ToolProgress.ProgressBar.Style := npbstNormal;
  ToolProgress.SetProgress(ToolNumber * 1000, ToolCount * 1000);
end;

procedure InstallSelectedTools;
var
  Arguments: String;
  I: Integer;
begin
  ToolCount := 0;
  ToolNumber := 0;
  for I := 0 to WizardForm.ComponentsList.Items.Count - 1 do
    if WizardForm.ComponentsList.Checked[I] and
      (WizardForm.ComponentsList.ItemLevel[I] = 0) then ToolCount := ToolCount + 1;
  // (the required row counts as the basic tools)
  if SetupFailed then Exit;
  ToolsLater := WslNeedsRestart or (WslProblem <> '');
  ToolProgress.Show;
  try
    InstallOptionalTool('tools', 'Cladia''s Linux and basic tools (a few minutes, once)');
    #include AddBackslash(Stage) + "optional-tool-runs.iss"
  finally
    ToolProgress.Hide;
  end;
end;

// The folder this installer was run from (the lab's shared folder): Cladia looks
// there for a newer Cladia-setup-<date>.exe and says when one is waiting (updates.py).
procedure CurStepChanged(CurStep: TSetupStep);
var
  Lines: TArrayOfString;
  ResultCode: Integer;
begin
  if CurStep = ssPostInstall then
  begin
    SetupLog := ExpandConstant('{localappdata}\Cladia\setup.log');
    ForceDirectories(ExtractFileDir(SetupLog));
    SaveStringToFile(SetupLog, 'Cladia setup' + #13#10, False);
    CurrentTool := 'Preparing Python and Windows Subsystem for Linux';
    ToolProgress.Show;
    ToolProgress.SetText(CurrentTool, 'Downloading and preparing application dependencies...');
    ToolProgress.ProgressBar.Style := npbstMarquee;
    try
      if not ExecAndLogOutput(ExpandConstant('{cmd}'), '/c ""' + ExpandConstant('{app}\setup.bat') + '" installer"',
        ExpandConstant('{app}'), SW_SHOWNORMAL, ewWaitUntilTerminated, ResultCode, @SetupOutput) then
        RaiseException('Could not start application setup. Details: ' + SetupLog);
      WslNeedsRestart := ResultCode = 3010;
      // (setup.bat's exit codes; Cladia opens without WSL, only its tools don't run)
      if ResultCode = 20 then
        WslProblem := 'virtualization is turned off in this PC. Turn it on in its BIOS/UEFI settings (Intel VT-x, AMD-V or SVM Mode; IT support can do it).'
      else if ResultCode = 21 then
        WslProblem := 'Windows Subsystem for Linux (WSL) is not ready. In PowerShell as administrator, run: wsl.exe --install --no-distribution. Then restart Windows.'
      else if (ResultCode <> 0) and not WslNeedsRestart then
        RaiseException('Python or its packages could not be installed.');
    except
      // The wizard goes on to its last page after an error here: that page says it failed
      SetupFailed := True;
      Log('Setup failed: ' + GetExceptionMessage);
      SuppressibleMsgBox('Cladia could not be set up. ' + GetExceptionMessage + #13#10#13#10 +
        'Check the internet connection and run this installer again.' + #13#10 + 'Details: ' + SetupLog, mbError, MB_OK, IDOK);
    end;
    ToolProgress.ProgressBar.Style := npbstNormal;
    ToolProgress.Hide;
    SetArrayLength(Lines, 1);
    Lines[0] := ExpandConstant('{src}');
    SaveStringsToUTF8File(ExpandConstant('{app}\UPDATES_FROM'), Lines, False);
    InstallSelectedTools;
  end;
end;

function NeedRestart: Boolean;
begin
  Result := WslNeedsRestart;
end;

procedure InitializeWizard;
begin
  ToolProgress := CreateOutputProgressPage('Preparing Cladia',
    'Setup downloads dependencies and prepares your selected tools before finishing.');
  WizardForm.SelectComponentsLabel.Caption :=
    'The tools are downloaded during setup. Choose Custom for extras. Sizes are estimates; Linux and caches need extra space.';
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if (CurPageID <> wpFinished) or WslNeedsRestart then Exit;
  if SetupFailed then
  begin
    WizardForm.FinishedHeadingLabel.Caption := 'Cladia is not ready';
    WizardForm.FinishedLabel.Caption := 'Python or its packages could not be installed, so Cladia will not open yet. ' +
      'Check the internet connection and run this installer again.' + #13#10#13#10 + 'Details: ' + SetupLog;
    WizardForm.RunList.Visible := False;
    if WizardForm.RunList.Items.Count > 0 then WizardForm.RunList.Checked[0] := False;
  end
  else if WslProblem <> '' then
  begin
    WizardForm.FinishedHeadingLabel.Caption := 'One more step for the tools';
    WizardForm.FinishedLabel.Caption := 'Cladia is installed and you can open sequences, but its tools (Align, Annotate, trees...) cannot run yet: ' +
      WslProblem + #13#10#13#10 + 'Then open Cladia: it prepares its tools by itself.';
  end
  else if ToolsLater then
    WizardForm.FinishedLabel.Caption := 'Cladia is installed, but its tools could not be prepared (the internet connection?). ' +
      'Cladia tries again when you open it; its Jobs list shows how far it is.' + #13#10#13#10 + 'Details: ' + SetupLog
  else if SkippedTools > 0 then
    WizardForm.FinishedLabel.Caption := 'Cladia is installed. Some tools were skipped: they can be installed later, in Settings > Tools or when you first use them.'
  else Exit;
  WizardForm.FinishedLabel.AdjustHeight;
  WizardForm.RunList.Top := WizardForm.FinishedLabel.Top + WizardForm.FinishedLabel.Height + ScaleY(12);
end;

[Messages]
ComponentsDiskSpaceMBLabel=Estimated selection: [mb] MB, excluding Python, Linux, caches and databases.
ComponentsDiskSpaceGBLabel=Estimated selection: [gb] GB, excluding Python, Linux, caches and databases.
FinishedLabel=Cladia is installed and its tools are ready. Your library is in %USERPROFILE%\Cladia.
FinishedRestartLabel=Cladia is installed. Its tools need Windows to restart first: then open Cladia and it prepares them by itself (a few minutes, once).%n%nWould you like to restart now?

; Inno Setup Installer Script for ANZISH SHOPPING CENTER - POS
; Preserves %LOCALAPPDATA%\AnzishShoppingCenterPOS and Documents\Anzish_POS_Backups on upgrades and uninstall.

#define MyAppName "Anzish Shopping Center POS"
#define MyAppVersion "3.0.0"
#define MyAppPublisher "Anzish Shopping Center"
#define MyAppExeName "AnzishPOS.exe"

[Setup]
AppId={{7E8B6A91-9A2E-4C4B-8A1F-3A0F84D9C510}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\Anzish Shopping Center POS
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=..\dist\installer
OutputBaseFilename=AnzishPOS_Setup_v{#MyAppVersion}
SetupIconFile=..\assets\images\anzish_logo.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
; Copies the PyInstaller --onedir bundle; does NOT touch user database or backup folders
Source: "..\dist\AnzishPOS\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Run Scheduled Backup Now"; Filename: "{app}\{#MyAppExeName}"; Parameters: "--backup-only"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

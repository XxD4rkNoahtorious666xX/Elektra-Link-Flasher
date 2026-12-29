#define MyAppName "E-Link Manager"
#define MyAppVersion "2.2.0"
#define MyAppExeName "Elektra E-Link Manager.exe"
#define MyAppId "Elektra.ELinkManager"

[Setup]
AppId={#MyAppId}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=Elektra
DefaultDirName={localappdata}\Programs\Elektra\E-Link Manager
DefaultGroupName=Elektra
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=Output
OutputBaseFilename=E-Link_Manager_Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\{#MyAppExeName}
VersionInfoVersion=2.2.0.0
SetupIconFile=ELink.ico

[Tasks]
Name: "desktopicon"; Description: "Opprett snarvei på skrivebordet"; GroupDescription: "Snarveier:"

[Files]
Source: "dist\Elektra E-Link Manager\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\Elektra E-Link Manager\*"; Excludes: "{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\Elektra\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; AppUserModelID: "{#MyAppId}"
Name: "{userdesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; AppUserModelID: "{#MyAppId}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Start {#MyAppName}"; Flags: nowait postinstall skipifsilent

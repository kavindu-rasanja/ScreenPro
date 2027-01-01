#define AppVersion "1.3.1"
#define AppExe "ScreenPro.exe"

[Setup]
AppId={{BE85CC2E-08F6-41A2-9BA3-3F472656701A}
AppName=ScreenPro
AppVersion={#AppVersion}
AppPublisher=Kavindu Rasanja
AppPublisherURL=https://github.com/kavindu-rasanja/ScreenPro
VersionInfoVersion={#AppVersion}.0
VersionInfoCompany=Kavindu Rasanja
VersionInfoDescription=ScreenPro Setup
DefaultDirName={localappdata}\Programs\ScreenPro
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
WizardStyle=modern
SetupIconFile=build\ScreenPro.ico
UninstallDisplayIcon={app}\{#AppExe}
OutputDir=installer
OutputBaseFilename=ScreenPro-Setup-{#AppVersion}-x64
Compression=lzma/normal
SolidCompression=yes
CloseApplications=yes
RestartApplications=no

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "dist\ScreenPro\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "GUIDE.md"; DestDir: "{app}"; DestName: "ScreenPro-Guide.txt"; Flags: ignoreversion

[Icons]
Name: "{userprograms}\ScreenPro"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"
Name: "{userdesktop}\ScreenPro"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Launch ScreenPro"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent

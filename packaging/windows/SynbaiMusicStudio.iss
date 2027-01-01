; Synbai Music Studio small Windows bootstrapper (Inno Setup 6).
; The payload directory must contain only launcher/updater/legal files, no models.

#ifndef AppVersion
  #define AppVersion "0.0.0-dev"
#endif
#ifndef SourceDir
  #define SourceDir "..\..\dist\bootstrap"
#endif
#ifndef OutputDir
  #define OutputDir "..\..\dist\installer"
#endif
#ifndef LicenseFile
  #define LicenseFile SourceDir + "\legal\SYNBAI_EULA.txt"
#endif
#ifndef OutputSuffix
  #define OutputSuffix ""
#endif

[Setup]
AppId={{8E78A881-7D55-4B78-A160-A5A2A3540E40}
AppName=Synbai Music Studio
AppVersion={#AppVersion}
AppPublisher=SYNBAI
DefaultDirName={localappdata}\Programs\Synbai Music Studio
DefaultGroupName=Synbai Music Studio
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
Compression=lzma2/max
SolidCompression=yes
OutputDir={#OutputDir}
OutputBaseFilename=Synbai-Music-Studio-Setup-{#AppVersion}{#OutputSuffix}
SetupLogging=yes
SetupIconFile={#SourcePath}\assets\synbai-music.ico
CloseApplications=yes
RestartApplications=no
UninstallDisplayIcon={app}\SynbaiMusicStudioBootstrap.exe
LicenseFile={#LicenseFile}
#ifdef SIGNED_BUILD
SignTool=synbai-sign
SignedUninstaller=yes
#endif

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Synbai Music Studio"; Filename: "{app}\SynbaiMusicStudioBootstrap.exe"
Name: "{autodesktop}\Synbai Music Studio"; Filename: "{app}\SynbaiMusicStudioBootstrap.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\SynbaiMusicStudioBootstrap.exe"; Description: "Download and install Synbai Music Studio"; Flags: nowait postinstall skipifsilent

[Code]
function InitializeSetup(): Boolean;
begin
  { The app archive is downloaded after install and verified before extraction. }
  Result := True;
end;

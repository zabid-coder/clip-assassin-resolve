[Setup]
AppId={{8E4C7A2F-9B31-4D5E-A1C2-6F0B9E3D4A12}}
AppName=Clip Assassin
AppVersion=3.0.0
AppPublisher=ZabidStudio
DefaultDirName={autopf}\Clip Assassin
DefaultGroupName=Clip Assassin
OutputDir=dist
OutputBaseFilename=Clip_Assassin_v3.0.0_Setup
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\Clip Assassin.exe

[Files]
Source: "dist\Clip Assassin\Clip Assassin.exe"; DestDir: "{app}"
Source: "dist\Clip Assassin\_internal\*"; DestDir: "{app}\_internal"; Flags: recursesubdirs

[Icons]
Name: "{group}\Clip Assassin"; Filename: "{app}\Clip Assassin.exe"
Name: "{autodesktop}\Clip Assassin"; Filename: "{app}\Clip Assassin.exe"

[Run]
Filename: "{app}\Clip Assassin.exe"; Description: "{cm:LaunchProgram,Clip Assassin}"; Flags: nowait postinstall skipifsilent

[Code]
function InitializeSetup(): Boolean;
begin
  Result := True;
end;

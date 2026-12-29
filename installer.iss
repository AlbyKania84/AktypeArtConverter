; Inno Setup script - jalankan setelah build_exe.bat selesai
[Setup]
; Jangan ubah AppId: ini nama lama aplikasi, supaya v2.0 memperbarui versi lama
; dan tidak terpasang sebagai aplikasi kedua.
AppId=SVG to EPS Converter By Doni
AppName=Aktype ArtConverter
AppVersion=2.0
AppPublisher=AKTYPE studio Official
DefaultDirName={autopf}\Aktype ArtConverter
DefaultGroupName=Aktype ArtConverter
UsePreviousGroup=no
OutputDir=installer_output
OutputBaseFilename=Aktype-ArtConverter-Setup
SetupIconFile=icon.ico
Compression=lzma
SolidCompression=yes
PrivilegesRequired=lowest
UninstallDisplayIcon={app}\Aktype-ArtConverter.exe

[InstallDelete]
; Sisa versi lama (sebelum ganti nama)
Type: files; Name: "{app}\SVG2EPS-Converter.exe"
Type: files; Name: "{autodesktop}\SVG to EPS Converter.lnk"
Type: filesandordirs; Name: "{autoprograms}\SVG2EPS Converter"

[Files]
Source: "dist\Aktype-ArtConverter.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Aktype ArtConverter"; Filename: "{app}\Aktype-ArtConverter.exe"
Name: "{autodesktop}\Aktype ArtConverter"; Filename: "{app}\Aktype-ArtConverter.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Buat shortcut di Desktop"; Flags: unchecked

[Run]
Filename: "{app}\Aktype-ArtConverter.exe"; Description: "Jalankan aplikasi"; Flags: nowait postinstall skipifsilent

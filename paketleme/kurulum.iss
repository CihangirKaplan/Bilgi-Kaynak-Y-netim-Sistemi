; TKYS istemci kurulum paketi (Inno Setup 6.3 veya daha yeni).
; Dogrudan derlemeyin: paketleme\istemci_paketi_olustur.ps1 once uygulamayi derler, hazir\ klasorunu doldurur, sonra bunu cagirir.
; Sunucu adresi ve sertifika kurulum sirasinda sorulmaz: hazir\ayarlar.ini ve hazir\sertifika.pem kurulumla gelir.
; ayarlar.ini yeniden kurulumda EZILMEZ (sistem sorumlusunun yaptigi adres duzeltmesi kaybolmasin).

#ifndef Surum
  #error Surum verilmedi: ISCC /DSurum=1.0.0 paketleme\kurulum.iss
#endif

[Setup]
AppId={{7B3F2C5E-4D1A-4E8B-9C62-5A0D1E7F3B94}
AppName=TKYS
AppVersion={#Surum}
AppVerName=TKYS {#Surum}
AppPublisher=NEU TRAUM
DefaultDirName={autopf}\TKYS
DefaultGroupName=TKYS
DisableProgramGroupPage=yes
OutputDir=cikti
OutputBaseFilename=TKYS_Kurulum_{#Surum}
SetupIconFile=tkys.ico
UninstallDisplayIcon={app}\TKYS.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"

[Tasks]
Name: "masaustu"; Description: "Masaustune TKYS simgesi koy"; GroupDescription: "Ek simgeler:"

[Files]
Source: "dist\TKYS\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "hazir\sertifika.pem"; DestDir: "{app}"; Flags: ignoreversion
Source: "hazir\ayarlar.ini"; DestDir: "{app}"; Flags: onlyifdoesntexist uninsneveruninstall

[Icons]
Name: "{group}\TKYS"; Filename: "{app}\TKYS.exe"
Name: "{autodesktop}\TKYS"; Filename: "{app}\TKYS.exe"; Tasks: masaustu

[Run]
Filename: "{app}\TKYS.exe"; Description: "TKYS'yi simdi baslat"; Flags: nowait postinstall skipifsilent

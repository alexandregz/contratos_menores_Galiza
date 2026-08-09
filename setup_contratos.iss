[Setup]
AppId={{A9E8D123-BNG-AMES-4200-8890-GALIZA2026}
AppName=Contratos Menores Galiza
AppVersion=3.4.0
AppPublisher=Alexandre Espinosa Menor
DefaultDirName={autopf}\ContratosMenoresGaliza
DefaultGroupName=Contratos Menores Galiza
UninstallDisplayIcon={app}\python\python.exe
OutputDir=.\Output_Installer
OutputBaseFilename=Setup_Contratos_Menores_Galiza_v3.4.0
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "galician"; MessagesFile: "compiler:Languages\Galician.isl"
Name: "portuguese"; MessagesFile: "compiler:Languages\Portuguese.isl"
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
; Ficheiros de código principal e datos
Source: "app_streamlit.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "xestor_db.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "enrutador_ia.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "notificador.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "contratos_menores.sqlite"; DestDir: "{app}"; Flags: ignoreversion

; Lanzadores para Windows
Source: "windows_iniciar_app.bat"; DestDir: "{app}"; DestName: "iniciar_app.bat"; Flags: ignoreversion
Source: "windows_lanzador_oculto.vbs"; DestDir: "{app}"; DestName: "lanzador_oculto.vbs"; Flags: ignoreversion

; Cartafoles de recursos e contorna
Source: "views\*"; DestDir: "{app}\views"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: ".streamlit\*"; DestDir: "{app}\.streamlit"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "python\*"; DestDir: "{app}\python"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Contratos Menores Galiza"; Filename: "{app}\lanzador_oculto.vbs"
Name: "{group}\Desinstalar Contratos Menores"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Contratos Menores Galiza"; Filename: "{app}\lanzador_oculto.vbs"; Tasks: desktopicon

[Run]
; Autorizar silenciosamente python.exe na devasa de Windows durante a instalación
Filename: "netsh"; Parameters: "advfirewall firewall add rule name=""Contratos Menores Galiza"" dir=in action=allow program=""{app}\python\python.exe"" enable=yes"; Flags: runhidden

; Lanzar a app ao rematar
Filename: "{app}\lanzador_oculto.vbs"; Description: "{cm:LaunchProgram,Contratos Menores Galiza}"; Flags: shellexec postinstall skipifsilent
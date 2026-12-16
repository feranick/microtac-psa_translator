Unicode true
ManifestDPIAware true
SetCompressor /SOLID lzma
RequestExecutionLevel admin
!include "MUI2.nsh"
!include "x64.nsh"
!include "LogicLib.nsh"

!define NAME "PSA FLEX Link"
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\PSAFlexLink"
!define MENU "$SMPROGRAMS\${NAME}"
!define PY "$INSTDIR\runtime\python.exe"
Name "${NAME} ${VERSION}"
OutFile "${OUTFILE}"
VIProductVersion "${VERSION}"
VIAddVersionKey "ProductName" "${NAME}"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "FileDescription" "PSA FLEX serial link pilot"
VIAddVersionKey "LegalCopyright" "See bundled licenses"

!define MUI_WELCOMEPAGE_TITLE "Install PSA FLEX Link"
!define MUI_WELCOMEPAGE_TEXT "This installs the diagnostic tool, its private Python runtime, a guide and a copy of SerialLoom setup for all users.$\r$\n$\r$\nInstall the virtual USB drivers separately from the Start menu when FLEX is closed. If SerialLoom is already installed, check its version first."
!define MUI_FINISHPAGE_TITLE "PSA FLEX Link is installed"
!define MUI_FINISHPAGE_TEXT "Open Start > PSA FLEX Link > Pilot guide.$\r$\n$\r$\nFor a new SerialLoom installation, close FLEX and run Install SerialLoom 0.5.1. Create a virtual pair in SerialLoom, then run Test FLEX link as the normal FLEX user."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Section "Pilot"
  SetShellVarContext all
  SetRegView 64
  ${IfNot} ${IsNativeAMD64}
    MessageBox MB_OK|MB_ICONSTOP "This pilot requires an x64 Windows PC." /SD IDOK
    Abort
  ${EndIf}
  ReadRegStr $0 HKLM "SOFTWARE\Microsoft\Windows NT\CurrentVersion" "CurrentBuildNumber"
  ${If} $0 < 18362
    MessageBox MB_OK|MB_ICONSTOP "The SerialLoom USB filter requires Windows build 18362 or newer." /SD IDOK
    Abort
  ${EndIf}

  StrCpy $INSTDIR "$PROGRAMFILES64\${NAME}"
  SetOutPath "$INSTDIR"
  !ifdef NSIS_WIN32_MAKENSIS
    File /r "${STAGE}\*"
  !else
    File /r "${STAGE}/*"
  !endif
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKLM "${KEY}" "DisplayName" "${NAME}"
  WriteRegStr HKLM "${KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKLM "${KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKLM "${KEY}" "InstallLocation" "$INSTDIR"

  DetailPrint "Checking the embedded Python and Windows serial libraries"
  nsExec::ExecToLog '"${PY}" -B "$INSTDIR\flex_link.py" --help'
  Pop $0
  ${If} $0 != 0
    MessageBox MB_OK|MB_ICONSTOP "Startup check failed ($0). See installation details. Remove PSA FLEX Link from Windows Apps before retrying." /SD IDOK
    Abort
  ${EndIf}

  CreateDirectory "${MENU}"
  CreateShortcut "${MENU}\Pilot guide.lnk" "$INSTDIR\START HERE.txt"
  CreateShortcut "${MENU}\Install SerialLoom 0.5.1.lnk" "$INSTDIR\${SERIALLOOM}"
  CreateShortcut "${MENU}\Test FLEX link.lnk" "${PY}" '-B "$INSTDIR\flex_link.py" guided'
SectionEnd

Section "Uninstall"
  SetShellVarContext all
  SetRegView 64
  StrCpy $INSTDIR "$PROGRAMFILES64\${NAME}"
  Delete "${MENU}\Pilot guide.lnk"
  Delete "${MENU}\Install SerialLoom 0.5.1.lnk"
  Delete "${MENU}\Test FLEX link.lnk"
  RMDir "${MENU}"
  RMDir /r "$INSTDIR\runtime"
  Delete "$INSTDIR\flex_link.py"
  Delete "$INSTDIR\${SERIALLOOM}"
  Delete "$INSTDIR\SerialLoom-LICENSE.txt"
  Delete "$INSTDIR\START HERE.txt"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKLM "${KEY}"
  DetailPrint "SerialLoom and each account's reports are managed separately."
SectionEnd

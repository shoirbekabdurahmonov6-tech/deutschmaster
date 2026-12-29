; O‘rnatgich: ilova.spec yig‘gan papkani bitta .exe ga joylaydi. Hammasini birdaniga EXE_YASASH.bat bajaradi.
; Qo‘lda: makensis /DVERSION=2.2.0 tools\ornatgich.nsi
Unicode true
!include MUI2.nsh
!include LogicLib.nsh
!include FileFunc.nsh

!define NAME "DeutschMaster AI"
!define PROGRAM "${NAME}.exe"
!define REMOVER "Ochirish.exe"
!define TASK "DeutschMasterAI_Eslatma"  ; core/reminders.py dagi TASK_NAME
!define LIST_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\${NAME}"
!ifndef SOURCE
  !define SOURCE "..\dist\${NAME}"
!endif
!ifndef OUTPUT
  !define OUTPUT "..\dist\DeutschMaster_AI_${VERSION}_ornatish.exe"
!endif

Name "${NAME}"
OutFile "${OUTPUT}"
; Faqat shu foydalanuvchi uchun: administrator paroli so‘ralmaydi. Natijalar bu papkada emas, $LOCALAPPDATA\${NAME} da turadi.
InstallDir "$LOCALAPPDATA\Programs\${NAME}"
RequestExecutionLevel user
SetCompressor /SOLID lzma
ManifestDPIAware true
ShowInstDetails nevershow
ShowUninstDetails nevershow
SetFont "Segoe UI" 9

VIProductVersion "${VERSION}.0"
VIFileVersion "${VERSION}.0"
VIAddVersionKey /LANG=0 "ProductName" "${NAME}"
VIAddVersionKey /LANG=0 "FileDescription" "${NAME}: o‘rnatish"
VIAddVersionKey /LANG=0 "CompanyName" "${NAME}"
VIAddVersionKey /LANG=0 "LegalCopyright" "${NAME}"
VIAddVersionKey /LANG=0 "ProductVersion" "${VERSION}"
VIAddVersionKey /LANG=0 "FileVersion" "${VERSION}"

; --- yangilash rejimi ------------------------------------------------------------
; Ilova o‘zini yangilaganda o‘rnatgichni /YANGILASH bilan ochadi (ui/updater.py): savol va tugmalarsiz faqat jarayon oynasi ko‘rinadi, oxirida
; ilova qayta ochiladi. Qo‘lda ochilganda odatdagi sahifalar chiqadi.
Var UPDATING
!macro SKIP_WHEN_UPDATING NAME
  Function ${NAME}
    ${If} $UPDATING == 1
      Abort
    ${EndIf}
  FunctionEnd
!macroend

; --- matnlar -------------------------------------------------------------------
Caption "${NAME} ${VERSION}: o‘rnatish"
UninstallCaption "${NAME}: o‘chirish"
BrandingText "${NAME} ${VERSION}"
MiscButtonText "Orqaga" "Davom etish" "Bekor qilish" "Yopish"
InstallButtonText "O‘rnatish"
UninstallButtonText "O‘chirish"
CompletedText "Tayyor"
FileErrorText "Faylni yozib bo‘lmadi:$\r$\n$0$\r$\n$\r$\nIlova yopiqligini tekshirib, qayta urining."
!define /ifndef MUI_ICON "..\assets\app.ico"
!define MUI_UNICON "..\assets\app.ico"
!define MUI_WELCOMEFINISHPAGE_BITMAP "ornatgich.bmp"

!define MUI_WELCOMEPAGE_TITLE "Xush kelibsiz!"
!define MUI_WELCOMEPAGE_TEXT "${NAME} kompyuteringizga o‘rnatiladi. Python yoki boshqa dastur kerak emas.$\r$\n$\r$\nIlovaning ZIP nusxasi bilan o‘qigan bo‘lsangiz, birinchi ochilishda natijalaringizni topib, ko‘chirishni taklif qiladi.$\r$\n$\r$\nBoshlash uchun “O‘rnatish” tugmasini bosing."
!define MUI_PAGE_CUSTOMFUNCTION_PRE SkipWelcome
!insertmacro MUI_PAGE_WELCOME

!define MUI_PAGE_HEADER_TEXT "O‘rnatilmoqda"
!define MUI_PAGE_HEADER_SUBTEXT "Bu bir daqiqacha vaqt oladi."
!define MUI_INSTFILESPAGE_FINISHHEADER_TEXT "O‘rnatildi"
!define MUI_INSTFILESPAGE_FINISHHEADER_SUBTEXT "Hamma fayllar joyida."
!define MUI_INSTFILESPAGE_ABORTHEADER_TEXT "O‘rnatilmadi"
!define MUI_INSTFILESPAGE_ABORTHEADER_SUBTEXT "Ilovani yoping va o‘rnatgichni qayta oching."
!insertmacro MUI_PAGE_INSTFILES

!define MUI_FINISHPAGE_TITLE "Tayyor!"
!define MUI_FINISHPAGE_TEXT "${NAME} o‘rnatildi. Uni ish stolidagi yoki “Pusk” menyusidagi belgisidan ochasiz.$\r$\n$\r$\nYangi versiya chiqsa, ilovaning bosh sahifasida xabar chiqadi: bitta tugma bilan yangilanadi, natijalaringiz joyida qoladi."
!define MUI_FINISHPAGE_RUN "$INSTDIR\${PROGRAM}"
!define MUI_FINISHPAGE_RUN_TEXT "Ilovani hozir ochish"
!define MUI_FINISHPAGE_BUTTON "Tayyor"
!define MUI_PAGE_CUSTOMFUNCTION_PRE SkipFinish
!insertmacro MUI_PAGE_FINISH

!define MUI_PAGE_HEADER_TEXT "Ilovani o‘chirish"
!define MUI_PAGE_HEADER_SUBTEXT "Dastur fayllari kompyuterdan o‘chiriladi."
!define MUI_UNCONFIRMPAGE_TEXT_TOP "Natijalaringiz, so‘zlaringiz va kalitlaringiz o‘chmaydi. Ilovani qayta o‘rnatsangiz, qolgan joyidan davom etasiz.$\r$\n$\r$\nUlar shu papkada qoladi: $LOCALAPPDATA\${NAME}"
!define MUI_UNCONFIRMPAGE_TEXT_LOCATION "Dastur papkasi:"
!insertmacro MUI_UNPAGE_CONFIRM

!define MUI_PAGE_HEADER_TEXT "O‘chirilmoqda"
!define MUI_PAGE_HEADER_SUBTEXT "Biroz kuting."
!define MUI_INSTFILESPAGE_FINISHHEADER_TEXT "O‘chirildi"
!define MUI_INSTFILESPAGE_FINISHHEADER_SUBTEXT "Natijalaringiz saqlanib qoldi."
!define /redef MUI_INSTFILESPAGE_ABORTHEADER_TEXT "O‘chirilmadi"
!define /redef MUI_INSTFILESPAGE_ABORTHEADER_SUBTEXT "Ilovani yoping va qayta urining."
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "Uzbek"

; --- ish -----------------------------------------------------------------------
; Ishlab turgan dastur faylini Windows yozishga bermaydi. Ilova yopilgach, natijalarni bulutga saqlab bo‘lguncha yana bir necha soniya ishlaydi.
!macro WAIT_UNTIL_CLOSED
  StrCpy $1 0
  ${While} ${FileExists} "$INSTDIR\${PROGRAM}"
    ClearErrors
    FileOpen $0 "$INSTDIR\${PROGRAM}" a
    ${IfNot} ${Errors}
      FileClose $0
      ${Break}
    ${EndIf}
    IntOp $1 $1 + 1
    ${If} $1 > 20
      ${If} ${Cmd} `MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "${NAME} ochiq turibdi. Uni yoping, keyin qayta urinish tugmasini bosing." /SD IDCANCEL IDCANCEL`
        Abort
      ${EndIf}
      StrCpy $1 0
    ${EndIf}
    Sleep 500
  ${EndWhile}
!macroend

!insertmacro SKIP_WHEN_UPDATING SkipWelcome
!insertmacro SKIP_WHEN_UPDATING SkipFinish

Function .onInit
  StrCpy $UPDATING 0
  ${GetParameters} $0
  ClearErrors
  ${GetOptions} $0 "/YANGILASH" $1
  ${IfNot} ${Errors}
    StrCpy $UPDATING 1
    SetAutoClose true
  ${EndIf}
FunctionEnd

; Yangi fayllar oxirigacha ko‘chirilmasa (disk to‘ldi, antivirus to‘sdi), oldingi versiya $INSTDIR\eski dan o‘z joyiga qaytadi.
Function .onInstFailed
  ${If} ${FileExists} "$INSTDIR\eski\${PROGRAM}"
    SetOutPath "$TEMP"
    RMDir /r "$INSTDIR\_internal"
    Delete "$INSTDIR\${PROGRAM}"
    Rename "$INSTDIR\eski\_internal" "$INSTDIR\_internal"
    Rename "$INSTDIR\eski\${PROGRAM}" "$INSTDIR\${PROGRAM}"
    RMDir "$INSTDIR\eski"
  ${EndIf}
FunctionEnd

Function .onInstSuccess
  ${If} $UPDATING == 1
    SetOutPath "$INSTDIR"
    Exec '"$INSTDIR\${PROGRAM}"'
  ${EndIf}
FunctionEnd

Section
  !insertmacro WAIT_UNTIL_CLOSED
  StrCpy $2 "yangi"
  ${If} ${FileExists} "$INSTDIR\${PROGRAM}"
    StrCpy $2 "yangilash"
  ${EndIf}
  DetailPrint "Fayllar ko‘chirilmoqda…"
  SetDetailsPrint none
  RMDir /r "$INSTDIR\eski"
  ${If} ${FileExists} "$INSTDIR\${PROGRAM}"
    CreateDirectory "$INSTDIR\eski"
    Rename "$INSTDIR\_internal" "$INSTDIR\eski\_internal"
    Rename "$INSTDIR\${PROGRAM}" "$INSTDIR\eski\${PROGRAM}"
  ${EndIf}
  RMDir /r "$INSTDIR\_internal"  ; ko‘chmagan bo‘lsa ham, oldingi versiyaning ortiqcha fayllari qolmasin
  SetOutPath "$INSTDIR"
  File /r "${SOURCE}\*"
  WriteUninstaller "$INSTDIR\${REMOVER}"
  RMDir /r "$INSTDIR\eski"

  CreateShortCut "$SMPROGRAMS\${NAME}.lnk" "$INSTDIR\${PROGRAM}"
  ${If} $2 == "yangi"  ; ish stolidagi belgini o‘zi o‘chirgan bo‘lsa, yangilash uni qaytarmaydi
    CreateShortCut "$DESKTOP\${NAME}.lnk" "$INSTDIR\${PROGRAM}"
  ${EndIf}

  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  WriteRegStr HKCU "${LIST_KEY}" "DisplayName" "${NAME}"
  WriteRegStr HKCU "${LIST_KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${LIST_KEY}" "DisplayIcon" "$INSTDIR\${PROGRAM}"
  WriteRegStr HKCU "${LIST_KEY}" "Publisher" "${NAME}"
  WriteRegStr HKCU "${LIST_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${LIST_KEY}" "UninstallString" '"$INSTDIR\${REMOVER}"'
  WriteRegStr HKCU "${LIST_KEY}" "QuietUninstallString" '"$INSTDIR\${REMOVER}" /S'
  WriteRegDWORD HKCU "${LIST_KEY}" "EstimatedSize" $0
  WriteRegDWORD HKCU "${LIST_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${LIST_KEY}" "NoRepair" 1
SectionEnd

Section Uninstall
  !insertmacro WAIT_UNTIL_CLOSED
  DetailPrint "Fayllar o‘chirilmoqda…"
  SetDetailsPrint none
  nsExec::Exec 'schtasks /Delete /TN ${TASK} /F'
  Pop $0
  RMDir /r "$INSTDIR\_internal"
  RMDir /r "$INSTDIR\eski"
  Delete "$INSTDIR\${PROGRAM}"
  Delete "$INSTDIR\${REMOVER}"
  RMDir "$INSTDIR"
  Delete "$SMPROGRAMS\${NAME}.lnk"
  Delete "$DESKTOP\${NAME}.lnk"
  DeleteRegKey HKCU "${LIST_KEY}"
SectionEnd
